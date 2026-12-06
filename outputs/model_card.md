# Model Card: MalwaGrid-EnergyAudit-RF

**Version:** 1.2.0  
**Organization:** Malwa GreenGrid Energy Pvt. Ltd. (Indore, Madhya Pradesh, India)  
**Audit Date (UTC):** 2026-12-06  
**Model Type:** Random Forest Classifier (3-class: Low / Medium / High) + Random Forest Regressor (kWh)

---

## 1. Intended Use & Out-of-Scope Uses
- **Intended Use:** Analytical decision-support to flag renewable/hybrid facilities requiring energy-efficiency audits and emission-reduction retrofits based on monthly operational telemetry.
- **Primary Users:** Sustainability Compliance Team, Site Operations Managers, Energy Efficiency Engineers.
- **Out-of-Scope Uses:** Automated punitive disciplinary action against site staff, individual worker performance evaluation, statutory SEBI BRSR filing without meter verification, or deployment outside Malwa/Indore facility archetypes without re-calibration.

## 2. Model Architecture
- **Baseline Classifier:** Scikit-learn `RandomForestClassifier` (70 trees, max_depth=14, min_samples_leaf=25) paired with `StandardScaler` + `OneHotEncoder`.
- **Comparison Baselines:** Logistic Regression (`max_iter=400`) and XGBoost / Gradient Boosting Classifier.
- **Continuous Energy Estimator:** `RandomForestRegressor` predicting monthly site energy consumption in standardized kWh.
- **Recommended Mitigated Variant:** Fairlearn ThresholdOptimizer (Equalized Odds).

## 3. Training Dataset & Preprocessing
- **Scale:** 404,800 raw synthetic records -> 400,000 validated records across 15 Indore-region sites over 12 months (2025).
- **Temporal Split (No Leakage):** Months 1–9 Train (300,070 rows); Months 10–12 Test (99,930 rows).
- **Preprocessing Summary:** Removed 4,800 duplicates, standardized 56,769 MWh rows into kWh, normalized 222,382 outdated emission factor logs to 2025 CEA baseline, imputed 34,530 diesel and 25,119 water records, and excluded direct target-leakage columns from predictor matrix `X`.
- **Thresholds:** Low <= 2,200 kWh | Medium <= 4,200 kWh | High > 4,200 kWh.

## 4. Quantitative Performance (Measured on Temporal Test Set)
| Metric | Baseline RF (Test) | Logistic Regression (Test) | Mitigated Model |
| :--- | :---: | :---: | :---: |
| Accuracy | 0.8885 | 0.9080 | 0.8986 |
| Precision (Weighted) | 0.8884 | 0.9058 | — |
| Recall (Weighted) | 0.8885 | 0.9080 | — |
| F1-Score (Weighted) | 0.8825 | 0.9049 | 0.8645 |
| ROC-AUC (OvR) | 0.9812 | 0.9858 | — |

- **Continuous Energy Regressor (Test):** MAE = 264.31 kWh | RMSE = 377.30 kWh | R² = 0.9493.

## 5. Fairness Evaluation & Known Biases
- **Baseline Largest Measured Gap:** 0.6146 (`region` — `demographic_parity_difference`).
- **Post-Mitigation Largest Gap (Fairlearn ThresholdOptimizer (Equalized Odds)):** 0.4699 (Reduction: 23.54%, Accuracy Change: -2.33%).
- **Known Biases:** Regional facility clustering (`Malwa Rural` agro-processing / `Indore Industrial` substations vs `Solar Park` sites) introduces proxy correlation across `region`, `preferred_language`, and `site_location_category`.

## 6. Explainability Results (SHAP)
Top global drivers for `High` consumption classification:
- `prev_month_site_avg_kwh`: mean |SHAP| = 0.0819 (15.27%)
- `prev_month_site_elec_kwh`: mean |SHAP| = 0.0728 (13.56%)
- `prev_month_site_fuel_l`: mean |SHAP| = 0.0702 (13.08%)
- `utilization_hours_index`: mean |SHAP| = 0.0640 (11.93%)
- `production_volume`: mean |SHAP| = 0.0551 (10.27%)
- `non_renewable_share`: mean |SHAP| = 0.0279 (5.21%)

## 7. Privacy Considerations
- Raw operator logs containing synthetic PII were scanned via Presidio + custom Indian PII recognizers and masked prior to storage (9,982 rows anonymized).
- Minimum quasi-identifier equivalence class size `k=1` (`71` cells below `k=10` require regional aggregation).
- Active privacy risk findings: 5.

## 8. Limitations, Monitoring & Deployment Restrictions
- **Synthetic Data Assumption:** Metrics reflect synthetic telemetry generated for Indore facilities and must be re-validated on real SCADA meter feeds prior to production rollout.
- **Monitoring:** Track monthly Population Stability Index (PSI), calibration Brier score by region, and meter-vs-billing discrepancy (>5% quarantine).
- **Deployment Restriction:** **Human-in-the-Loop Mandatory.** Predictions serve strictly as advisory audit prioritization signals; prohibited from fully automated enforcement.
