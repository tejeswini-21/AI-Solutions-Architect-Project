"""
Baseline ML training and evaluation module.

Trains:
1. Random Forest Classifier (primary baseline classification model)
2. Logistic Regression (linear baseline comparison)
3. XGBoost / HistGradientBoosting Classifier (third gradient-boosted comparison)
4. Random Forest / XGBoost Regressor (predicts continuous monthly energy in kWh)

Strictly avoids target leakage and temporal leakage:
- Train split: Months 1-9
- Test split: Months 10-12
- Direct current-month energy/meter/emission columns are excluded from X.
"""

from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    recall_score,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except Exception:
    HAS_XGB = False

from app.config import ARTIFACTS_DIR

CLASSES = ["Low", "Medium", "High"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

OPERATIONAL_NUMERIC_FEATURES = [
    "operational_hours",
    "equipment_utilization",
    "production_volume",
    "water_consumption",
    "renewable_energy_contribution",
    "month_num",
    "prev_month_site_avg_kwh",
    "prev_month_site_fuel_l",
    "prev_month_site_elec_kwh",
    "utilization_hours_index",
    "water_per_unit_prod",
    "non_renewable_share",
    "diesel_missing_flag",
    "water_missing_flag",
]

OPERATIONAL_CATEGORICAL_NO_PROXY = ["facility_type"]
PROXY_CATEGORICAL = ["site_location_category"]
SENSITIVE_CATEGORICAL = ["gender", "age_group", "region", "preferred_language"]

ALL_CLASSIFICATION_FEATURES = (
    OPERATIONAL_NUMERIC_FEATURES
    + OPERATIONAL_CATEGORICAL_NO_PROXY
    + PROXY_CATEGORICAL
    + SENSITIVE_CATEGORICAL
)


def build_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numeric_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical_cols),
        ],
        remainder="drop",
    )


def evaluate_classifier(model, X_train, y_train, X_test, y_test, label: str) -> dict:
    train_pred = model.predict(X_train)
    test_pred = model.predict(X_test)
    train_proba = model.predict_proba(X_train)
    test_proba = model.predict_proba(X_test)

    y_train_idx = np.array([CLASS_TO_IDX[v] for v in y_train])
    y_test_idx = np.array([CLASS_TO_IDX[v] for v in y_test])
    train_pred_idx = np.array([CLASS_TO_IDX[v] for v in train_pred])
    test_pred_idx = np.array([CLASS_TO_IDX[v] for v in test_pred])

    # Align proba columns with CLASSES order
    model_classes = list(model.classes_)
    col_order = [model_classes.index(c) for c in CLASSES]
    train_proba_ord = train_proba[:, col_order]
    test_proba_ord = test_proba[:, col_order]

    train_auc = float(roc_auc_score(y_train_idx, train_proba_ord, multi_class="ovr", average="weighted"))
    test_auc = float(roc_auc_score(y_test_idx, test_proba_ord, multi_class="ovr", average="weighted"))
    high_test_auc = float(roc_auc_score((y_test_idx == 2).astype(int), test_proba_ord[:, 2]))

    cm = confusion_matrix(y_test_idx, test_pred_idx, labels=[0, 1, 2]).tolist()

    return {
        "model_name": label,
        "train": {
            "accuracy": round(float(accuracy_score(y_train_idx, train_pred_idx)), 4),
            "precision_weighted": round(float(precision_score(y_train_idx, train_pred_idx, average="weighted", zero_division=0)), 4),
            "recall_weighted": round(float(recall_score(y_train_idx, train_pred_idx, average="weighted", zero_division=0)), 4),
            "f1_weighted": round(float(f1_score(y_train_idx, train_pred_idx, average="weighted", zero_division=0)), 4),
            "roc_auc_ovr": round(train_auc, 4),
        },
        "test": {
            "accuracy": round(float(accuracy_score(y_test_idx, test_pred_idx)), 4),
            "precision_weighted": round(float(precision_score(y_test_idx, test_pred_idx, average="weighted", zero_division=0)), 4),
            "recall_weighted": round(float(recall_score(y_test_idx, test_pred_idx, average="weighted", zero_division=0)), 4),
            "f1_weighted": round(float(f1_score(y_test_idx, test_pred_idx, average="weighted", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_test_idx, test_pred_idx, average="macro", zero_division=0)), 4),
            "roc_auc_ovr": round(test_auc, 4),
            "roc_auc_high_vs_rest": round(high_test_auc, 4),
            "confusion_matrix": cm,
            "class_labels": CLASSES,
        },
    }


