from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"
ARTIFACTS_DIR = OUTPUTS_DIR / "artifacts"
DB_PATH = DATA_DIR / "audit_platform.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

ORGANIZATION_NAME = "Malwa GreenGrid Energy Pvt. Ltd."
ORGANIZATION_LOCATION = "Indore, Madhya Pradesh, India"
MODEL_NAME = "MalwaGrid-EnergyAudit-RF"
MODEL_VERSION = "1.2.0"

# Target dataset size (~400,000 records across 15 sites and 12 months)
N_SITES = 15
N_MONTHS = 12
TARGET_TOTAL_RECORDS = 400_000

# Configurable monthly site energy classification thresholds (kWh equivalent per operational unit/shift-log normalized scale)
DEFAULT_THRESHOLDS = {
    "low_max_kwh": 2200.0,
    "medium_max_kwh": 4200.0,
    "fairness_dp_threshold": 0.08,
    "fairness_eo_threshold": 0.08,
    "fairness_calibration_brier_max": 0.16,
    "min_mitigation_gap_reduction_pct": 30.0,
    "max_accuracy_drop_pct": 3.0,
}

SENSITIVE_ATTRIBUTES = ["gender", "age_group", "region", "preferred_language"]
PROXY_ATTRIBUTES = ["region", "preferred_language", "site_location_category"]

# Standard CEA (Central Electricity Authority, India) grid emission factor baseline (tCO2/MWh = kgCO2/kWh)
STANDARD_GRID_EF_2025 = 0.727  # kg CO2 per kWh (synthetic normalized reference aligned to CEA baseline)
STANDARD_DIESEL_EF = 2.68      # kg CO2 per liter diesel
DIESEL_KWH_EQUIVALENT = 9.8    # thermal-to-electrical equivalent kWh/L for reporting comparison

ROLES = {
    "auditor": {
        "name": "Responsible AI Auditor",
        "permissions": ["read_all", "run_audit", "run_red_team", "export_reports", "view_pii_masked"],
    },
    "ml_engineer": {
        "name": "ML Engineering Lead",
        "permissions": ["read_all", "train_model", "run_mitigation", "export_reports"],
    },
    "dpo": {
        "name": "Data Protection Officer",
        "permissions": ["read_all", "view_privacy", "export_reports", "update_risk_register"],
    },
    "compliance": {
        "name": "Compliance Manager",
        "permissions": ["read_all", "view_brsr", "export_reports", "update_risk_register"],
    },
    "site_viewer": {
        "name": "Site Operations Viewer",
        "permissions": ["read_overview", "read_plain_language"],
    },
}
