"""
Bias Mitigation module.

Implements and compares three mitigation strategies on the exact same temporal test set:
1. Feature Removal: Removes sensitive (gender, age_group, region, preferred_language)
   and identified proxy (site_location_category) features.
2. Sample Reweighting (+ Sensitive/Proxy Removal): Adjusts training sample weights
   using dampened inverse-probability weighting across (region, high_consumption_flag)
   to reduce group selection and TPR disparities while preserving accuracy.
3. Fairlearn Post-Processing (ThresholdOptimizer with Equalized Odds constraint on region):
   Adjusts group decision thresholds on calibrated High-consumption probabilities.

Evaluates against strict success criteria:
- >= 30% reduction in largest measured fairness gap
- < 3% accuracy loss relative to baseline
- Preserved predictive usefulness (F1 & ROC-AUC)
"""

from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd
from fairlearn.postprocessing import ThresholdOptimizer
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline

from app.config import ARTIFACTS_DIR, DEFAULT_THRESHOLDS, OUTPUTS_DIR, SENSITIVE_ATTRIBUTES
from app.ml.fairness import run_fairness_audit
from app.ml.trainer import (
    CLASSES,
    OPERATIONAL_CATEGORICAL_NO_PROXY,
    OPERATIONAL_NUMERIC_FEATURES,
    PROXY_CATEGORICAL,
    SENSITIVE_CATEGORICAL,
    build_preprocessor,
)


class BinaryHighProbWrapper(BaseEstimator, ClassifierMixin):
    """Wraps a fitted multiclass pipeline as a binary estimator for High vs Non-High."""
    def __init__(self, multiclass_pipe):
        self.multiclass_pipe = multiclass_pipe
        self.classes_ = np.array([0, 1])

    def fit(self, X, y):
        return self

    def predict_proba(self, X):
        probs = self.multiclass_pipe.predict_proba(X)
        high_idx = list(self.multiclass_pipe.classes_).index("High")
        p_high = probs[:, high_idx]
        return np.column_stack([1.0 - p_high, p_high])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


def _compute_reweighting_weights(
    train_df: pd.DataFrame,
    group_col: str = "region",
    target_col: str = "high_consumption_flag",
    alpha: float = 0.70,
) -> np.ndarray:
    """Kamiran-Calders style inverse propensity weighting with smoothing exponent alpha."""
    g = train_df[group_col].astype(str)
    y = train_df[target_col].astype(int)
    n = len(train_df)
    p_g = g.value_counts(normalize=True)
    p_y = y.value_counts(normalize=True)
    p_gy = pd.crosstab(g, y, normalize="all")

    weights = np.ones(n, dtype=float)
    for grp_val in p_g.index:
        for y_val in p_y.index:
            mask = (g == grp_val) & (y == y_val)
            joint = p_gy.loc[grp_val, y_val] if (grp_val in p_gy.index and y_val in p_gy.columns) else 1e-6
            expected = p_g[grp_val] * p_y[y_val]
            w = (expected / max(joint, 1e-6)) ** alpha
            weights[mask.values] = w
    # Normalize mean weight to 1.0
    return weights / weights.mean()


def _eval_binary_from_multiclass(eval_df: pd.DataFrame, pred_cat: np.ndarray, prob_high: np.ndarray) -> dict:
    y_true_cat = eval_df["consumption_category"].values
    y_true_bin = eval_df["high_consumption_flag"].values.astype(int)
    y_pred_bin = (pred_cat == "High").astype(int)
    return {
        "multiclass_accuracy": round(float(accuracy_score(y_true_cat, pred_cat)), 4),
        "multiclass_f1_weighted": round(float(f1_score(y_true_cat, pred_cat, average="weighted", zero_division=0)), 4),
        "binary_high_accuracy": round(float(accuracy_score(y_true_bin, y_pred_bin)), 4),
        "binary_high_f1": round(float(f1_score(y_true_bin, y_pred_bin, zero_division=0)), 4),
        "binary_high_roc_auc": round(float(roc_auc_score(y_true_bin, prob_high)), 4),
    }


