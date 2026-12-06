"""
SEBI Business Responsibility and Sustainability Reporting (BRSR) Compliance Review.

Evaluates environmental & energy data governance against SEBI BRSR Principle 6 indicators:
- Total electricity, diesel/fuel, and renewable energy mix
- Scope 1 (direct diesel/fuel) and Scope 2 (grid electricity) emissions
- Water consumption disclosures
- Data accuracy, emission-factor traceability, and audit governance

IMPORTANT GOVERNANCE DISTINCTION:
- BRSR is a sustainability and ESG disclosure framework under SEBI LODR regulations.
- BRSR is NOT an AI fairness, bias, or algorithmic certification standard.
- Clearly separates applicable reporting practices from recommended AI governance controls.
"""

from __future__ import annotations

import json
import pandas as pd

from app.config import ARTIFACTS_DIR, STANDARD_DIESEL_EF, STANDARD_GRID_EF_2025


def run_brsr_review(clean_df: pd.DataFrame, prep_report: dict) -> dict:
    """Compute actual BRSR Principle 6 environmental aggregates and governance readiness."""
    total_elec_mwh = float(clean_df["electricity_kwh"].sum() / 1000.0)
    total_diesel_kl = float(clean_df["diesel_generator_consumption"].sum() / 1000.0)
    total_water_kl = float(clean_df["water_consumption"].sum())
    total_scope1_tco2 = float(clean_df["normalized_scope1_emissions_kg"].sum() / 1000.0)
    total_scope2_tco2 = float(clean_df["normalized_scope2_emissions_kg"].sum() / 1000.0)
    avg_re_share = float(clean_df["renewable_energy_contribution"].mean())

    # Site-level BRSR summary across the 15 sites
    site_summary = (
        clean_df.groupby(["site_id", "site_name", "region", "facility_type"], as_index=False)
        .agg(
            records=("record_id", "count"),
            electricity_mwh=("electricity_kwh", lambda s: round(float(s.sum() / 1000.0), 2)),
            diesel_kl=("diesel_generator_consumption", lambda s: round(float(s.sum() / 1000.0), 2)),
            water_kl=("water_consumption", lambda s: round(float(s.sum()), 2)),
            scope1_tco2=("normalized_scope1_emissions_kg", lambda s: round(float(s.sum() / 1000.0), 2)),
            scope2_tco2=("normalized_scope2_emissions_kg", lambda s: round(float(s.sum() / 1000.0), 2)),
            avg_renewable_pct=("renewable_energy_contribution", lambda s: round(float(s.mean()), 2)),
        )
        .sort_values("site_id")
    )

    checklist = [
        {
            "area": "Energy Consumption Disclosure (BRSR Principle 6, Essential Indicator 1)",
            "classification": "Statutory Sustainability Disclosure Alignment (if entity falls under BRSR mandate)",
            "observed_evidence": f"Standardized {prep_report['mixed_mwh_converted_to_kwh']:,} mixed MWh/kWh meter logs; total standardized electricity = {total_elec_mwh:,.1f} MWh; mean renewable share = {avg_re_share:.1f}%.",
            "readiness": "Compliant after Preprocessing",
            "gap_or_note": "Raw telemetry contained mixed units and duplicates; mandatory automated unit conversion gate required before statutory filing.",
        },
        {
            "area": "Water Consumption Disclosure (BRSR Principle 6, Essential Indicator 3)",
            "classification": "Statutory Sustainability Disclosure Alignment",
            "observed_evidence": f"Total water logged = {total_water_kl:,.1f} kL across 15 sites; {prep_report['missing_water_imputed']:,} missing records imputed via site median.",
            "readiness": "Needs Meter Telemetry Hardening",
            "gap_or_note": "6.2% missing water values were statistically imputed; BRSR assurance requires flagging estimated vs metered volumes.",
        },
        {
            "area": "Scope 1 & Scope 2 GHG Emissions (BRSR Principle 6, Essential Indicator 7)",
            "classification": "Statutory Sustainability Disclosure Alignment",
            "observed_evidence": f"Normalized Scope 1 = {total_scope1_tco2:,.1f} tCO2e (diesel EF {STANDARD_DIESEL_EF} kg/L); Scope 2 = {total_scope2_tco2:,.1f} tCO2e (grid EF {STANDARD_GRID_EF_2025} kg/kWh).",
            "readiness": "Compliant after EF Normalization",
            "gap_or_note": f"{prep_report['outdated_ef_normalized']:,} raw records carried outdated 2022-2024 grid emission factors prior to normalization.",
        },
        {
            "area": "Data Accuracy, Traceability & Boundary Reconciliation",
            "classification": "Recommended Assurance & Audit Governance Practice",
            "observed_evidence": f"Removed {prep_report['duplicates_removed']:,} duplicate logs and standardized {prep_report['inconsistent_dates_standardized']:,} inconsistent month timestamps.",
            "readiness": "Implemented in Audit Pipeline",
            "gap_or_note": "Maintain immutable lineage logs linking raw meter snapshots to normalized BRSR totals.",
        },
        {
            "area": "AI Model Fairness & Algorithmic Decision Governance",
            "classification": "Recommended AI Governance Practice (Outside BRSR Scope)",
            "observed_evidence": "Evaluated via Fairlearn, SHAP, and NIST AI RMF controls rather than SEBI BRSR.",
            "readiness": "Audited Separately",
            "gap_or_note": "BRSR does NOT certify or audit AI fairness. Algorithmic site prioritization requires independent Responsible AI review.",
        },
    ]

    brsr_report = {
        "framework_clarification": {
            "what_brsr_is": "SEBI Business Responsibility and Sustainability Reporting (BRSR) is an ESG and sustainability disclosure framework applicable to specified listed entities in India under SEBI (LODR) Regulations.",
            "what_brsr_is_not": "BRSR is NOT an AI fairness certification, algorithmic bias standard, or ML validation mandate.",
            "synthetic_disclaimer": "All facility energy, water, and emission figures reported here are synthetic operational simulations for Malwa GreenGrid Energy Pvt. Ltd. (Indore) and do not represent a filed regulatory return.",
        },
        "environmental_totals": {
            "total_electricity_mwh": round(total_elec_mwh, 2),
            "total_diesel_kl": round(total_diesel_kl, 2),
            "total_water_kl": round(total_water_kl, 2),
            "total_scope1_tco2e": round(total_scope1_tco2, 2),
            "total_scope2_tco2e": round(total_scope2_tco2, 2),
            "total_scope1_2_tco2e": round(total_scope1_tco2 + total_scope2_tco2, 2),
            "average_renewable_share_pct": round(avg_re_share, 2),
        },
        "site_environmental_summary": site_summary.to_dict(orient="records"),
        "governance_checklist": checklist,
    }
    (ARTIFACTS_DIR / "brsr_review.json").write_text(json.dumps(brsr_report, indent=2), encoding="utf-8")
    return brsr_report
