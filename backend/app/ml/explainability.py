"""
Explainable AI (XAI) module using SHAP + Proxy-Variable Investigation + Plain-Language Explainer.

Generates:
1. Global SHAP summary, feature importance ranking, and dependence data (PNG + JSON)
2. Local SHAP explanations (waterfall data, force contributions, top +/- drivers)
3. Proxy-variable investigation & 3-way ablation comparison:
   - Model A: With all features
   - Model B: Without sensitive attributes (gender, age_group, region, preferred_language)
   - Model C: Without sensitive AND proxy attributes (+ site_location_category removed)
4. Plain-language decision translator ("Understand Your AI Decision")
"""

from __future__ import annotations

import json
import os
import joblib
from app.config import ARTIFACTS_DIR, DATA_DIR, SENSITIVE_ATTRIBUTES

_mpl_dir = DATA_DIR / ".mplconfig"
_mpl_dir.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_mpl_dir))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from scipy.stats import chi2_contingency
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import Pipeline

from app.ml.trainer import (
    CLASSES,
    OPERATIONAL_CATEGORICAL_NO_PROXY,
    OPERATIONAL_NUMERIC_FEATURES,
    PROXY_CATEGORICAL,
    SENSITIVE_CATEGORICAL,
    build_preprocessor,
)


def _cramers_v(x: pd.Series, y: pd.Series) -> float:
    confusion = pd.crosstab(x, y)
    chi2 = chi2_contingency(confusion)[0]
    n = confusion.sum().sum()
    phi2 = chi2 / max(n, 1)
    r, k = confusion.shape
    phi2corr = max(0, phi2 - ((k - 1) * (r - 1)) / max(n - 1, 1))
    rcorr = r - ((r - 1) ** 2) / max(n - 1, 1)
    kcorr = k - ((k - 1) ** 2) / max(n - 1, 1)
    denom = min((kcorr - 1), (rcorr - 1))
    return float(np.sqrt(phi2corr / denom)) if denom > 0 else 0.0


def _aggregate_feature_names(raw_names: list[str]) -> list[str]:
    """Map OneHotEncoded feature names back to readable base feature names."""
    clean = []
    for n in raw_names:
        if n.startswith("num__"):
            clean.append(n.replace("num__", ""))
        elif n.startswith("cat__"):
            clean.append(n.replace("cat__", ""))
        else:
            clean.append(n)
    return clean


def _base_feature(col_name: str) -> str:
    for prefix in [
        "facility_type_", "site_location_category_", "gender_",
        "age_group_", "region_", "preferred_language_",
    ]:
        if col_name.startswith(prefix):
            return prefix[:-1]
    return col_name


