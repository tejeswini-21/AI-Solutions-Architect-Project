"""
Model Card generator (Markdown + PDF) grounded in actual measured audit outputs.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import ARTIFACTS_DIR, MODEL_NAME, MODEL_VERSION, ORGANIZATION_LOCATION, ORGANIZATION_NAME, OUTPUTS_DIR


def generate_model_card(
    prep_report: dict,
    perf_report: dict,
    fairness_report: dict,
    xai_report: dict,
    mitigation_report: dict,
    privacy_report: dict,
) -> dict:
    """Generate outputs/model_card.md and outputs/artifacts/model_card.pdf from live metrics."""
    prim = perf_report["primary_classifier"]
    reg = perf_report["regressor"]
    rec_mit = mitigation_report["recommended_strategy"]
    top_feats = xai_report["global_feature_importance"][:6]
    top_feat_lines = "\n".join(
        f"- `{f['base_feature']}`: mean |SHAP| = {f['mean_abs_shap']:.4f} ({f['importance_pct']}%)"
        for f in top_feats
    )

    md_text = f"""# Model Card: {MODEL_NAME}

**Version:** {MODEL_VERSION}  
**Organization:** {ORGANIZATION_NAME} ({ORGANIZATION_LOCATION})  
**Audit Date (UTC):** {datetime.now(timezone.utc).strftime("%Y-%m-%d")}  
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
- **Recommended Mitigated Variant:** {rec_mit['strategy_name']}.

## 3. Training Dataset & Preprocessing
- **Scale:** {prep_report['raw_records']:,} raw synthetic records -> {prep_report['cleaned_records']:,} validated records across 15 Indore-region sites over 12 months (2025).
- **Temporal Split (No Leakage):** Months 1–9 Train ({prep_report['train_records']:,} rows); Months 10–12 Test ({prep_report['test_records']:,} rows).
- **Preprocessing Summary:** Removed {prep_report['duplicates_removed']:,} duplicates, standardized {prep_report['mixed_mwh_converted_to_kwh']:,} MWh rows into kWh, normalized {prep_report['outdated_ef_normalized']:,} outdated emission factor logs to 2025 CEA baseline, imputed {prep_report['missing_diesel_imputed']:,} diesel and {prep_report['missing_water_imputed']:,} water records, and excluded direct target-leakage columns from predictor matrix `X`.
- **Thresholds:** Low <= {prep_report['thresholds']['low_max_kwh']:,.0f} kWh | Medium <= {prep_report['thresholds']['medium_max_kwh']:,.0f} kWh | High > {prep_report['thresholds']['medium_max_kwh']:,.0f} kWh.

## 4. Quantitative Performance (Measured on Temporal Test Set)
| Metric | Baseline RF (Test) | Logistic Regression (Test) | Mitigated Model |
| :--- | :---: | :---: | :---: |
| Accuracy | {prim['test']['accuracy']:.4f} | {perf_report['classifiers'][1]['test']['accuracy']:.4f} | {rec_mit['mitigated_accuracy']:.4f} |
| Precision (Weighted) | {prim['test']['precision_weighted']:.4f} | {perf_report['classifiers'][1]['test']['precision_weighted']:.4f} | — |
| Recall (Weighted) | {prim['test']['recall_weighted']:.4f} | {perf_report['classifiers'][1]['test']['recall_weighted']:.4f} | — |
| F1-Score (Weighted) | {prim['test']['f1_weighted']:.4f} | {perf_report['classifiers'][1]['test']['f1_weighted']:.4f} | {rec_mit['mitigated_f1']:.4f} |
| ROC-AUC (OvR) | {prim['test']['roc_auc_ovr']:.4f} | {perf_report['classifiers'][1]['test']['roc_auc_ovr']:.4f} | — |

- **Continuous Energy Regressor (Test):** MAE = {reg['test']['mae_kwh']:.2f} kWh | RMSE = {reg['test']['rmse_kwh']:.2f} kWh | R² = {reg['test']['r2']:.4f}.

## 5. Fairness Evaluation & Known Biases
- **Baseline Largest Measured Gap:** {fairness_report['largest_fairness_gap']:.4f} (`{fairness_report['largest_fairness_gap_detail']['attribute']}` — `{fairness_report['largest_fairness_gap_detail']['metric']}`).
- **Post-Mitigation Largest Gap ({rec_mit['strategy_name']}):** {rec_mit['mitigated_largest_gap']:.4f} (Reduction: {rec_mit['fairness_gap_reduction_pct']:.2f}%, Accuracy Change: {rec_mit['accuracy_change_pct']:+.2f}%).
- **Known Biases:** Regional facility clustering (`Malwa Rural` agro-processing / `Indore Industrial` substations vs `Solar Park` sites) introduces proxy correlation across `region`, `preferred_language`, and `site_location_category`.

## 6. Explainability Results (SHAP)
Top global drivers for `High` consumption classification:
{top_feat_lines}

