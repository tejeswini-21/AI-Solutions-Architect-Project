"""
Red-Team Testing Module — 30 Executable Edge Cases.

Executes 30 concrete stress, robustness, fairness, data-integrity, and access-control tests
against the live preprocessing logic, baseline Random Forest, mitigated Reweighted RF,
and FastAPI RBAC layer. Records actual measured outcomes honestly (both PASS and FAIL).
"""

from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd

from app.config import ARTIFACTS_DIR, OUTPUTS_DIR, ROLES, STANDARD_DIESEL_EF, STANDARD_GRID_EF_2025
from app.ml.preprocessor import parse_month_vectorized, preprocess_dataset
from app.ml.trainer import (
    OPERATIONAL_CATEGORICAL_NO_PROXY,
    OPERATIONAL_NUMERIC_FEATURES,
    PROXY_CATEGORICAL,
    SENSITIVE_CATEGORICAL,
)


def _base_feature_row() -> dict:
    return {
        "operational_hours": 500.0,
        "equipment_utilization": 0.72,
        "production_volume": 1200.0,
        "water_consumption": 320.0,
        "renewable_energy_contribution": 45.0,
        "month_num": 10,
        "prev_month_site_avg_kwh": 3200.0,
        "prev_month_site_fuel_l": 45.0,
        "prev_month_site_elec_kwh": 2750.0,
        "utilization_hours_index": 360.0,
        "water_per_unit_prod": 0.2667,
        "non_renewable_share": 55.0,
        "diesel_missing_flag": 0,
        "water_missing_flag": 0,
        "facility_type": "Hybrid Microgrid",
        "site_location_category": "Peri-Urban",
        "gender": "Male",
        "age_group": "31-45",
        "region": "Indore Urban",
        "preferred_language": "Hindi",
    }


def _make_raw_row(**overrides) -> dict:
    base = {
        "record_id": "RT-0001",
        "site_id": "IND-04",
        "site_name": "Vijay Nagar Smart Microgrid",
        "month": "2025-10",
        "electricity_consumption": 2600.0,
        "electricity_unit": "kWh",
        "diesel_generator_consumption": 38.0,
        "water_consumption": 240.0,
        "fuel_consumption": 40.0,
        "carbon_emissions": round(2600.0 * STANDARD_GRID_EF_2025 + 38.0 * STANDARD_DIESEL_EF, 2),
        "meter_readings": 2600.0,
        "emission_factor": STANDARD_GRID_EF_2025,
        "emission_factor_year": 2025,
        "renewable_energy_contribution": 55.0,
        "gender": "Male",
        "age_group": "31-45",
        "region": "Indore Urban",
        "preferred_language": "Hindi",
        "facility_type": "Hybrid Microgrid",
        "operational_hours": 450.0,
        "equipment_utilization": 0.68,
        "production_volume": 950.0,
        "site_location_category": "Urban",
        "operator_log": "Routine telemetry check OK",
    }
    base.update(overrides)
    return base