def train_baseline_models(df: pd.DataFrame) -> dict:
    """Train Random Forest, Logistic Regression, Gradient Boosting classifiers + Regression model."""
    train_df = df[df["split"] == "train"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    cat_cols = OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL + SENSITIVE_CATEGORICAL
    X_train = train_df[OPERATIONAL_NUMERIC_FEATURES + cat_cols]
    y_train_cls = train_df["consumption_category"].values
    X_test = test_df[OPERATIONAL_NUMERIC_FEATURES + cat_cols]
    y_test_cls = test_df["consumption_category"].values

    # 1. Primary Baseline: Random Forest Classifier
    rf_pipe = Pipeline([
        ("prep", build_preprocessor(OPERATIONAL_NUMERIC_FEATURES, cat_cols)),
        ("clf", RandomForestClassifier(
            n_estimators=70,
            max_depth=14,
            min_samples_leaf=25,
            n_jobs=-1,
            random_state=42,
        )),
    ])
    rf_pipe.fit(X_train, y_train_cls)
    rf_metrics = evaluate_classifier(rf_pipe, X_train, y_train_cls, X_test, y_test_cls, "Random Forest Classifier (Baseline)")

    # 2. Comparison Baseline: Logistic Regression
    lr_pipe = Pipeline([
        ("prep", build_preprocessor(OPERATIONAL_NUMERIC_FEATURES, cat_cols)),
        ("clf", LogisticRegression(max_iter=400, C=1.0)),
    ])
    lr_pipe.fit(X_train, y_train_cls)
    lr_metrics = evaluate_classifier(lr_pipe, X_train, y_train_cls, X_test, y_test_cls, "Logistic Regression")

    # 3. Third Model: XGBoost / HistGradientBoosting
    if HAS_XGB:
        # XGBClassifier expects integer labels 0, 1, 2
        y_train_int = np.array([CLASS_TO_IDX[v] for v in y_train_cls])
        y_test_int = np.array([CLASS_TO_IDX[v] for v in y_test_cls])
        gb_prep = build_preprocessor(OPERATIONAL_NUMERIC_FEATURES, cat_cols)
        X_train_t = gb_prep.fit_transform(X_train)
        X_test_t = gb_prep.transform(X_test)
        xgb_clf = XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.85,
            colsample_bytree=0.85,
            n_jobs=-1,
            random_state=42,
            eval_metric="mlogloss",
        )
        xgb_clf.fit(X_train_t, y_train_int)

        class XGBWrapper:
            def __init__(self, prep, clf):
                self.prep = prep
                self.clf = clf
                self.classes_ = np.array(CLASSES)

            def predict(self, X):
                idx = self.clf.predict(self.prep.transform(X))
                return np.array([CLASSES[int(i)] for i in idx])

            def predict_proba(self, X):
                return self.clf.predict_proba(self.prep.transform(X))

        gb_wrapper = XGBWrapper(gb_prep, xgb_clf)
        gb_metrics = evaluate_classifier(gb_wrapper, X_train, y_train_cls, X_test, y_test_cls, "XGBoost Classifier")
    else:
        gb_wrapper = Pipeline([
            ("prep", build_preprocessor(OPERATIONAL_NUMERIC_FEATURES, cat_cols)),
            ("clf", HistGradientBoostingClassifier(max_iter=100, max_depth=8, random_state=42)),
        ])
        gb_wrapper.fit(X_train, y_train_cls)
        gb_metrics = evaluate_classifier(gb_wrapper, X_train, y_train_cls, X_test, y_test_cls, "HistGradientBoosting Classifier")

    # 4. Regression Model (Energy Consumption in kWh — operational features without sensitive tags for clean physical regression comparison)
    reg_cat_cols = OPERATIONAL_CATEGORICAL_NO_PROXY + PROXY_CATEGORICAL
    reg_pipe = Pipeline([
        ("prep", build_preprocessor(OPERATIONAL_NUMERIC_FEATURES, reg_cat_cols)),
        ("reg", RandomForestRegressor(
            n_estimators=60,
            max_depth=14,
            min_samples_leaf=25,
            n_jobs=-1,
            random_state=42,
        )),
    ])
    y_train_reg = train_df["target_monthly_energy_kwh"].values
    y_test_reg = test_df["target_monthly_energy_kwh"].values
    reg_pipe.fit(train_df[OPERATIONAL_NUMERIC_FEATURES + reg_cat_cols], y_train_reg)

    reg_train_pred = reg_pipe.predict(train_df[OPERATIONAL_NUMERIC_FEATURES + reg_cat_cols])
    reg_test_pred = reg_pipe.predict(test_df[OPERATIONAL_NUMERIC_FEATURES + reg_cat_cols])

    reg_metrics = {
        "model_name": "Random Forest Regressor (kWh)",
        "target": "target_monthly_energy_kwh",
        "train": {
            "mae_kwh": round(float(mean_absolute_error(y_train_reg, reg_train_pred)), 2),
            "rmse_kwh": round(float(root_mean_squared_error(y_train_reg, reg_train_pred)), 2),
            "r2": round(float(r2_score(y_train_reg, reg_train_pred)), 4),
        },
        "test": {
            "mae_kwh": round(float(mean_absolute_error(y_test_reg, reg_test_pred)), 2),
            "rmse_kwh": round(float(root_mean_squared_error(y_test_reg, reg_test_pred)), 2),
            "r2": round(float(r2_score(y_test_reg, reg_test_pred)), 4),
        },
    }

    # Persist primary models and test predictions
    joblib.dump(rf_pipe, ARTIFACTS_DIR / "baseline_rf_classifier.joblib")
    joblib.dump(lr_pipe, ARTIFACTS_DIR / "baseline_lr_classifier.joblib")
    joblib.dump(reg_pipe, ARTIFACTS_DIR / "baseline_rf_regressor.joblib")

    test_proba = rf_pipe.predict_proba(X_test)
    rf_classes = list(rf_pipe.classes_)
    col_order = [rf_classes.index(c) for c in CLASSES]
    test_proba_ord = test_proba[:, col_order]
    test_pred_cls = rf_pipe.predict(X_test)

    eval_df = test_df[[
        "record_id", "site_id", "site_name", "month_iso", "gender", "age_group",
        "region", "preferred_language", "facility_type", "site_location_category",
        "target_monthly_energy_kwh", "consumption_category", "high_consumption_flag",
        "operational_hours", "equipment_utilization", "production_volume",
        "renewable_energy_contribution", "prev_month_site_avg_kwh", "prev_month_site_fuel_l",
    ]].copy()
    eval_df["pred_category"] = test_pred_cls
    eval_df["pred_high_flag"] = (eval_df["pred_category"] == "High").astype(int)
    eval_df["prob_low"] = np.round(test_proba_ord[:, 0], 5)
    eval_df["prob_medium"] = np.round(test_proba_ord[:, 1], 5)
    eval_df["prob_high"] = np.round(test_proba_ord[:, 2], 5)
    eval_df["pred_energy_kwh"] = np.round(reg_test_pred, 2)
    eval_df.to_parquet(ARTIFACTS_DIR / "baseline_test_predictions.parquet", index=False)

    results = {
        "classifiers": [rf_metrics, lr_metrics, gb_metrics],
        "primary_classifier": rf_metrics,
        "regressor": reg_metrics,
        "train_size": int(len(train_df)),
        "test_size": int(len(test_df)),
        "leakage_guard": {
            "temporal_split": "Months 1-9 (Train) / Months 10-12 (Test)",
            "excluded_direct_target_columns": [
                "electricity_consumption",
                "electricity_kwh",
                "meter_readings",
                "meter_readings_kwh",
                "diesel_generator_consumption",
                "fuel_consumption",
                "carbon_emissions",
                "normalized_total_emissions_kg",
                "target_monthly_energy_kwh",
            ],
        },
    }
    (ARTIFACTS_DIR / "model_performance.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