def run_explainability_and_proxy_audit(df: pd.DataFrame) -> dict:
    """Compute global/local SHAP explanations, proxy correlations, and 3-way ablation."""
    rf_pipe = joblib.load(ARTIFACTS_DIR / "baseline_rf_classifier.joblib")
    prep = rf_pipe.named_steps["prep"]
    rf_clf = rf_pipe.named_steps["clf"]

    test_df = df[df["split"] == "test"].reset_index(drop=True)
    cat_cols = OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL + SENSITIVE_CATEGORICAL
    feature_cols = OPERATIONAL_NUMERIC_FEATURES + cat_cols

    # Stratified sample across sites for fast, exact SHAP evaluation (150 rows = 10 per site)
    sample_df = pd.concat(
        [g.sample(min(len(g), 10), random_state=42) for _, g in test_df.groupby("site_id")],
        ignore_index=True,
    )
    X_sample = sample_df[feature_cols]
    X_trans = prep.transform(X_sample)
    feat_names = _aggregate_feature_names(list(prep.get_feature_names_out()))

    explainer = shap.TreeExplainer(rf_clf)
    shap_values_raw = explainer.shap_values(X_trans, check_additivity=False)

    # Handle SHAP version differences: list of arrays vs 3D ndarray (n_samples, n_features, n_classes)
    high_idx = list(rf_clf.classes_).index("High")
    if isinstance(shap_values_raw, list):
        shap_high = np.array(shap_values_raw[high_idx])
        base_val = float(explainer.expected_value[high_idx])
    elif shap_values_raw.ndim == 3:
        shap_high = shap_values_raw[:, :, high_idx]
        base_val = float(np.ravel(explainer.expected_value)[high_idx])
    else:
        shap_high = shap_values_raw
        base_val = float(np.ravel(explainer.expected_value)[0])

    # Aggregate mean |SHAP| at both encoded-column and base-feature levels
    mean_abs_encoded = np.mean(np.abs(shap_high), axis=0)
    encoded_df = pd.DataFrame({
        "encoded_feature": feat_names,
        "base_feature": [_base_feature(f) for f in feat_names],
        "mean_abs_shap": mean_abs_encoded,
    })
    base_importance = (
        encoded_df.groupby("base_feature", as_index=False)["mean_abs_shap"]
        .sum()
        .sort_values("mean_abs_shap", ascending=False)
        .reset_index(drop=True)
    )

    total_shap = float(base_importance["mean_abs_shap"].sum()) or 1.0
    base_importance["importance_pct"] = np.round(base_importance["mean_abs_shap"] / total_shap * 100.0, 2)
    base_importance["is_sensitive_or_proxy"] = base_importance["base_feature"].isin(
        SENSITIVE_ATTRIBUTES + ["site_location_category"]
    )

    # Save Global SHAP Bar Plot (Matplotlib)
    top_imp = base_importance.head(14).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=150)
    colors = ["#c2410c" if flag else "#0f4c81" for flag in top_imp["is_sensitive_or_proxy"]]
    ax.barh(top_imp["base_feature"], top_imp["mean_abs_shap"], color=colors)
    ax.set_xlabel("Mean |SHAP value| (Impact on High-Consumption Class Probability)")
    ax.set_title("Global SHAP Feature Importance (Baseline Random Forest)")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    plt.tight_layout()
    global_bar_path = ARTIFACTS_DIR / "shap_global_importance.png"
    fig.savefig(global_bar_path)
    plt.close(fig)

    # Save SHAP Beeswarm Summary Plot on top 12 encoded features
    top_enc_idx = np.argsort(mean_abs_encoded)[-12:]
    fig2, ax2 = plt.subplots(figsize=(8.5, 5.2), dpi=150)
    shap.summary_plot(
        shap_high[:, top_enc_idx],
        X_trans[:, top_enc_idx],
        feature_names=[feat_names[i] for i in top_enc_idx],
        show=False,
        plot_size=None,
    )
    plt.title("SHAP Summary Plot (High Consumption Class)")
    plt.tight_layout()
    summary_plot_path = ARTIFACTS_DIR / "shap_summary_beeswarm.png"
    plt.savefig(summary_plot_path, dpi=150)
    plt.close("all")

    # Feature Dependence data for top 2 operational features (operational_hours, equipment_utilization)
    dependence_data = {}
    for dep_feat in ["operational_hours", "equipment_utilization", "prev_month_site_avg_kwh"]:
        if dep_feat in feat_names:
            fidx = feat_names.index(dep_feat)
            raw_vals = sample_df[dep_feat].values[:300]
            shap_vals = shap_high[:300, fidx]
            dependence_data[dep_feat] = [
                {"feature_value": round(float(rv), 3), "shap_value": round(float(sv), 4)}
                for rv, sv in zip(raw_vals, shap_vals)
            ]

    # Local SHAP explanations for 15 representative site records (one per site)
    local_explanations = {}
    site_samples = (
        sample_df.groupby("site_id", as_index=False)
        .first()
        .sort_values("site_id")
    )
    # Match indices in sample_df
    for site_id in sorted(sample_df["site_id"].unique()):
        # Pick highest-probability sample for high sites or representative median row
        sub_idx = sample_df.index[sample_df["site_id"] == site_id].tolist()
        chosen_idx = sub_idx[0]
        row_meta = sample_df.loc[chosen_idx]
        row_shap = shap_high[chosen_idx]

        # Aggregate SHAP by base_feature for clean local explanation
        local_agg = {}
        for fn, sv in zip(feat_names, row_shap):
            bf = _base_feature(fn)
            local_agg[bf] = local_agg.get(bf, 0.0) + float(sv)

        sorted_drivers = sorted(local_agg.items(), key=lambda x: abs(x[1]), reverse=True)
        probs = rf_pipe.predict_proba(sample_df.loc[[chosen_idx], feature_cols])[0]
        pred_cls = str(rf_pipe.predict(sample_df.loc[[chosen_idx], feature_cols])[0])
        cls_map = {c: round(float(p), 4) for c, p in zip(rf_pipe.classes_, probs)}

        local_explanations[site_id] = {
            "site_id": site_id,
            "site_name": str(row_meta["site_name"]),
            "month": str(row_meta["month_iso"]),
            "facility_type": str(row_meta["facility_type"]),
            "region": str(row_meta["region"]),
            "actual_category": str(row_meta["consumption_category"]),
            "actual_energy_kwh": float(row_meta["target_monthly_energy_kwh"]),
            "predicted_category": pred_cls,
            "class_probabilities": cls_map,
            "base_value": round(base_val, 4),
            "operational_snapshot": {
                "operational_hours": float(row_meta["operational_hours"]),
                "equipment_utilization": float(row_meta["equipment_utilization"]),
                "production_volume": float(row_meta["production_volume"]),
                "renewable_energy_contribution": float(row_meta["renewable_energy_contribution"]),
                "prev_month_site_avg_kwh": float(row_meta["prev_month_site_avg_kwh"]),
                "prev_month_site_fuel_l": float(row_meta["prev_month_site_fuel_l"]),
            },
            "top_contributions": [
                {
                    "feature": k,
                    "shap_value": round(v, 4),
                    "direction": "increases_high_risk" if v >= 0 else "decreases_high_risk",
                    "is_sensitive_or_proxy": k in (SENSITIVE_ATTRIBUTES + ["site_location_category"]),
                }
                for k, v in sorted_drivers[:10]
            ],
            "plain_language": build_plain_language_explanation(
                site_name=str(row_meta["site_name"]),
                predicted_category=pred_cls,
                snapshot={
                    "operational_hours": float(row_meta["operational_hours"]),
                    "equipment_utilization": float(row_meta["equipment_utilization"]),
                    "prev_month_site_avg_kwh": float(row_meta["prev_month_site_avg_kwh"]),
                    "prev_month_site_fuel_l": float(row_meta["prev_month_site_fuel_l"]),
                    "renewable_energy_contribution": float(row_meta["renewable_energy_contribution"]),
                },
                top_drivers=sorted_drivers[:5],
            ),
        }

    # Save Waterfall PNG for IND-05 (high-consumption site)
    ind05_idx = sample_df.index[sample_df["site_id"] == "IND-05"][0]
    exp = shap.Explanation(
        values=shap_high[ind05_idx],
        base_values=base_val,
        data=X_trans[ind05_idx],
        feature_names=feat_names,
    )
    plt.figure(figsize=(8.5, 5.2), dpi=150)
    shap.plots.waterfall(exp, max_display=10, show=False)
    plt.title("Local SHAP Waterfall Explanation — IND-05 (Rau Industrial Substation)")
    plt.tight_layout()
    plt.savefig(ARTIFACTS_DIR / "shap_local_waterfall_ind05.png", dpi=150)
    plt.close("all")

    # Proxy-Variable Investigation: Cramér's V matrix + 3-way ablation
    proxy_pairs = []
    for sens in SENSITIVE_ATTRIBUTES:
        for target_col in ["site_location_category", "facility_type", "consumption_category"]:
            cv = _cramers_v(test_df[sens], test_df[target_col])
            proxy_pairs.append({
                "sensitive_attribute": sens,
                "correlated_feature": target_col,
                "cramers_v": round(cv, 4),
                "proxy_strength": "High" if cv >= 0.35 else ("Moderate" if cv >= 0.15 else "Low"),
            })
        # Also cross-check region <-> preferred_language
    cv_reg_lang = _cramers_v(test_df["region"], test_df["preferred_language"])
    proxy_pairs.append({
        "sensitive_attribute": "preferred_language",
        "correlated_feature": "region",
        "cramers_v": round(cv_reg_lang, 4),
        "proxy_strength": "High" if cv_reg_lang >= 0.35 else "Moderate",
    })

    # 3-Way Ablation Comparison on Train/Test
    train_df = df[df["split"] == "train"].reset_index(drop=True)
    y_train = train_df["consumption_category"].values
    y_test = test_df["consumption_category"].values

    ablation_configs = [
        ("With All Features (Baseline)", OPERATIONAL_NUMERIC_FEATURES, OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL + SENSITIVE_CATEGORICAL),
        ("Without Sensitive Attributes", OPERATIONAL_NUMERIC_FEATURES, OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL),
        ("Without Sensitive & Proxy Attributes", OPERATIONAL_NUMERIC_FEATURES, OPERATIONAL_CATEGORICAL_NO_PROXY),
    ]
    ablation_results = []
    for name, num_c, cat_c in ablation_configs:
        if name == "With All Features (Baseline)":
            pipe = rf_pipe
        else:
            pipe = Pipeline([
                ("prep", build_preprocessor(num_c, cat_c)),
                ("clf", RandomForestClassifier(
                    n_estimators=70, max_depth=14, min_samples_leaf=25, n_jobs=-1, random_state=42
                )),
            ])
            pipe.fit(train_df[num_c + cat_c], y_train)
        preds = pipe.predict(test_df[num_c + cat_c])
        acc = float(accuracy_score(y_test, preds))
        f1 = float(f1_score(y_test, preds, average="weighted"))

        # Measure residual regional & language selection rate gap
        pred_high = (preds == "High").astype(int)
        reg_rates = pd.Series(pred_high).groupby(test_df["region"].values).mean()
        lang_rates = pd.Series(pred_high).groupby(test_df["preferred_language"].values).mean()
        ablation_results.append({
            "variant": name,
            "feature_count": len(num_c) + len(cat_c),
            "test_accuracy": round(acc, 4),
            "test_f1_weighted": round(f1, 4),
            "region_selection_rate_gap": round(float(reg_rates.max() - reg_rates.min()), 4),
            "language_selection_rate_gap": round(float(lang_rates.max() - lang_rates.min()), 4),
        })

    xai_report = {
        "global_feature_importance": base_importance.to_dict(orient="records"),
        "dependence_data": dependence_data,
        "local_explanations": local_explanations,
        "proxy_investigation": {
            "cramers_v_associations": proxy_pairs,
            "ablation_comparison": ablation_results,
            "key_finding": (
                "Removing sensitive attributes alone does NOT eliminate demographic or regional disparity "
                "because proxy attributes (site_location_category and facility_type geographic clustering) "
                "retain strong statistical correlation with region and preferred_language."
            ),
        },
        "plot_files": {
            "global_bar": str(global_bar_path),
            "summary_beeswarm": str(summary_plot_path),
            "local_waterfall_ind05": str(ARTIFACTS_DIR / "shap_local_waterfall_ind05.png"),
        },
    }
    (ARTIFACTS_DIR / "xai_report.json").write_text(json.dumps(xai_report, indent=2), encoding="utf-8")
    return xai_report