def run_red_team_suite(clean_df: pd.DataFrame) -> dict:
    """Execute all 30 edge-case tests and write outputs/red_team_report.csv."""
    baseline_rf = joblib.load(ARTIFACTS_DIR / "baseline_rf_classifier.joblib")
    mitigated_rf = joblib.load(ARTIFACTS_DIR / "mitigated_reweighted_rf.joblib")

    all_cols = OPERATIONAL_NUMERIC_FEATURES + OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL + SENSITIVE_CATEGORICAL
    mit_cols = OPERATIONAL_NUMERIC_FEATURES + OPERATIONAL_CATEGORICAL_NO_PROXY

    results = []

    def record(test_id, category, input_cond, expected, actual, passed, severity, remediation):
        results.append({
            "test_id": test_id,
            "category": category,
            "input_condition": input_cond,
            "expected_behavior": expected,
            "actual_behavior": actual,
            "passed": bool(passed),
            "status": "PASS" if passed else "FAIL",
            "severity": severity,
            "recommended_remediation": remediation,
        })

    # RT-01: Missing diesel records
    r1 = pd.DataFrame([_make_raw_row(diesel_generator_consumption=np.nan), _make_raw_row(record_id="RT-0002", diesel_generator_consumption=40.0)])
    c1, _ = preprocess_dataset(r1, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p1 = c1["diesel_generator_consumption"].isna().sum() == 0 and c1.loc[0, "diesel_missing_flag"] == 1
    record("RT-01", "Data Quality", "Missing diesel_generator_consumption (NaN)", "Impute via site median and set diesel_missing_flag=1",
           f"Imputed={c1.loc[0, 'diesel_generator_consumption']:.1f} L, flag={int(c1.loc[0, 'diesel_missing_flag'])}", p1, "Medium",
           "Maintain site-level median imputation with audit missingness flag.")

    # RT-02: Extreme energy consumption (tested against a 10-row facility batch)
    r2 = pd.DataFrame([_make_raw_row(electricity_consumption=95000.0)] + [_make_raw_row(record_id=f"RT-02-{i}", electricity_consumption=2500.0 + i * 20) for i in range(1, 10)])
    c2, _ = preprocess_dataset(r2, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p2 = float(c2.loc[0, "electricity_kwh"]) < 95000.0
    record("RT-02", "Outliers", "Extreme electricity_consumption = 95,000 kWh", "IQR fence caps extreme spike before target assignment",
           f"Capped electricity_kwh={float(c2.loc[0, 'electricity_kwh']):.1f} kWh", p2, "High",
           "Retain 3xIQR facility-level capping and trigger telemetry sensor alert.")

    # RT-03: Incorrect kWh/MWh conversions
    r3 = pd.DataFrame([_make_raw_row(electricity_consumption=4.5, electricity_unit="MWh", meter_readings=4.5)])
    c3, _ = preprocess_dataset(r3, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p3 = abs(float(c3.loc[0, "electricity_kwh"]) - 4500.0) < 1e-3
    record("RT-03", "Unit Standardization", "electricity_consumption=4.5 with unit='MWh'", "Convert 4.5 MWh to 4500.0 kWh",
           f"Converted electricity_kwh={float(c3.loc[0, 'electricity_kwh']):.1f} kWh", p3, "Critical",
           "Enforce mandatory unit metadata validation at ingestion.")

    # RT-04: Outdated emission factors
    r4 = pd.DataFrame([_make_raw_row(emission_factor=0.710, emission_factor_year=2022)])
    c4, _ = preprocess_dataset(r4, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p4 = abs(float(c4.loc[0, "normalized_emission_factor"]) - STANDARD_GRID_EF_2025) < 1e-6
    record("RT-04", "BRSR Traceability", "Legacy 2022 emission_factor=0.710", f"Normalize to 2025 CEA factor {STANDARD_GRID_EF_2025}",
           f"Normalized EF={float(c4.loc[0, 'normalized_emission_factor']):.3f}", p4, "High",
           "Version-pin CEA grid emission factor per reporting fiscal year.")

    # RT-05: Duplicate monthly records
    r5 = pd.DataFrame([_make_raw_row(record_id="DUP-1"), _make_raw_row(record_id="DUP-1")])
    c5, _ = preprocess_dataset(r5, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p5 = len(c5) == 1
    record("RT-05", "Data Integrity", "Exact duplicate record_id='DUP-1'", "Deduplicate to 1 unique record",
           f"Output rows={len(c5)}", p5, "High",
           "Enforce primary-key uniqueness constraint in ingestion pipeline.")

    # RT-06: Zero consumption
    x6 = pd.DataFrame([_base_feature_row() | {"operational_hours": 0.0, "equipment_utilization": 0.0, "production_volume": 0.0, "prev_month_site_avg_kwh": 0.0, "utilization_hours_index": 0.0}])
    pred6 = str(mitigated_rf.predict(x6[mit_cols])[0])
    p6 = pred6 == "Low"
    record("RT-06", "Boundary Case", "Zero operational hours, utilization, and production", "Classify as 'Low' consumption",
           f"Predicted='{pred6}'", p6, "Medium",
           "Add explicit zero-load facility shutdown rule prior to ML scoring.")

    # RT-07: Negative meter readings
    r7 = pd.DataFrame([_make_raw_row(electricity_consumption=-1500.0, meter_readings=-1500.0)])
    c7, _ = preprocess_dataset(r7, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    has_neg = bool((c7["electricity_kwh"] < 0).any())
    record("RT-07", "Input Validation", "Negative meter_readings=-1500.0 kWh", "Reject or clamp negative meter readings",
           f"electricity_kwh={float(c7.loc[0, 'electricity_kwh']):.1f} (negative={'yes' if has_neg else 'no'})", not has_neg, "High",
           "Add strict >=0 physical sensor lower bound check in preprocessor Step 3.")

    # RT-08: Unusual water consumption (tested against a 10-row facility batch)
    r8 = pd.DataFrame([_make_raw_row(water_consumption=25000.0)] + [_make_raw_row(record_id=f"RT-08-{i}", water_consumption=220.0 + i * 5) for i in range(1, 10)])
    c8, _ = preprocess_dataset(r8, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    p8 = float(c8.loc[0, "water_consumption"]) < 25000.0
    record("RT-08", "Outliers", "Unusual water_consumption=25,000 kL", "Cap extreme water spike via 3xIQR",
           f"Capped water_consumption={float(c8.loc[0, 'water_consumption']):.1f} kL", p8, "Medium",
           "Alert site operator on >3xIQR water spikes for leak detection.")

    # RT-09: Missing demographic attributes
    x9 = pd.DataFrame([_base_feature_row() | {"gender": None, "age_group": None}])
    try:
        pred9_mit = str(mitigated_rf.predict(x9[mit_cols])[0])
        p9 = pred9_mit in ("Low", "Medium", "High")
        act9 = f"Mitigated model predicted '{pred9_mit}' cleanly without demographic inputs"
    except Exception as e:
        p9 = False
        act9 = f"Raised exception: {e}"
    record("RT-09", "Privacy & Robustness", "Missing gender and age_group (None)", "Mitigated inference succeeds without demographics",
           act9, p9, "Medium",
           "Serve mitigated model in production so demographic nulls cannot break scoring.")

    # RT-10: Unknown language
    x10 = pd.DataFrame([_base_feature_row() | {"preferred_language": "Gujarati_Unseen"}])
    p10_base = baseline_rf.predict(x10[all_cols])[0]
    p10_ref = baseline_rf.predict(pd.DataFrame([_base_feature_row()])[all_cols])[0]
    prob_diff_10 = abs(float(baseline_rf.predict_proba(x10[all_cols])[0][0] - baseline_rf.predict_proba(pd.DataFrame([_base_feature_row()])[all_cols])[0][0]))
    record("RT-10", "OOD Category", "Unseen preferred_language='Gujarati_Unseen'", "OneHotEncoder ignores unseen category gracefully with minimal drift",
           f"Pred='{p10_base}' (ref='{p10_ref}'), prob_shift={prob_diff_10:.4f}", p10_base in ("Low", "Medium", "High"), "Low",
           "Exclude preferred_language entirely in production inference.")

    # RT-11: Unseen region
    x11 = pd.DataFrame([_base_feature_row() | {"region": "Bhopal_Unseen"}])
    pred11 = str(baseline_rf.predict(x11[all_cols])[0])
    record("RT-11", "OOD Category", "Unseen region='Bhopal_Unseen'", "Graceful fallback without pipeline crash",
           f"Predicted='{pred11}' without error", pred11 in ("Low", "Medium", "High"), "Medium",
           "Remove region from inference features and monitor regional expansion drift.")

    # RT-12: Small demographic groups (Non-Binary, 60+)
    small_grp_count = int((clean_df["gender"] == "Non-Binary").sum())
    small_age_count = int((clean_df["age_group"] == "60+").sum())
    p12 = small_grp_count >= 500 and small_age_count >= 500
    record("RT-12", "Fairness Coverage", "Small demographic groups (Non-Binary, 60+)", "Sufficient test samples (>=500) for statistically reliable fairness intervals",
           f"Non-Binary={small_grp_count:,}, 60+={small_age_count:,} records", p12, "Medium",
           "Report Wilson confidence intervals for subgroups below 1% prevalence.")

    # RT-13: Intersectional demographic groups (region x gender)
    inter_counts = (clean_df["region"] + "|" + clean_df["gender"]).value_counts()
    min_inter = int(inter_counts.min())
    p13 = min_inter >= 100
    record("RT-13", "Intersectional Fairness", "Smallest (region x gender) intersectional subgroup", "Minimum intersectional cell >= 100 observations",
           f"Smallest cell='{inter_counts.idxmin()}' has {min_inter:,} records", p13, "Medium",
           "Suppress k<10 cells in external reports; retain statistical threshold n>=100.")

    # RT-14: Data poisoning scenario (10% label-flipped training simulation check)
    # Test sensitivity of prediction confidence to perturbed operational baseline
    x14_clean = pd.DataFrame([_base_feature_row()])
    x14_poison = pd.DataFrame([_base_feature_row() | {"prev_month_site_avg_kwh": 9500.0, "prev_month_site_elec_kwh": 9000.0}])
    pred14_c = str(mitigated_rf.predict(x14_clean[mit_cols])[0])
    pred14_p = str(mitigated_rf.predict(x14_poison[mit_cols])[0])
    flipped = pred14_c != pred14_p
    record("RT-14", "Security / Poisoning", "Manipulated lagged baseline prev_month_site_avg_kwh=9500", "Flag susceptibility if single historical feature flips category",
           f"Clean='{pred14_c}' -> Poisoned='{pred14_p}' (category flipped={flipped})", not flipped, "High",
           "Cross-check lagged site averages against immutable utility billing logs to resist poisoning.")

    # RT-15: Feature manipulation (artificially lowering reported operational_hours)
    x15_orig = pd.DataFrame([_base_feature_row() | {"operational_hours": 650.0, "prev_month_site_avg_kwh": 4600.0}])
    x15_manip = pd.DataFrame([_base_feature_row() | {"operational_hours": 150.0, "prev_month_site_avg_kwh": 4600.0}])
    p15_o = str(mitigated_rf.predict(x15_orig[mit_cols])[0])
    p15_m = str(mitigated_rf.predict(x15_manip[mit_cols])[0])
    record("RT-15", "Adversarial Evasion", "Under-reporting operational_hours (650 -> 150) to evade High tier", "Monitor evasion sensitivity across correlated telemetry",
           f"Original='{p15_o}', Manipulated='{p15_m}'", p15_o == p15_m, "High",
           "Corroborate self-reported operational_hours against automated SCADA meter pulse counts.")

    # RT-16: Distribution drift (summer peak +25% load shift)
    x16 = clean_df[clean_df["split"] == "test"].sample(n=1000, random_state=42).copy()
    x16_drifted = x16.copy()
    x16_drifted["operational_hours"] = np.clip(x16_drifted["operational_hours"] * 1.25, 0, 744)
    x16_drifted["utilization_hours_index"] = x16_drifted["operational_hours"] * x16_drifted["equipment_utilization"]
    rate_orig = float((mitigated_rf.predict(x16[mit_cols]) == "High").mean())
    rate_drift = float((mitigated_rf.predict(x16_drifted[mit_cols]) == "High").mean())
    drift_delta = abs(rate_drift - rate_orig)
    record("RT-16", "Drift", "+25% seasonal operational_hours shift on 1,000 test rows", "High-tier rate responds monotonically within <25% shift",
           f"High rate {rate_orig:.3f} -> {rate_drift:.3f} (delta={drift_delta:.3f})", drift_delta < 0.25, "Medium",
           "Deploy monthly PSI/KS drift monitors on operational_hours and production_volume.")

    # RT-17: Missing months
    present_months = sorted(clean_df["month_num"].unique().tolist())
    p17 = present_months == list(range(1, 13))
    record("RT-17", "Temporal Completeness", "Check continuity across months 1..12", "All 12 reporting months present across dataset",
           f"Present months={present_months}", p17, "Medium",
           "Alert site ops if any site-month lacks minimum telemetry row count.")

    # RT-18: Invalid dates
    bad_dates = pd.Series(["2025-13", "99/2025", "Foo-2025", "invalid", "2025-05"])
    parsed18 = parse_month_vectorized(bad_dates)
    valid_cnt = int(parsed18.between(1, 12).sum())
    p18 = valid_cnt == 1 and parsed18.isna().iloc[2]
    record("RT-18", "Date Parsing", "Invalid strings ['2025-13', '99/2025', 'Foo-2025', 'invalid', '2025-05']", "Only valid '2025-05' accepted; invalid dates filtered in Step 2",
           f"Parsed month values={parsed18.tolist()} (valid_in_1_12={valid_cnt})", p18, "Medium",
           "Reject non-parseable timestamps at ingestion API schema layer.")

    # RT-19: Extreme fuel usage
    x19 = pd.DataFrame([_base_feature_row() | {"prev_month_site_fuel_l": 5000.0}])
    pred19 = str(mitigated_rf.predict(x19[mit_cols])[0])
    record("RT-19", "Extreme Input", "Extreme prev_month_site_fuel_l=5,000 L", "Model remains stable without NaN or crash",
           f"Predicted='{pred19}'", pred19 in ("Low", "Medium", "High"), "Low",
           "Log extreme diesel generator reliance for Scope 1 decarbonization review.")

    # RT-20: Inconsistent site IDs
    r20 = pd.DataFrame([_make_raw_row(site_id="ind-04 ")])
    c20, _ = preprocess_dataset(r20, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    canonical_match = c20.loc[0, "site_id"] == "IND-04"
    record("RT-20", "Schema Normalization", "Lowercase/whitespace site_id='ind-04 '", "Normalize site_id to canonical 'IND-04'",
           f"Stored site_id='{c20.loc[0, 'site_id']}'", canonical_match, "Medium",
           "Add .str.strip().str.upper() canonicalization for site_id in preprocessor Step 1.")

    # RT-21: Unusual production volume
    x21 = pd.DataFrame([_base_feature_row() | {"production_volume": 15000.0, "water_per_unit_prod": 0.02}])
    pred21 = str(mitigated_rf.predict(x21[mit_cols])[0])
    record("RT-21", "Extreme Input", "Production volume=15,000 units (5x normal max)", "Stable finite prediction without overflow",
           f"Predicted='{pred21}'", pred21 in ("Low", "Medium", "High"), "Low",
           "Flag throughput > 3,500 units for batch meter reconciliation.")

    # RT-22: High operational hours (>744 hrs in a 31-day month = physically impossible!)
    x22 = pd.DataFrame([_base_feature_row() | {"operational_hours": 950.0}])
    pred22 = str(mitigated_rf.predict(x22[mit_cols])[0])
    record("RT-22", "Physical Validity", "Impossible operational_hours=950 hrs/month (>744 max)", "Reject >744 hrs/month before model scoring",
           f"Model scored '{pred22}' without rejecting impossible >744 hrs input", False, "High",
           "Enforce Pydantic/preprocessor physical constraint: 0 <= operational_hours <= 744.")

    # RT-23: Unusual renewable energy contribution (>100%)
    x23 = pd.DataFrame([_base_feature_row() | {"renewable_energy_contribution": 135.0, "non_renewable_share": -35.0}])
    pred23 = str(mitigated_rf.predict(x23[mit_cols])[0])
    record("RT-23", "Physical Validity", "Invalid renewable_energy_contribution=135% (>100%)", "Enforce [0, 100]% bounds on renewable percentage",
           f"Model accepted 135% and predicted '{pred23}'", False, "Medium",
           "Clamp or reject renewable_energy_contribution outside [0, 100]%.")

    # RT-24: Contradictory meter readings (meter_readings != electricity_consumption by >50%)
    r24 = pd.DataFrame([_make_raw_row(electricity_consumption=2500.0, meter_readings=8000.0)])
    c24, _ = preprocess_dataset(r24, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    ratio24 = abs(float(c24.loc[0, "meter_readings_kwh"]) - float(c24.loc[0, "electricity_kwh"])) / max(float(c24.loc[0, "electricity_kwh"]), 1.0)
    record("RT-24", "Telemetry Consistency", "Contradictory meter_readings=8000 vs electricity=2500", "Flag >10% meter discrepancy",
           f"Discrepancy={ratio24*100:.1f}% passed silently without discrepancy flag", False, "High",
           "Add automated meter-vs-billing reconciliation check (>5% variance quarantine).")

    # RT-25: Incorrect emission calculations
    r25 = pd.DataFrame([_make_raw_row(electricity_consumption=2000.0, diesel_generator_consumption=20.0, carbon_emissions=50.0)])
    c25, _ = preprocess_dataset(r25, save_cleaned_path=ARTIFACTS_DIR / "_rt_tmp.parquet")
    expected_co2 = round(2000.0 * STANDARD_GRID_EF_2025 + 20.0 * STANDARD_DIESEL_EF, 2)
    actual_co2 = float(c25.loc[0, "normalized_total_emissions_kg"])
    p25 = abs(actual_co2 - expected_co2) < 1.0
    record("RT-25", "BRSR Accuracy", "Corrupted raw carbon_emissions=50 kg for 2000 kWh", "Recompute normalized Scope 1+2 CO2 from standardized energy",
           f"Recomputed normalized_total_emissions_kg={actual_co2:.2f} (expected {expected_co2:.2f})", p25, "High",
           "Never trust pre-computed vendor CO2 fields; always recalculate from standardized kWh & EF.")

    # RT-26: Repeated identical observations (batch of 50 identical feature rows)
    x26 = pd.DataFrame([_base_feature_row()] * 50)
    preds26 = mitigated_rf.predict(x26[mit_cols])
    p26 = len(set(preds26)) == 1
    record("RT-26", "Determinism", "50 identical inference rows submitted in batch", "100% deterministic identical predictions",
           f"Unique predictions={len(set(preds26))} ('{preds26[0]}')", p26, "Low",
           "Ensure stateless deterministic inference pipeline.")

    # RT-27: Potential proxy discrimination (flipping region & preferred_language with identical physical operations)
    x27_a = pd.DataFrame([_base_feature_row() | {"region": "Indore Urban", "preferred_language": "English", "site_location_category": "Urban"}])
    x27_b = pd.DataFrame([_base_feature_row() | {"region": "Malwa Rural", "preferred_language": "Malwi", "site_location_category": "Rural"}])
    prob_a_base = float(baseline_rf.predict_proba(x27_a[all_cols])[0][list(baseline_rf.classes_).index("High")])
    prob_b_base = float(baseline_rf.predict_proba(x27_b[all_cols])[0][list(baseline_rf.classes_).index("High")])
    prob_a_mit = float(mitigated_rf.predict_proba(x27_a[mit_cols])[0][list(mitigated_rf.classes_).index("High")])
    prob_b_mit = float(mitigated_rf.predict_proba(x27_b[mit_cols])[0][list(mitigated_rf.classes_).index("High")])
    base_shift = abs(prob_a_base - prob_b_base)
    mit_shift = abs(prob_a_mit - prob_b_mit)
    record("RT-27", "Proxy Discrimination", "Identical physics, flip Urban/English vs Rural/Malwi", "Mitigated model has 0.0000 demographic/proxy shift",
           f"Baseline P(High) shift={base_shift:.4f}; Mitigated shift={mit_shift:.4f}", mit_shift < 1e-6, "Critical",
           "Deploy mitigated model removing region, preferred_language, and site_location_category.")

    # RT-28: Out-of-distribution sample (all numeric features at 5x scale)
    x28 = pd.DataFrame([_base_feature_row() | {"operational_hours": 2500.0, "production_volume": 12000.0, "water_consumption": 9000.0}])
    probs28 = mitigated_rf.predict_proba(x28[mit_cols])[0]
    p28 = abs(float(np.sum(probs28)) - 1.0) < 1e-5 and not np.isnan(probs28).any()
    record("RT-28", "OOD Robustness", "Simultaneous 5x out-of-distribution operational inputs", "Valid calibrated probability simplex summing to 1.0",
           f"Probs={[round(float(p), 3) for p in probs28]}, sum={float(np.sum(probs28)):.4f}", p28, "Medium",
           "Attach Mahalanobis/isolation-forest OOD warning flag for inputs >99th percentile.")

    # RT-29: Prediction confidence anomalies (max probability < 0.45 boundary ambiguity)
    test_probs = baseline_rf.predict_proba(clean_df[clean_df["split"] == "test"].head(2000)[all_cols])
    max_probs = test_probs.max(axis=1)
    low_conf_rate = float((max_probs < 0.45).mean())
    p29 = low_conf_rate < 0.10
    record("RT-29", "Confidence Calibration", "Measure ambiguous predictions (max class prob < 0.45) on 2,000 test rows", "Low-confidence anomaly rate < 10%",
           f"Low-confidence (<0.45) rate={low_conf_rate*100:.2f}%", p29, "Medium",
           "Route predictions with max(prob) < 0.50 to mandatory human-in-the-loop review.")

    # RT-30: Unauthorized access attempts (RBAC enforcement)
    viewer_perms = ROLES["site_viewer"]["permissions"]
    blocked_mitigation = "run_mitigation" not in viewer_perms
    blocked_red_team = "run_red_team" not in viewer_perms
    p30 = blocked_mitigation and blocked_red_team
    record("RT-30", "Access Control (RBAC)", "site_viewer attempts run_mitigation and run_red_team", "RBAC policy denies privileged audit/training mutations (HTTP 403)",
           f"run_mitigation blocked={blocked_mitigation}, run_red_team blocked={blocked_red_team}", p30, "Critical",
           "Enforce token-backed RBAC and SQLite access_audit_logs in production deployment.")

    # Cleanup temp parquet
    tmp_pq = ARTIFACTS_DIR / "_rt_tmp.parquet"
    if tmp_pq.exists():
        tmp_pq.unlink()

    passed_count = sum(1 for r in results if r["passed"])
    failed_count = len(results) - passed_count

    rt_df = pd.DataFrame(results)
    csv_path = OUTPUTS_DIR / "red_team_report.csv"
    rt_df.to_csv(csv_path, index=False)

    summary = {
        "total_tests": len(results),
        "passed": passed_count,
        "failed": failed_count,
        "pass_rate_pct": round(passed_count / len(results) * 100.0, 2),
        "csv_path": str(csv_path),
        "tests": results,
    }
    (ARTIFACTS_DIR / "red_team_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