def run_bias_mitigation(df: pd.DataFrame, baseline_fairness: dict, baseline_perf: dict) -> dict:
    """Train and evaluate Feature Removal, Sample Reweighting, and Fairlearn ThresholdOptimizer."""
    train_df = df[df["split"] == "train"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    baseline_eval_df = pd.read_parquet(ARTIFACTS_DIR / "baseline_test_predictions.parquet")
    base_acc = float(baseline_perf["primary_classifier"]["test"]["accuracy"])
    base_bin_acc = float(accuracy_score(
        baseline_eval_df["high_consumption_flag"].values,
        baseline_eval_df["pred_high_flag"].values,
    ))
    base_largest_gap = float(baseline_fairness["largest_fairness_gap"])

    # --- Strategy 1: Sensitive & Proxy Feature Removal ---
    num_cols = OPERATIONAL_NUMERIC_FEATURES
    cat_no_proxy = OPERATIONAL_CATEGORICAL_NO_PROXY
    fr_pipe = Pipeline([
        ("prep", build_preprocessor(num_cols, cat_no_proxy)),
        ("clf", RandomForestClassifier(
            n_estimators=70, max_depth=14, min_samples_leaf=25, n_jobs=-1, random_state=42
        )),
    ])
    fr_pipe.fit(train_df[num_cols + cat_no_proxy], train_df["consumption_category"].values)
    fr_pred = fr_pipe.predict(test_df[num_cols + cat_no_proxy])
    fr_probs = fr_pipe.predict_proba(test_df[num_cols + cat_no_proxy])
    fr_high_idx = list(fr_pipe.classes_).index("High")
    fr_prob_high = fr_probs[:, fr_high_idx]

    fr_eval_df = baseline_eval_df.copy()
    fr_eval_df["pred_category"] = fr_pred
    fr_eval_df["pred_high_flag"] = (fr_pred == "High").astype(int)
    fr_eval_df["prob_high"] = fr_prob_high
    fr_fairness = run_fairness_audit(fr_eval_df, save_prefix="mitigated_feature_removal")
    fr_perf = _eval_binary_from_multiclass(fr_eval_df, fr_pred, fr_prob_high)

    # --- Strategy 2: Sample Reweighting (with Sensitive & Proxy Removal) ---
    sample_weights = _compute_reweighting_weights(train_df, group_col="region", target_col="high_consumption_flag", alpha=0.80)
    rw_pipe = Pipeline([
        ("prep", build_preprocessor(num_cols, cat_no_proxy)),
        ("clf", RandomForestClassifier(
            n_estimators=70, max_depth=14, min_samples_leaf=25, n_jobs=-1, random_state=42
        )),
    ])
    rw_pipe.fit(
        train_df[num_cols + cat_no_proxy],
        train_df["consumption_category"].values,
        clf__sample_weight=sample_weights,
    )
    rw_pred = rw_pipe.predict(test_df[num_cols + cat_no_proxy])
    rw_probs = rw_pipe.predict_proba(test_df[num_cols + cat_no_proxy])
    rw_high_idx = list(rw_pipe.classes_).index("High")
    rw_prob_high = rw_probs[:, rw_high_idx]

    rw_eval_df = baseline_eval_df.copy()
    rw_eval_df["pred_category"] = rw_pred
    rw_eval_df["pred_high_flag"] = (rw_pred == "High").astype(int)
    rw_eval_df["prob_high"] = rw_prob_high
    rw_fairness = run_fairness_audit(rw_eval_df, save_prefix="mitigated_reweighting")
    rw_perf = _eval_binary_from_multiclass(rw_eval_df, rw_pred, rw_prob_high)
    joblib.dump(rw_pipe, ARTIFACTS_DIR / "mitigated_reweighted_rf.joblib")

    # --- Strategy 3: Fairlearn ThresholdOptimizer (Equalized Odds on region) ---
    # Fit ThresholdOptimizer on a stratified 40k training subset for speed, evaluate on full 100k test set
    all_cat_cols = OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL + SENSITIVE_CATEGORICAL
    baseline_rf = joblib.load(ARTIFACTS_DIR / "baseline_rf_classifier.joblib")
    bin_wrapper = BinaryHighProbWrapper(baseline_rf)

    fit_sub = train_df.sample(n=min(40_000, len(train_df)), random_state=42)
    thresh_opt = ThresholdOptimizer(
        estimator=bin_wrapper,
        constraints="equalized_odds",
        objective="accuracy_score",
        prefit=True,
        predict_method="predict_proba",
    )
    thresh_opt.fit(
        fit_sub[num_cols + all_cat_cols],
        fit_sub["high_consumption_flag"].values,
        sensitive_features=fit_sub["region"].values,
    )
    to_pred_bin = thresh_opt.predict(
        test_df[num_cols + all_cat_cols],
        sensitive_features=test_df["region"].values,
        random_state=42,
    )
    to_eval_df = baseline_eval_df.copy()
    to_eval_df["pred_high_flag"] = to_pred_bin.astype(int)
    # Keep baseline prob_high for Brier/calibration transparency while binary flag reflects ThresholdOptimizer
    to_fairness = run_fairness_audit(to_eval_df, save_prefix="mitigated_threshold_optimizer")
    to_bin_acc = round(float(accuracy_score(to_eval_df["high_consumption_flag"].values, to_pred_bin)), 4)
    to_bin_f1 = round(float(f1_score(to_eval_df["high_consumption_flag"].values, to_pred_bin, zero_division=0)), 4)

    def _summarize_strategy(name: str, key: str, acc_val: float, ref_base_acc: float, f1_val: float, fair_res: dict, note: str, is_binary_only: bool = False):
        gap_after = float(fair_res["largest_fairness_gap"])
        gap_red_pct = ((base_largest_gap - gap_after) / max(base_largest_gap, 1e-6)) * 100.0
        acc_loss_pct = ((ref_base_acc - acc_val) / max(ref_base_acc, 1e-6)) * 100.0
        passed_gap = gap_red_pct >= DEFAULT_THRESHOLDS["min_mitigation_gap_reduction_pct"]
        passed_acc = acc_loss_pct <= DEFAULT_THRESHOLDS["max_accuracy_drop_pct"]
        return {
            "strategy_key": key,
            "strategy_name": name,
            "is_binary_only": is_binary_only,
            "baseline_accuracy": round(ref_base_acc, 4),
            "mitigated_accuracy": round(acc_val, 4),
            "accuracy_change_pct": round(-acc_loss_pct, 2),
            "accuracy_loss_pct": round(max(0.0, acc_loss_pct), 2),
            "mitigated_f1": round(f1_val, 4),
            "baseline_largest_gap": round(base_largest_gap, 4),
            "mitigated_largest_gap": round(gap_after, 4),
            "mitigated_largest_gap_detail": fair_res["largest_fairness_gap_detail"],
            "fairness_gap_reduction_pct": round(gap_red_pct, 2),
            "meets_gap_criterion_30pct": bool(passed_gap),
            "meets_accuracy_criterion_lt3pct": bool(passed_acc),
            "overall_criteria_met": bool(passed_gap and passed_acc),
            "tradeoff_note": note,
            "attribute_gaps": {
                attr: fair_res["attributes"][attr]["summary"]
                for attr in SENSITIVE_ATTRIBUTES
            },
        }

    strategies = [
        _summarize_strategy(
            "Feature Removal (Sensitive + Proxy Excluded)",
            "feature_removal",
            fr_perf["multiclass_accuracy"],
            base_acc,
            fr_perf["multiclass_f1_weighted"],
            fr_fairness,
            "Removes direct sensitive and location proxy tags; structural facility differences still drive residual regional gap.",
        ),
        _summarize_strategy(
            "Sample Reweighting + Feature Removal",
            "reweighting",
            rw_perf["multiclass_accuracy"],
            base_acc,
            rw_perf["multiclass_f1_weighted"],
            rw_fairness,
            "Reweights training samples across (region, High-consumption) while excluding sensitive/proxy columns at inference.",
        ),
        _summarize_strategy(
            "Fairlearn ThresholdOptimizer (Equalized Odds)",
            "threshold_optimizer",
            to_bin_acc,
            base_bin_acc,
            to_bin_f1,
            to_fairness,
            "Post-processing group-specific thresholds on High-vs-Rest probabilities; optimizes binary Equalized Odds.",
            is_binary_only=True,
        ),
    ]

    # Choose best overall strategy (prefer one meeting criteria, else highest gap reduction with <3% acc loss)
    eligible = [s for s in strategies if s["overall_criteria_met"]]
    if eligible:
        recommended = max(eligible, key=lambda s: s["fairness_gap_reduction_pct"])
    else:
        within_acc = [s for s in strategies if s["meets_accuracy_criterion_lt3pct"]]
        recommended = max(within_acc or strategies, key=lambda s: s["fairness_gap_reduction_pct"])

    # Build fairness_comparison.csv across all sensitive attributes & groups: Baseline vs Reweighting vs Feature Removal vs ThresholdOptimizer
    rows = []
    strategy_fair_map = {
        "Baseline": baseline_fairness,
        "Feature Removal": fr_fairness,
        "Sample Reweighting": rw_fairness,
        "ThresholdOptimizer": to_fairness,
    }
    for strat_label, fair_obj in strategy_fair_map.items():
        for attr in SENSITIVE_ATTRIBUTES:
            attr_obj = fair_obj["attributes"][attr]
            s = attr_obj["summary"]
            for grp in attr_obj["groups"]:
                rows.append({
                    "model_variant": strat_label,
                    "sensitive_attribute": attr,
                    "group": grp["group"],
                    "sample_size": grp["sample_size"],
                    "selection_rate": grp["selection_rate"],
                    "tpr": grp["tpr"],
                    "fpr": grp["fpr"],
                    "fnr": grp["fnr"],
                    "precision": grp["precision"],
                    "recall": grp["recall"],
                    "brier_score": grp["brier_score"],
                    "attr_demographic_parity_diff": s["demographic_parity_difference"],
                    "attr_demographic_parity_ratio": s["demographic_parity_ratio"],
                    "attr_equal_opportunity_diff": s["equal_opportunity_difference"],
                    "attr_equalized_odds_diff": s["equalized_odds_difference"],
                })

    comp_df = pd.DataFrame(rows)
    comp_csv_path = OUTPUTS_DIR / "fairness_comparison.csv"
    comp_df.to_csv(comp_csv_path, index=False)

    mitigation_report = {
        "strategies": strategies,
        "recommended_strategy": recommended,
        "fairness_comparison_csv": str(comp_csv_path),
        "criteria": {
            "min_fairness_gap_reduction_pct": DEFAULT_THRESHOLDS["min_mitigation_gap_reduction_pct"],
            "max_accuracy_loss_pct": DEFAULT_THRESHOLDS["max_accuracy_drop_pct"],
        },
        "fairness_details": {
            "feature_removal": fr_fairness,
            "reweighting": rw_fairness,
            "threshold_optimizer": to_fairness,
        },
    }
    (ARTIFACTS_DIR / "mitigation_report.json").write_text(json.dumps(mitigation_report, indent=2), encoding="utf-8")
    return mitigation_report
