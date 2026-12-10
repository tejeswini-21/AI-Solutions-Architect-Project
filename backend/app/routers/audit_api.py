from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import joblib
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import require_permission
from app.config import ARTIFACTS_DIR, OUTPUTS_DIR, ROLES
from app.database import AccessAuditLog, AuditRun, RedTeamTestRecord, RiskRegisterEntry, get_db
from app.governance.privacy import scan_and_anonymize_sample
from app.governance.red_team import run_red_team_suite
from app.ml.explainability import build_plain_language_explanation
from app.ml.pipeline_runner import run_full_audit_pipeline
from app.ml.trainer import OPERATIONAL_CATEGORICAL_NO_PROXY, OPERATIONAL_NUMERIC_FEATURES

router = APIRouter(prefix="/api", tags=["Responsible AI Audit"])


def _load_artifact(filename: str) -> dict:
    p = ARTIFACTS_DIR / filename
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Artifact '{filename}' not found. Run audit pipeline first.")
    return json.loads(p.read_text(encoding="utf-8"))


class RetrainRequest(BaseModel):
    low_max_kwh: float = Field(default=2200.0, ge=500.0, le=5000.0)
    medium_max_kwh: float = Field(default=4200.0, ge=1500.0, le=9000.0)
    regenerate_data: bool = False


class LivePredictRequest(BaseModel):
    site_name: str = "Custom Indore Facility"
    facility_type: str = "Hybrid Microgrid"
    operational_hours: float = Field(default=520.0, ge=0.0, le=744.0)
    equipment_utilization: float = Field(default=0.78, ge=0.0, le=1.0)
    production_volume: float = Field(default=1350.0, ge=0.0, le=10000.0)
    water_consumption: float = Field(default=310.0, ge=0.0, le=20000.0)
    renewable_energy_contribution: float = Field(default=42.0, ge=0.0, le=100.0)
    month_num: int = Field(default=10, ge=1, le=12)
    prev_month_site_avg_kwh: float = Field(default=3800.0, ge=0.0, le=20000.0)
    prev_month_site_fuel_l: float = Field(default=55.0, ge=0.0, le=5000.0)
    prev_month_site_elec_kwh: float = Field(default=3250.0, ge=0.0, le=20000.0)


class PiiScanRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class RiskUpdateRequest(BaseModel):
    current_status: Optional[str] = None
    mitigation: Optional[str] = None


@router.get("/roles")
def list_roles():
    return {"roles": ROLES}


@router.get("/overview")
def get_overview(
    db: Session = Depends(get_db),
    user=Depends(require_permission("read_overview", "/api/overview")),
):
    overview = _load_artifact("audit_overview.json")
    runs = db.query(AuditRun).order_by(AuditRun.id.desc()).limit(10).all()
    overview["audit_history"] = [
        {
            "run_id": r.run_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "baseline_accuracy": r.baseline_accuracy,
            "mitigated_accuracy": r.mitigated_accuracy,
            "largest_fairness_gap": r.largest_fairness_gap,
            "mitigated_largest_gap": r.mitigated_largest_gap,
            "fairness_improvement_pct": r.fairness_improvement_pct,
            "overall_status": r.overall_status,
        }
        for r in runs
    ]
    overview["viewer_role"] = user
    return overview


@router.get("/dataset")
def get_dataset_audit(user=Depends(require_permission("read_all", "/api/dataset"))):
    return _load_artifact("dataset_audit.json")


@router.post("/pipeline/run")
def trigger_pipeline(
    req: RetrainRequest,
    user=Depends(require_permission("train_model", "/api/pipeline/run")),
):
    if req.low_max_kwh >= req.medium_max_kwh:
        raise HTTPException(status_code=400, detail="low_max_kwh must be strictly less than medium_max_kwh")
    res = run_full_audit_pipeline(
        low_max_kwh=req.low_max_kwh,
        medium_max_kwh=req.medium_max_kwh,
        regenerate_data=req.regenerate_data,
    )
    return {"status": "completed", "overview": res}


@router.get("/models/performance")
def get_model_performance(user=Depends(require_permission("read_all", "/api/models/performance"))):
    return _load_artifact("model_performance.json")