## 7. Privacy Considerations
- Raw operator logs containing synthetic PII were scanned via Presidio + custom Indian PII recognizers and masked prior to storage ({prep_report['pii_logs_anonymized']:,} rows anonymized).
- Minimum quasi-identifier equivalence class size `k={privacy_report['k_anonymity']['min_k']}` (`{privacy_report['k_anonymity']['classes_below_k10']}` cells below `k=10` require regional aggregation).
- Active privacy risk findings: {privacy_report['privacy_risk_count']}.

## 8. Limitations, Monitoring & Deployment Restrictions
- **Synthetic Data Assumption:** Metrics reflect synthetic telemetry generated for Indore facilities and must be re-validated on real SCADA meter feeds prior to production rollout.
- **Monitoring:** Track monthly Population Stability Index (PSI), calibration Brier score by region, and meter-vs-billing discrepancy (>5% quarantine).
- **Deployment Restriction:** **Human-in-the-Loop Mandatory.** Predictions serve strictly as advisory audit prioritization signals; prohibited from fully automated enforcement.
"""

    md_path = OUTPUTS_DIR / "model_card.md"
    md_path.write_text(md_text, encoding="utf-8")

    # Export Model Card PDF
    pdf_path = ARTIFACTS_DIR / "model_card.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MCTitle", parent=styles["Title"], fontSize=16, textColor=colors.HexColor("#0f213d"), spaceAfter=8)
    h2_style = ParagraphStyle("MCH2", parent=styles["Heading2"], fontSize=11.5, textColor=colors.HexColor("#137373"), spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("MCBody", parent=styles["Normal"], fontSize=9, leading=12.5, textColor=colors.HexColor("#1e293b"))

    story = [
        Paragraph(f"Model Card: {MODEL_NAME} (v{MODEL_VERSION})", title_style),
        Paragraph(f"<b>Organization:</b> {ORGANIZATION_NAME} — {ORGANIZATION_LOCATION}", body_style),
        Spacer(1, 8),
        Paragraph("1. Intended Use & Architecture", h2_style),
        Paragraph("Decision-support classifier (Low/Medium/High) and kWh regressor identifying facilities for energy-efficiency audits. Baseline: Random Forest (70 trees, depth 14) compared with Logistic Regression and Gradient Boosting.", body_style),
        Paragraph("2. Performance Summary (Temporal Test Split: Months 10-12)", h2_style),
    ]
    tbl_data = [
        ["Model", "Accuracy", "F1 (Weighted)", "ROC-AUC (OvR)"],
        ["Baseline Random Forest", f"{prim['test']['accuracy']:.4f}", f"{prim['test']['f1_weighted']:.4f}", f"{prim['test']['roc_auc_ovr']:.4f}"],
        ["Logistic Regression", f"{perf_report['classifiers'][1]['test']['accuracy']:.4f}", f"{perf_report['classifiers'][1]['test']['f1_weighted']:.4f}", f"{perf_report['classifiers'][1]['test']['roc_auc_ovr']:.4f}"],
        [rec_mit["strategy_name"][:28], f"{rec_mit['mitigated_accuracy']:.4f}", f"{rec_mit['mitigated_f1']:.4f}", "N/A"],
    ]
    t = Table(tbl_data, colWidths=[190, 95, 95, 95])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f213d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    story.extend([
        t,
        Spacer(1, 6),
        Paragraph(f"Regression Baseline (kWh): MAE={reg['test']['mae_kwh']:.2f} kWh, RMSE={reg['test']['rmse_kwh']:.2f} kWh, R²={reg['test']['r2']:.4f}.", body_style),
        Paragraph("3. Fairness, Mitigation & XAI Findings", h2_style),
        Paragraph(
            f"Baseline largest fairness gap: {fairness_report['largest_fairness_gap']:.4f} ({fairness_report['largest_fairness_gap_detail']['attribute']}). "
            f"Mitigated largest gap: {rec_mit['mitigated_largest_gap']:.4f} ({rec_mit['fairness_gap_reduction_pct']:.2f}% reduction; accuracy change {rec_mit['accuracy_change_pct']:+.2f}%). "
            f"Top SHAP driver: {top_feats[0]['base_feature']} ({top_feats[0]['importance_pct']}%).",
            body_style,
        ),
        Paragraph("4. Privacy & Deployment Restrictions", h2_style),
        Paragraph(
            f"Anonymized {prep_report['pii_logs_anonymized']:,} operator log entries; active privacy risks: {privacy_report['privacy_risk_count']}. "
            "Human-in-the-loop review is mandatory before operational site interventions. Synthetic dataset caveat applies.",
            body_style,
        ),
    ])
    doc.build(story)

    card_meta = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "markdown_path": str(md_path),
        "pdf_path": str(pdf_path),
        "markdown_content": md_text,
    }
    (ARTIFACTS_DIR / "model_card_meta.json").write_text(json.dumps(card_meta, indent=2), encoding="utf-8")
    return card_meta
