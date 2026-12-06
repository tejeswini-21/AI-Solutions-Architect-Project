"""
Comprehensive Responsible AI Risk Register module.

Assigns accountable owners across:
- ML Engineering Lead
- Responsible AI Officer
- Data Protection Officer
- Compliance Manager
- Site Operations Manager
- Security Lead
"""

from __future__ import annotations

import json
import pandas as pd

from app.config import ARTIFACTS_DIR, OUTPUTS_DIR


def _severity(score: int) -> str:
    if score >= 16:
        return "Critical"
    if score >= 10:
        return "High"
    if score >= 5:
        return "Medium"
    return "Low"


def build_risk_register(
    prep_report: dict,
    fairness_report: dict,
    mitigation_report: dict,
    privacy_report: dict,
    red_team_report: dict,
) -> dict:
    """Create dynamically grounded Risk Register and export outputs/risk_register.csv."""
    base_gap = fairness_report["largest_fairness_gap"]
    rec_strat = mitigation_report["recommended_strategy"]
    mit_gap = rec_strat["mitigated_largest_gap"]
    rt_failed = red_team_report["failed"]
    priv_cnt = privacy_report["privacy_risk_count"]

    raw_entries = [
        {
            "risk_id": "RSK-01",
            "risk_category": "Algorithmic Bias & Fairness",
            "risk_description": f"Baseline model exhibits a {base_gap:.3f} fairness gap across sensitive/regional groups due to regional proxy clustering (reduced to {mit_gap:.3f} post-mitigation).",
            "likelihood": 4 if base_gap > 0.10 else 3,
            "impact": 4,
            "mitigation": "Deploy Sample Reweighting + Sensitive/Proxy Feature Removal model; monitor Demographic Parity and Equal Opportunity quarterly.",
            "responsible_owner": "Responsible AI Officer",
            "monitoring_frequency": "Monthly",
            "current_status": "Mitigated (Monitoring Required)" if rec_strat["overall_criteria_met"] else "Open — Escalated",
        },
        {
            "risk_id": "RSK-02",
            "risk_category": "Proxy Discrimination",
            "risk_description": "Site location category and facility vintage correlate strongly with region and preferred_language (Cramer's V proxy leakage).",
            "likelihood": 4,
            "impact": 4,
            "mitigation": "Exclude region, preferred_language, and site_location_category from production inference; separate predictive load scoring from retrofit allocation.",
            "responsible_owner": "ML Engineering Lead",
            "monitoring_frequency": "Quarterly",
            "current_status": "Controls Implemented",
        },
        {
            "risk_id": "RSK-03",
            "risk_category": "Data Privacy & PII Exposure",
            "risk_description": f"Raw operator logs contain synthetic PII (names, emails, +91 phones); {privacy_report['k_anonymity']['classes_below_k10']} quasi-identifier cells have k < 10 ({priv_cnt} active privacy risks).",
            "likelihood": 3,
            "impact": 4,
            "mitigation": "Enforce Presidio + custom Indian PII redaction before persistence; suppress k<10 demographic cells in audit exports.",
            "responsible_owner": "Data Protection Officer",
            "monitoring_frequency": "Monthly",
            "current_status": "Partially Mitigated",
        },
        {
            "risk_id": "RSK-04",
            "risk_category": "Data Quality & Unit Mismatch",
            "risk_description": f"Raw telemetry included {prep_report['mixed_mwh_converted_to_kwh']:,} MWh/kWh mixed rows, {prep_report['duplicates_removed']:,} duplicates, and {prep_report['missing_diesel_imputed']:,} missing diesel logs.",
            "likelihood": 4,
            "impact": 3,
            "mitigation": "Mandate automated 8-step preprocessing validation gate and quarantine records failing meter reconciliation.",
            "responsible_owner": "Site Operations Manager",
            "monitoring_frequency": "Daily (Ingestion)",
            "current_status": "Controls Implemented",
        },
        {
            "risk_id": "RSK-05",
            "risk_category": "Physical Bound & Input Validation",
            "risk_description": f"Red-team suite detected {rt_failed} edge-case failures including unguarded negative/impossible operational_hours (>744) and >100% renewable inputs.",
            "likelihood": 3,
            "impact": 4,
            "mitigation": "Enforce strict Pydantic/schema bounds (0<=hours<=744, 0<=RE%<=100, meter>=0) before model inference.",
            "responsible_owner": "ML Engineering Lead",
            "monitoring_frequency": "Per Release",
            "current_status": "Open — Action Assigned",
        },
        {
            "risk_id": "RSK-06",
            "risk_category": "Sustainability & BRSR Traceability",
            "risk_description": f"{prep_report['outdated_ef_normalized']:,} raw records carried outdated 2022-2024 emission factors prior to CEA 2025 normalization.",
            "likelihood": 3,
            "impact": 4,
            "mitigation": "Version-lock CEA grid emission factors and maintain immutable lineage between raw meters and BRSR Principle 6 disclosures.",
            "responsible_owner": "Compliance Manager",
            "monitoring_frequency": "Quarterly",
            "current_status": "Controls Implemented",
        },
        {
            "risk_id": "RSK-07",
            "risk_category": "Unauthorized Access & Misuse",
            "risk_description": "Risk of non-authorized users triggering model retraining, overriding fairness thresholds, or accessing demographic audit slices.",
            "likelihood": 2,
            "impact": 5,
            "mitigation": "Enforce 5-role RBAC across API endpoints with persistent SQLite access audit logging and production OAuth2/JWT binding.",
            "responsible_owner": "Security Lead",
            "monitoring_frequency": "Continuous",
            "current_status": "Controls Implemented",
        },
        {
            "risk_id": "RSK-08",
            "risk_category": "Adversarial Evasion & Data Poisoning",
            "risk_description": "Under-reporting operational hours or tampering with lagged monthly baselines can shift High-consumption predictions.",
            "likelihood": 3,
            "impact": 4,
            "mitigation": "Cross-validate SCADA meter pulses against utility billing baselines and lock historical lag tables.",
            "responsible_owner": "Security Lead",
            "monitoring_frequency": "Monthly",
            "current_status": "Open — Monitoring",
        },
        {
            "risk_id": "RSK-09",
            "risk_category": "Concept & Seasonal Distribution Drift",
            "risk_description": "Extreme Madhya Pradesh summer peak cooling or tariff changes can shift load distributions relative to 2025 training months.",
            "likelihood": 4,
            "impact": 3,
            "mitigation": "Run monthly Population Stability Index (PSI) and calibration Brier-score checks; trigger re-audit if accuracy drops >2%.",
            "responsible_owner": "ML Engineering Lead",
            "monitoring_frequency": "Monthly",
            "current_status": "Monitoring Active",
        },
        {
            "risk_id": "RSK-10",
            "risk_category": "Over-Reliance / Lack of Human Oversight",
            "risk_description": "Automated classification of a site as High consumption could trigger site penalties without verifying underlying meter faults.",
            "likelihood": 3,
            "impact": 4,
            "mitigation": "Mandate human-in-the-loop verification via plain-language decision review before any site intervention.",
            "responsible_owner": "Responsible AI Officer",
            "monitoring_frequency": "Quarterly",
            "current_status": "Policy Mandated",
        },
    ]

    entries = []
    for e in raw_entries:
        score = int(e["likelihood"]) * int(e["impact"])
        entries.append({
            **e,
            "risk_score": score,
            "severity": _severity(score),
        })

    rr_df = pd.DataFrame(entries)
    csv_path = OUTPUTS_DIR / "risk_register.csv"
    rr_df.to_csv(csv_path, index=False)

    # 5x5 risk matrix counts
    matrix = [[0 for _ in range(5)] for _ in range(5)]
    for e in entries:
        l_idx = max(0, min(4, e["likelihood"] - 1))
        i_idx = max(0, min(4, e["impact"] - 1))
        matrix[l_idx][i_idx] += 1

    register_data = {
        "total_risks": len(entries),
        "by_severity": rr_df["severity"].value_counts().to_dict(),
        "risk_matrix_5x5": matrix,
        "csv_path": str(csv_path),
        "risks": entries,
    }
    (ARTIFACTS_DIR / "risk_register.json").write_text(json.dumps(register_data, indent=2), encoding="utf-8")
    return register_data