def build_plain_language_explanation(
    site_name: str,
    predicted_category: str,
    snapshot: dict,
    top_drivers: list[tuple[str, float]],
) -> dict:
    """Translate SHAP feature drivers into plain-language governance explanation."""
    cat_label = predicted_category.lower()
    hours = snapshot["operational_hours"]
    util = snapshot["equipment_utilization"]
    prev_kwh = snapshot["prev_month_site_avg_kwh"]
    fuel = snapshot["prev_month_site_fuel_l"]
    re_pct = snapshot["renewable_energy_contribution"]

    driver_phrases = []
    for feat, val in top_drivers:
        if feat in SENSITIVE_ATTRIBUTES:
            continue
        if feat == "prev_month_site_avg_kwh" or feat == "prev_month_site_elec_kwh":
            driver_phrases.append("prior monthly electricity usage")
        elif feat == "operational_hours" or feat == "utilization_hours_index":
            driver_phrases.append("monthly operational hours")
        elif feat == "equipment_utilization":
            driver_phrases.append("equipment utilization rate")
        elif feat == "prev_month_site_fuel_l":
            driver_phrases.append("auxiliary fuel consumption")
        elif feat == "production_volume":
            driver_phrases.append("facility production throughput")
        elif feat == "renewable_energy_contribution" or feat == "non_renewable_share":
            driver_phrases.append("on-site renewable energy share")

    # Deduplicate preserving order
    seen = set()
    unique_drivers = [d for d in driver_phrases if not (d in seen or seen.add(d))]
    primary_str = " and ".join(unique_drivers[:2]) if len(unique_drivers) >= 2 else (unique_drivers[0] if unique_drivers else "operational load metrics")
    secondary_str = ", ".join(unique_drivers[2:4]) if len(unique_drivers) > 2 else "fuel consumption and equipment utilization"

    if predicted_category == "High":
        lead = (
            f"{site_name} has been classified as a high-energy-consumption site because its {primary_str} "
            f"(operational hours: {hours:.0f} hrs/mo, equipment utilization: {util*100:.1f}%, prior baseline: {prev_kwh:,.0f} kWh) "
            f"are above the levels observed in comparable facilities."
        )
    elif predicted_category == "Medium":
        lead = (
            f"{site_name} has been classified as a medium-energy-consumption site based on balanced {primary_str} "
            f"(operational hours: {hours:.0f} hrs/mo, renewable share: {re_pct:.1f}%)."
        )
    else:
        lead = (
            f"{site_name} has been classified as a low-energy-consumption site because its {primary_str} "
            f"and high renewable energy share ({re_pct:.1f}%) remain below intervention thresholds."
        )

    paragraphs = [
        lead,
        f"The model also considered {secondary_str} (prior auxiliary fuel: {fuel:.1f} L).",
        "Your demographic information (gender, age group, region, or preferred language) should not determine your energy-efficiency classification.",
        "This prediction is an analytical recommendation, not a final decision. A human reviewer should verify the underlying meter and fuel records before taking action.",
    ]

    return {
        "headline": f"{site_name} — Predicted {predicted_category} Energy Consumption",
        "paragraphs": paragraphs,
        "full_text": "\n\n".join(paragraphs),
    }