@router.get("/fairness")
def get_fairness_audit(user=Depends(require_permission("read_all", "/api/fairness"))):
    return _load_artifact("baseline_fairness.json")


@router.get("/explainability")
def get_explainability(user=Depends(require_permission("read_all", "/api/explainability"))):
    return _load_artifact("xai_report.json")


@router.get("/explainability/site/{site_id}")
def get_site_explanation(
    site_id: str,
    user=Depends(require_permission("read_plain_language", "/api/explainability/site/{site_id}")),
):
    xai = _load_artifact("xai_report.json")
    local_map = xai.get("local_explanations", {})
    if site_id not in local_map:
        raise HTTPException(status_code=404, detail=f"Site '{site_id}' not found")
    return local_map[site_id]


@router.post("/predict/explain")
def live_predict_and_explain(
    req: LivePredictRequest,
    user=Depends(require_permission("read_plain_language", "/api/predict/explain")),
):
    model_path = ARTIFACTS_DIR / "mitigated_reweighted_rf.joblib"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="Mitigated model artifact missing")
    mit_rf = joblib.load(model_path)

    row = {
        "operational_hours": req.operational_hours,
        "equipment_utilization": req.equipment_utilization,
        "production_volume": req.production_volume,
        "water_consumption": req.water_consumption,
        "renewable_energy_contribution": req.renewable_energy_contribution,
        "month_num": req.month_num,
        "prev_month_site_avg_kwh": req.prev_month_site_avg_kwh,
        "prev_month_site_fuel_l": req.prev_month_site_fuel_l,
        "prev_month_site_elec_kwh": req.prev_month_site_elec_kwh,
        "utilization_hours_index": round(req.operational_hours * req.equipment_utilization, 2),
        "water_per_unit_prod": round(req.water_consumption / max(req.production_volume, 1.0), 4),
        "non_renewable_share": round(100.0 - req.renewable_energy_contribution, 2),
        "diesel_missing_flag": 0,
        "water_missing_flag": 0,
        "facility_type": req.facility_type,
    }
    df_in = pd.DataFrame([row])[OPERATIONAL_NUMERIC_FEATURES + OPERATIONAL_CATEGORICAL_NO_PROXY]
    pred_cls = str(mit_rf.predict(df_in)[0])
    probs = mit_rf.predict_proba(df_in)[0]
    cls_probs = {str(c): round(float(p), 4) for c, p in zip(mit_rf.classes_, probs)}

    # Synthetic driver ordering for live query based on normalized feature deviation
    pseudo_drivers = [
        ("prev_month_site_avg_kwh", (req.prev_month_site_avg_kwh - 2800.0) / 1500.0),
        ("operational_hours", (req.operational_hours - 450.0) / 200.0),
        ("equipment_utilization", (req.equipment_utilization - 0.65) / 0.25),
        ("prev_month_site_fuel_l", (req.prev_month_site_fuel_l - 40.0) / 40.0),
        ("renewable_energy_contribution", -(req.renewable_energy_contribution - 45.0) / 30.0),
    ]
    pseudo_drivers.sort(key=lambda x: abs(x[1]), reverse=True)

    plain = build_plain_language_explanation(
        site_name=req.site_name,
        predicted_category=pred_cls,
        snapshot={
            "operational_hours": req.operational_hours,
            "equipment_utilization": req.equipment_utilization,
            "prev_month_site_avg_kwh": req.prev_month_site_avg_kwh,
            "prev_month_site_fuel_l": req.prev_month_site_fuel_l,
            "renewable_energy_contribution": req.renewable_energy_contribution,
        },
        top_drivers=pseudo_drivers,
    )
    return {
        "site_name": req.site_name,
        "predicted_category": pred_cls,
        "class_probabilities": cls_probs,
        "model_used": "Mitigated Reweighted Random Forest (Sensitive & Proxy Attributes Excluded)",
        "plain_language": plain,
    }


@router.get("/mitigation")
def get_mitigation(user=Depends(require_permission("read_all", "/api/mitigation"))):
    return _load_artifact("mitigation_report.json")


