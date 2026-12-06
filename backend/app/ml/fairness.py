"""
Fairness & Bias Audit module using Fairlearn and custom calibration/disparity metrics.

Evaluates High-Consumption intervention classification across:
- gender
- age_group
- region
- preferred_language
- intersectional (region x gender, age_group x gender) where sample size >= 100
"""

from __future__ import annotations

import json
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, precision_score, recall_score
from fairlearn.metrics import (
    MetricFrame,
    demographic_parity_difference,
    demographic_parity_ratio,
    equalized_odds_difference,
    false_negative_rate,
    false_positive_rate,
    selection_rate,
    true_positive_rate,
)

from app.config import ARTIFACTS_DIR, SENSITIVE_ATTRIBUTES


def _safe_brier(y_true, y_prob):
    if len(y_true) == 0:
        return None
    return round(float(brier_score_loss(y_true, y_prob)), 4)


def compute_group_fairness(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray,
    sensitive_series: pd.Series,
    attr_name: str,
    min_group_size: int = 50,
) -> dict:
    """Compute comprehensive Fairlearn + custom calibration metrics for one sensitive attribute."""
    s = sensitive_series.astype(str)
    counts = s.value_counts()
    valid_groups = counts[counts >= min_group_size].index.tolist()

    mask = s.isin(valid_groups).values
    yt = y_true[mask]
    yp = y_pred[mask]
    yprob = y_prob[mask]
    sf = s[mask]

    mf = MetricFrame(
        metrics={
            "selection_rate": selection_rate,
            "tpr": true_positive_rate,
            "fpr": false_positive_rate,
            "fnr": false_negative_rate,
            "precision": lambda y_t, y_p: precision_score(y_t, y_p, zero_division=0),
            "recall": lambda y_t, y_p: recall_score(y_t, y_p, zero_division=0),
        },
        y_true=yt,
        y_pred=yp,
        sensitive_features=sf,
    )

    dp_diff = float(demographic_parity_difference(yt, yp, sensitive_features=sf))
    dp_ratio = float(demographic_parity_ratio(yt, yp, sensitive_features=sf))
    eo_diff = float(equalized_odds_difference(yt, yp, sensitive_features=sf))

    # Equal opportunity difference specifically = max(TPR) - min(TPR)
    tprs = mf.by_group["tpr"].dropna()
    tpr_diff = float(tprs.max() - tprs.min()) if len(tprs) > 0 else 0.0

    groups_detail = []
    calibration_curves = {}

    for grp in sorted(valid_groups):
        gmask = (sf == grp).values
        g_yt = yt[gmask]
        g_yp = yp[gmask]
        g_prob = yprob[gmask]
        row = mf.by_group.loc[grp]

        brier = _safe_brier(g_yt, g_prob)
        groups_detail.append({
            "group": grp,
            "sample_size": int(gmask.sum()),
            "positive_base_rate": round(float(g_yt.mean()), 4),
            "selection_rate": round(float(row["selection_rate"]), 4),
            "tpr": round(float(row["tpr"]), 4),
            "fpr": round(float(row["fpr"]), 4),
            "fnr": round(float(row["fnr"]), 4),
            "precision": round(float(row["precision"]), 4),
            "recall": round(float(row["recall"]), 4),
            "brier_score": brier,
            "mean_predicted_prob": round(float(g_prob.mean()), 4),
            "observed_outcome_rate": round(float(g_yt.mean()), 4),
        })

        # Calibration curve (up to 8 quantile/uniform bins)
        if len(np.unique(g_yt)) > 1 and len(g_yt) >= 100:
            prob_true, prob_pred = calibration_curve(g_yt, g_prob, n_bins=8, strategy="uniform")
            calibration_curves[grp] = [
                {"predicted_prob": round(float(pp), 4), "observed_rate": round(float(pt), 4)}
                for pp, pt in zip(prob_pred, prob_true)
            ]

    brier_vals = [g["brier_score"] for g in groups_detail if g["brier_score"] is not None]
    brier_gap = round(max(brier_vals) - min(brier_vals), 4) if brier_vals else 0.0

    return {
        "attribute": attr_name,
        "summary": {
            "demographic_parity_difference": round(dp_diff, 4),
            "demographic_parity_ratio": round(dp_ratio, 4),
            "equal_opportunity_difference": round(tpr_diff, 4),
            "equalized_odds_difference": round(eo_diff, 4),
            "brier_score_gap": brier_gap,
            "max_brier_score": round(max(brier_vals), 4) if brier_vals else 0.0,
        },
        "groups": groups_detail,
        "calibration_curves": calibration_curves,
    }


