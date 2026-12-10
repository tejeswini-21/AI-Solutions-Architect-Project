"""
End-to-end Responsible AI Audit Pipeline Orchestrator.

Runs all 9 computational & governance stages, saves artifacts, and persists
summary metrics, risk register, and red-team test results into SQLite.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

_BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.config import ARTIFACTS_DIR, DATA_DIR, DEFAULT_THRESHOLDS, N_SITES
from app.database import (
    AuditRun,
    RedTeamTestRecord,
    RiskRegisterEntry,
    SessionLocal,
    init_db,
)
from app.governance.brsr import run_brsr_review
from app.governance.model_card import generate_model_card
from app.governance.privacy import run_privacy_assessment
from app.governance.red_team import run_red_team_suite
from app.governance.report_generator import (
    generate_audit_notebook,
    generate_dataset_metadata,
    generate_two_page_audit_pdf,
)
from app.governance.docx_report_generator import generate_detailed_word_report
from app.governance.risk_register import build_risk_register
from app.ml.data_generator import generate_synthetic_dataset
from app.ml.explainability import run_explainability_and_proxy_audit
from app.ml.fairness import run_fairness_audit
from app.ml.mitigation import run_bias_mitigation
from app.ml.preprocessor import preprocess_dataset
from app.ml.trainer import train_baseline_models


def run_full_audit_pipeline(
    low_max_kwh: float = DEFAULT_THRESHOLDS["low_max_kwh"],
    medium_max_kwh: float = DEFAULT_THRESHOLDS["medium_max_kwh"],
    regenerate_data: bool = False,
) -> dict:
    """Execute complete audit pipeline and persist metrics to SQLite + JSON artifacts."""
    init_db()
    raw_path = DATA_DIR / "raw_energy_dataset.parquet"
    if regenerate_data or not raw_path.exists():
        print("[Phase 2] Generating ~400,000 synthetic records across 15 Indore sites...")
        raw_df, _ = generate_synthetic_dataset(save_path=raw_path)
    else:
        print("[Phase 2] Loading existing raw synthetic dataset...")
        raw_df = pd.read_parquet(raw_path)

    print("[Phase 3a] Running 8-step preprocessing pipeline...")
    clean_df, prep_report = preprocess_dataset(
        raw_df,
        low_max_kwh=low_max_kwh,
        medium_max_kwh=medium_max_kwh,
    )

    # Also build site-level & monthly summary tables for fast dashboard querying
    site_stats = (
        clean_df.groupby(["site_id", "site_name", "region", "facility_type", "site_location_category"], as_index=False)
        .agg(
            record_count=("record_id", "count"),
            avg_energy_kwh=("target_monthly_energy_kwh", lambda s: round(float(s.mean()), 2)),
            high_rate_pct=("high_consumption_flag", lambda s: round(float(s.mean() * 100.0), 2)),
            avg_re_share=("renewable_energy_contribution", lambda s: round(float(s.mean()), 2)),
            total_co2_t=("normalized_total_emissions_kg", lambda s: round(float(s.sum() / 1000.0), 2)),
        )
        .sort_values("site_id")
    )
    monthly_stats = (
        clean_df.groupby(["month_num", "month_iso"], as_index=False)
        .agg(
            record_count=("record_id", "count"),
            avg_energy_kwh=("target_monthly_energy_kwh", lambda s: round(float(s.mean()), 2)),
            total_mwh=("electricity_kwh", lambda s: round(float(s.sum() / 1000.0), 2)),
            high_rate_pct=("high_consumption_flag", lambda s: round(float(s.mean() * 100.0), 2)),
        )
        .sort_values("month_num")
    )
    dataset_audit_payload = {
        "preprocessing": prep_report,
        "site_summary": site_stats.to_dict(orient="records"),
        "monthly_summary": monthly_stats.to_dict(orient="records"),
        "demographic_distributions": {
            col: clean_df[col].value_counts().to_dict()
            for col in ["gender", "age_group", "region", "preferred_language"]
        },
        "sample_rows": clean_df.head(25).drop(columns=["operator_log_anonymized"], errors="ignore").to_dict(orient="records"),
    }
    (ARTIFACTS_DIR / "dataset_audit.json").write_text(json.dumps(dataset_audit_payload, indent=2), encoding="utf-8")

    print("[Phase 3b] Training baseline classification & regression models...")
    perf_report = train_baseline_models(clean_df)

    print("[Phase 4] Evaluating baseline fairness metrics (Fairlearn + calibration)...")
    eval_df = pd.read_parquet(ARTIFACTS_DIR / "baseline_test_predictions.parquet")
    fairness_report = run_fairness_audit(eval_df, save_prefix="baseline")

    print("[Phase 5] Computing global & local SHAP explanations + proxy ablation...")
    xai_report = run_explainability_and_proxy_audit(clean_df)

    print("[Phase 6] Applying bias mitigation strategies...")
    mitigation_report = run_bias_mitigation(clean_df, fairness_report, perf_report)

    print("[Phase 7] Conducting Privacy & SEBI BRSR review...")
    privacy_report = run_privacy_assessment(raw_df, clean_df)
    brsr_report = run_brsr_review(clean_df, prep_report)

    print("[Phase 8] Executing 30 Red-Team edge cases...")
    red_team_report = run_red_team_suite(clean_df)

    print("[Phase 9] Generating Risk Register, Model Card, Notebook, and 2-page PDF...")
    risk_register = build_risk_register(
        prep_report, fairness_report, mitigation_report, privacy_report, red_team_report
    )
    model_card = generate_model_card(
        prep_report, perf_report, fairness_report, xai_report, mitigation_report, privacy_report
    )
    generate_dataset_metadata(prep_report)
    generate_audit_notebook(prep_report, perf_report, fairness_report, mitigation_report)
    generate_two_page_audit_pdf(
        prep_report,
        perf_report,
        fairness_report,
        xai_report,
        mitigation_report,
        privacy_report,
        brsr_report,
        red_team_report,
        risk_register,
    )

    rec_mit = mitigation_report["recommended_strategy"]
    base_acc = perf_report["primary_classifier"]["test"]["accuracy"]
    overall_status = (
        "Conditional Approval (Mitigated)"
        if (rec_mit["overall_criteria_met"] and red_team_report["failed"] <= 5)
        else "Remediation Required"
    )

    overview = {
        "run_id": f"AUDIT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6].upper()}",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_records": prep_report["raw_records"],
        "cleaned_records": prep_report["cleaned_records"],
        "num_sites": N_SITES,
        "data_quality_score": prep_report["post_cleaning_data_quality_score"],
        "raw_data_quality_score": prep_report["raw_data_quality_score"],
        "baseline_accuracy": base_acc,
        "mitigated_accuracy": rec_mit["mitigated_accuracy"],
        "recommended_mitigation": rec_mit["strategy_name"],
        "largest_fairness_gap": fairness_report["largest_fairness_gap"],
        "largest_fairness_gap_detail": fairness_report["largest_fairness_gap_detail"],
        "mitigated_largest_gap": rec_mit["mitigated_largest_gap"],
        "fairness_improvement_pct": rec_mit["fairness_gap_reduction_pct"],
        "privacy_risk_count": privacy_report["privacy_risk_count"],
        "red_team_passed": red_team_report["passed"],
        "red_team_failed": red_team_report["failed"],
        "red_team_total": red_team_report["total_tests"],
        "total_risks": risk_register["total_risks"],
        "overall_audit_status": overall_status,
        "thresholds": prep_report["thresholds"],
    }
    (ARTIFACTS_DIR / "audit_overview.json").write_text(json.dumps(overview, indent=2), encoding="utf-8")
    generate_detailed_word_report()

    # Persist into SQLite
    db = SessionLocal()
    try:
        db.add(AuditRun(
            run_id=overview["run_id"],
            raw_records=overview["raw_records"],
            cleaned_records=overview["cleaned_records"],
            num_sites=overview["num_sites"],
            data_quality_score=overview["data_quality_score"],
            baseline_accuracy=overview["baseline_accuracy"],
            mitigated_accuracy=overview["mitigated_accuracy"],
            largest_fairness_gap=overview["largest_fairness_gap"],
            mitigated_largest_gap=overview["mitigated_largest_gap"],
            fairness_improvement_pct=overview["fairness_improvement_pct"],
            privacy_risk_count=overview["privacy_risk_count"],
            red_team_passed=overview["red_team_passed"],
            red_team_failed=overview["red_team_failed"],
            overall_status=overview["overall_audit_status"],
            summary_json=json.dumps(overview),
        ))

        db.query(RiskRegisterEntry).delete()
        for r in risk_register["risks"]:
            db.add(RiskRegisterEntry(**r))

        db.query(RedTeamTestRecord).delete()
        for t in red_team_report["tests"]:
            db.add(RedTeamTestRecord(**t))

        db.commit()
    finally:
        db.close()

    print("[Done] Full Responsible AI Audit pipeline completed successfully.")
    return overview


if __name__ == "__main__":
    res = run_full_audit_pipeline(regenerate_data=False)
    print(json.dumps(res, indent=2), flush=True)