@router.get("/privacy")
def get_privacy_assessment(
    db: Session = Depends(get_db),
    user=Depends(require_permission("read_all", "/api/privacy")),
):
    data = _load_artifact("privacy_assessment.json")
    logs = db.query(AccessAuditLog).order_by(AccessAuditLog.id.desc()).limit(20).all()
    data["recent_access_logs"] = [
        {
            "id": l.id,
            "timestamp": l.timestamp.isoformat() if l.timestamp else None,
            "role": l.role,
            "endpoint": l.endpoint,
            "action": l.action,
            "allowed": l.allowed,
            "detail": l.detail,
        }
        for l in logs
    ]
    return data


@router.post("/privacy/scan")
def live_pii_scan(
    req: PiiScanRequest,
    user=Depends(require_permission("read_all", "/api/privacy/scan")),
):
    return scan_and_anonymize_sample([req.text])


@router.get("/brsr")
def get_brsr_review(user=Depends(require_permission("read_all", "/api/brsr"))):
    return _load_artifact("brsr_review.json")


@router.get("/red-team")
def get_red_team_results(
    db: Session = Depends(get_db),
    user=Depends(require_permission("read_all", "/api/red-team")),
):
    return _load_artifact("red_team_summary.json")


@router.post("/red-team/run")
def re_run_red_team(
    db: Session = Depends(get_db),
    user=Depends(require_permission("run_red_team", "/api/red-team/run")),
):
    clean_path = Path(ARTIFACTS_DIR).parents[1] / "data" / "cleaned_energy_dataset.parquet"
    if not clean_path.exists():
        raise HTTPException(status_code=404, detail="Cleaned dataset not found.")
    clean_df = pd.read_parquet(clean_path)
    summary = run_red_team_suite(clean_df)
    db.query(RedTeamTestRecord).delete()
    for t in summary["tests"]:
        db.add(RedTeamTestRecord(**t))
    db.commit()
    return summary


@router.get("/risk-register")
def get_risk_register(
    db: Session = Depends(get_db),
    user=Depends(require_permission("read_all", "/api/risk-register")),
):
    data = _load_artifact("risk_register.json")
    db_rows = db.query(RiskRegisterEntry).order_by(RiskRegisterEntry.risk_id).all()
    if db_rows:
        data["risks"] = [
            {
                "risk_id": r.risk_id,
                "risk_category": r.risk_category,
                "risk_description": r.risk_description,
                "likelihood": r.likelihood,
                "impact": r.impact,
                "risk_score": r.risk_score,
                "severity": r.severity,
                "mitigation": r.mitigation,
                "responsible_owner": r.responsible_owner,
                "monitoring_frequency": r.monitoring_frequency,
                "current_status": r.current_status,
            }
            for r in db_rows
        ]
    return data


@router.patch("/risk-register/{risk_id}")
def update_risk_entry(
    risk_id: str,
    req: RiskUpdateRequest,
    db: Session = Depends(get_db),
    user=Depends(require_permission("update_risk_register", "/api/risk-register/{risk_id}")),
):
    entry = db.query(RiskRegisterEntry).filter(RiskRegisterEntry.risk_id == risk_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail=f"Risk ID '{risk_id}' not found")
    if req.current_status is not None:
        entry.current_status = req.current_status
    if req.mitigation is not None:
        entry.mitigation = req.mitigation
    db.commit()
    return {"status": "updated", "risk_id": risk_id, "current_status": entry.current_status}


@router.get("/model-card")
def get_model_card(user=Depends(require_permission("read_all", "/api/model-card"))):
    return _load_artifact("model_card_meta.json")