def run_fairness_audit(eval_df: pd.DataFrame, save_prefix: str = "baseline") -> dict:
    """Run full fairness audit across all sensitive and intersectional attributes."""
    y_true = eval_df["high_consumption_flag"].values.astype(int)
    y_pred = eval_df["pred_high_flag"].values.astype(int)
    y_prob = eval_df["prob_high"].values.astype(float)

    attributes_report = {}
    for attr in SENSITIVE_ATTRIBUTES:
        attributes_report[attr] = compute_group_fairness(
            y_true, y_pred, y_prob, eval_df[attr], attr_name=attr, min_group_size=50
        )

    # Intersectional groups
    inter_rg = eval_df["region"].astype(str) + " | " + eval_df["gender"].astype(str)
    inter_ag = eval_df["age_group"].astype(str) + " | " + eval_df["gender"].astype(str)
    attributes_report["region_x_gender"] = compute_group_fairness(
        y_true, y_pred, y_prob, inter_rg, attr_name="region_x_gender", min_group_size=100
    )
    attributes_report["age_group_x_gender"] = compute_group_fairness(
        y_true, y_pred, y_prob, inter_ag, attr_name="age_group_x_gender", min_group_size=100
    )

    # Largest gap across primary sensitive attributes (DP diff and EO diff)
    primary_gaps = []
    for attr in SENSITIVE_ATTRIBUTES:
        s = attributes_report[attr]["summary"]
        primary_gaps.append({
            "attribute": attr,
            "metric": "demographic_parity_difference",
            "value": s["demographic_parity_difference"],
        })
        primary_gaps.append({
            "attribute": attr,
            "metric": "equal_opportunity_difference",
            "value": s["equal_opportunity_difference"],
        })

    largest_gap_item = max(primary_gaps, key=lambda x: x["value"])

    audit_result = {
        "prefix": save_prefix,
        "overall_selection_rate": round(float(y_pred.mean()), 4),
        "overall_positive_rate": round(float(y_true.mean()), 4),
        "overall_brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "largest_fairness_gap": largest_gap_item["value"],
        "largest_fairness_gap_detail": largest_gap_item,
        "attributes": attributes_report,
        "fairness_tradeoff_guidance": {
            "impossibility_note": (
                "Because baseline High-consumption prevalence differs across regions and facility types "
                "(e.g., industrial/cold-storage corridors vs solar parks), Demographic Parity and "
                "Equal Opportunity / Calibration cannot generally be satisfied simultaneously."
            ),
            "predictive_vs_decision_fairness": (
                "Predictive accuracy fairness (equal calibration, TPR/FPR across groups for true energy load) "
                "must be distinguished from downstream site-selection fairness (how intervention resources, audits, "
                "or compliance penalties are allocated). Equalizing selection rates across regions with genuinely "
                "different industrial loads can mask true high-emission sites, whereas Equal Opportunity & Calibration "
                "ensure comparable detection accuracy once facility load is accounted for."
            ),
        },
    }

    (ARTIFACTS_DIR / f"{save_prefix}_fairness.json").write_text(
        json.dumps(audit_result, indent=2), encoding="utf-8"
    )
    return audit_result