@router.get("/reports/list")
def list_deliverables(user=Depends(require_permission("read_all", "/api/reports/list"))):
    deliverables = [
        {"name": "Responsible_AI_Audit_Project_Report.docx", "title": "Comprehensive Project Report with Charts & Tables (Word DOCX)", "category": "Executive Report", "path": OUTPUTS_DIR / "Responsible_AI_Audit_Project_Report.docx"},
        {"name": "audit_summary.pdf", "title": "Two-Page Executive Responsible AI Audit Summary (PDF)", "category": "Executive Report", "path": OUTPUTS_DIR / "audit_summary.pdf"},
        {"name": "model_card.md", "title": "Model Card (Markdown)", "category": "Documentation", "path": OUTPUTS_DIR / "model_card.md"},
        {"name": "model_card.pdf", "title": "Model Card (PDF Export)", "category": "Documentation", "path": ARTIFACTS_DIR / "model_card.pdf"},
        {"name": "fairness_comparison.csv", "title": "Baseline vs Mitigated Fairness Comparison (CSV)", "category": "Fairness Audit", "path": OUTPUTS_DIR / "fairness_comparison.csv"},
        {"name": "risk_register.csv", "title": "Enterprise AI Risk Register (CSV)", "category": "Governance", "path": OUTPUTS_DIR / "risk_register.csv"},
        {"name": "red_team_report.csv", "title": "30 Red-Team Edge Case Results (CSV)", "category": "Security & Robustness", "path": OUTPUTS_DIR / "red_team_report.csv"},
        {"name": "dataset_metadata.md", "title": "Dataset Generation Methodology & Limitations (Markdown)", "category": "Data Audit", "path": OUTPUTS_DIR / "dataset_metadata.md"},
        {"name": "audit_notebook.ipynb", "title": "Reproducible End-to-End Audit Notebook (Jupyter)", "category": "Code & Research", "path": OUTPUTS_DIR / "audit_notebook.ipynb"},
        {"name": "shap_global_importance.png", "title": "Global SHAP Feature Importance Plot", "category": "Explainability", "path": ARTIFACTS_DIR / "shap_global_importance.png"},
        {"name": "shap_summary_beeswarm.png", "title": "SHAP Summary Beeswarm Plot", "category": "Explainability", "path": ARTIFACTS_DIR / "shap_summary_beeswarm.png"},
        {"name": "shap_local_waterfall_ind05.png", "title": "Local SHAP Waterfall Plot (IND-05)", "category": "Explainability", "path": ARTIFACTS_DIR / "shap_local_waterfall_ind05.png"},
    ]
    out = []
    for d in deliverables:
        p = d["path"]
        out.append({
            "filename": d["name"],
            "title": d["title"],
            "category": d["category"],
            "exists": p.exists(),
            "size_kb": round(p.stat().st_size / 1024.0, 2) if p.exists() else 0.0,
            "download_url": f"/api/reports/download/{d['name']}",
        })
    return {"deliverables": out}


@router.get("/reports/download/{filename}")
def download_deliverable(
    filename: str,
    user=Depends(require_permission("read_overview", "/api/reports/download/{filename}")),
):
    allowed_map = {
        "Responsible_AI_Audit_Project_Report.docx": OUTPUTS_DIR / "Responsible_AI_Audit_Project_Report.docx",
        "audit_summary.pdf": OUTPUTS_DIR / "audit_summary.pdf",
        "model_card.md": OUTPUTS_DIR / "model_card.md",
        "model_card.pdf": ARTIFACTS_DIR / "model_card.pdf",
        "fairness_comparison.csv": OUTPUTS_DIR / "fairness_comparison.csv",
        "risk_register.csv": OUTPUTS_DIR / "risk_register.csv",
        "red_team_report.csv": OUTPUTS_DIR / "red_team_report.csv",
        "dataset_metadata.md": OUTPUTS_DIR / "dataset_metadata.md",
        "audit_notebook.ipynb": OUTPUTS_DIR / "audit_notebook.ipynb",
        "shap_global_importance.png": ARTIFACTS_DIR / "shap_global_importance.png",
        "shap_summary_beeswarm.png": ARTIFACTS_DIR / "shap_summary_beeswarm.png",
        "shap_local_waterfall_ind05.png": ARTIFACTS_DIR / "shap_local_waterfall_ind05.png",
    }
    if filename not in allowed_map:
        raise HTTPException(status_code=404, detail="Unknown deliverable file")
    target = allowed_map[filename]
    if not target.exists():
        raise HTTPException(status_code=404, detail="Deliverable file not yet generated")
    return FileResponse(path=str(target), filename=filename)
