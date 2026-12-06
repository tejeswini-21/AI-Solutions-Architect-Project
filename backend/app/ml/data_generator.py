"""
Synthetic dataset generator for Malwa GreenGrid Energy Pvt. Ltd. (Indore, MP, India).

Generates ~400,000 operational telemetry & site-monthly records across 15 renewable &
hybrid energy facilities over 12 months (Jan–Dec 2025), with realistic data-quality
issues and transparent, documented synthetic group distributions.

IMPORTANT SCIENTIFIC & AUDIT NOTE:
- Sensitive demographic fields (gender, age_group, region, preferred_language) are
  NOT modeled as physical causes of energy consumption.
- Disparities arise through documented structural/regional correlations (e.g., facility
  vintage, regional grid losses, and proxy associations between region, language, and
  site location category) and realistic reporting imbalances.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

from app.config import (
    DATA_DIR,
    N_MONTHS,
    N_SITES,
    STANDARD_DIESEL_EF,
    STANDARD_GRID_EF_2025,
    DIESEL_KWH_EQUIVALENT,
    TARGET_TOTAL_RECORDS,
)

SITES_CATALOG = [
    {"site_id": "IND-01", "site_name": "Pithampur Industrial Solar-Hybrid", "region": "Indore Industrial", "location_cat": "Industrial Zone", "facility_type": "Industrial Substation", "base_kwh": 3700.0, "re_share": 38.0, "grid_loss": 1.04},
    {"site_id": "IND-02", "site_name": "Sanwer Road Solar Park", "region": "Indore Industrial", "location_cat": "Industrial Zone", "facility_type": "Solar Park", "base_kwh": 1650.0, "re_share": 82.0, "grid_loss": 1.01},
    {"site_id": "IND-03", "site_name": "Dewas Naka Wind-Solar Hub", "region": "Ujjain-Dewas Corridor", "location_cat": "Peri-Urban", "facility_type": "Hybrid Microgrid", "base_kwh": 2650.0, "re_share": 64.0, "grid_loss": 1.05},
    {"site_id": "IND-04", "site_name": "Vijay Nagar Smart Microgrid", "region": "Indore Urban", "location_cat": "Urban", "facility_type": "Hybrid Microgrid", "base_kwh": 2350.0, "re_share": 58.0, "grid_loss": 1.00},
    {"site_id": "IND-05", "site_name": "Rau Industrial Substation", "region": "Indore Industrial", "location_cat": "Industrial Zone", "facility_type": "Industrial Substation", "base_kwh": 4250.0, "re_share": 28.0, "grid_loss": 1.06},
    {"site_id": "IND-06", "site_name": "Manglia Logistics Cold Storage", "region": "Indore Industrial", "location_cat": "Peri-Urban", "facility_type": "Cold Storage", "base_kwh": 3950.0, "re_share": 31.0, "grid_loss": 1.05},
    {"site_id": "IND-07", "site_name": "Betma Rural Solar Cluster", "region": "Malwa Rural", "location_cat": "Rural", "facility_type": "Solar Park", "base_kwh": 1500.0, "re_share": 85.0, "grid_loss": 1.08},
    {"site_id": "IND-08", "site_name": "Mhow Cantonment Microgrid", "region": "Indore Urban", "location_cat": "Peri-Urban", "facility_type": "Hybrid Microgrid", "base_kwh": 2450.0, "re_share": 55.0, "grid_loss": 1.02},
    {"site_id": "IND-09", "site_name": "Depalpur Agri-Solar Station", "region": "Malwa Rural", "location_cat": "Rural", "facility_type": "Agro-Processing", "base_kwh": 3550.0, "re_share": 34.0, "grid_loss": 1.11},
    {"site_id": "IND-10", "site_name": "Hatod Wind-Solar Feeder", "region": "Malwa Rural", "location_cat": "Rural", "facility_type": "Agro-Processing", "base_kwh": 3400.0, "re_share": 36.0, "grid_loss": 1.10},
    {"site_id": "IND-11", "site_name": "Simrol Campus Microgrid", "region": "Indore Urban", "location_cat": "Peri-Urban", "facility_type": "Solar Park", "base_kwh": 1850.0, "re_share": 76.0, "grid_loss": 1.01},
    {"site_id": "IND-12", "site_name": "Kshipra Pumping & Cold Chain", "region": "Ujjain-Dewas Corridor", "location_cat": "Rural", "facility_type": "Cold Storage", "base_kwh": 4100.0, "re_share": 25.0, "grid_loss": 1.12},
    {"site_id": "IND-13", "site_name": "Chhatribagh Urban Feeder", "region": "Indore Urban", "location_cat": "Urban", "facility_type": "Industrial Substation", "base_kwh": 3100.0, "re_share": 44.0, "grid_loss": 1.02},
    {"site_id": "IND-14", "site_name": "Palasia Commercial Energy Node", "region": "Indore Urban", "location_cat": "Urban", "facility_type": "Hybrid Microgrid", "base_kwh": 2100.0, "re_share": 61.0, "grid_loss": 1.00},
    {"site_id": "IND-15", "site_name": "Ujjain Road Agro-Processing", "region": "Ujjain-Dewas Corridor", "location_cat": "Peri-Urban", "facility_type": "Agro-Processing", "base_kwh": 3800.0, "re_share": 29.0, "grid_loss": 1.09},
]

# Seasonality multiplier for Indore, MP (peak cooling/irrigation Apr-Jun & post-monsoon Oct)
MONTH_SEASONALITY = {
    1: 0.92, 2: 0.94, 3: 1.02, 4: 1.14, 5: 1.22, 6: 1.16,
    7: 0.98, 8: 0.95, 9: 1.00, 10: 1.07, 11: 0.97, 12: 0.93,
}


def generate_synthetic_dataset(
    n_records: int = TARGET_TOTAL_RECORDS,
    seed: int = 42,
    save_path: Path | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Generate ~400k synthetic operational records with realistic data quality issues."""
    rng = np.random.default_rng(seed)
    save_path = save_path or (DATA_DIR / "raw_energy_dataset.parquet")

    # Assign records across 15 sites x 12 months (~2,222 records per site-month)
    site_indices = rng.integers(0, N_SITES, size=n_records)
    month_nums = rng.integers(1, N_MONTHS + 1, size=n_records)

    site_df_meta = pd.DataFrame(SITES_CATALOG)
    site_ids = site_df_meta["site_id"].values[site_indices]
    site_names = site_df_meta["site_name"].values[site_indices]
    regions = site_df_meta["region"].values[site_indices]
    location_cats = site_df_meta["location_cat"].values[site_indices]
    facility_types = site_df_meta["facility_type"].values[site_indices]
    base_kwh = site_df_meta["base_kwh"].values[site_indices]
    re_base = site_df_meta["re_share"].values[site_indices]
    grid_loss = site_df_meta["grid_loss"].values[site_indices]

    # Operational drivers (independent of sensitive demographic tags)
    season_mult = np.array([MONTH_SEASONALITY[m] for m in month_nums])
    is_industrial_or_cold = np.isin(facility_types, ["Industrial Substation", "Cold Storage", "Agro-Processing"])
    op_hours_mean = np.where(is_industrial_or_cold, 540.0, 390.0)
    operational_hours = np.clip(rng.normal(op_hours_mean, 75.0, size=n_records), 140.0, 730.0)

    equip_util_mean = np.where(
        facility_types == "Solar Park", 0.56,
        np.where(facility_types == "Hybrid Microgrid", 0.66, 0.76)
    )
    equipment_utilization = np.clip(rng.normal(equip_util_mean, 0.11, size=n_records), 0.20, 0.99)

    prod_mean = np.where(is_industrial_or_cold, 1380.0, 760.0)
    production_volume = np.clip(rng.normal(prod_mean * season_mult, 260.0, size=n_records), 80.0, 2800.0)

    renewable_energy_contribution = np.clip(
        rng.normal(re_base, 8.5, size=n_records), 4.0, 94.0
    )

    water_base = np.where(
        facility_types == "Cold Storage", 480.0,
        np.where(facility_types == "Agro-Processing", 540.0, 210.0)
    )
    water_consumption = np.clip(rng.normal(water_base * season_mult, 65.0, size=n_records), 20.0, 1400.0)

    # Physical energy model (kWh equivalent) — strictly physical drivers + regional grid loss
    physical_load_kwh = (
        base_kwh * season_mult * grid_loss
        * (0.52 + 0.48 * (operational_hours / 500.0))
        * (0.55 + 0.62 * equipment_utilization)
        * (0.70 + 0.30 * (production_volume / 1100.0))
        * (1.0 - 0.14 * ((renewable_energy_contribution - 40.0) / 100.0))
    )
    noise_kwh = rng.normal(0.0, 195.0, size=n_records)
    total_true_energy_kwh = np.clip(physical_load_kwh + noise_kwh, 450.0, 9800.0)

    # Split between grid electricity (kWh) and diesel backup generator (L)
    diesel_fraction = np.clip(
        0.16 * (1.0 - renewable_energy_contribution / 100.0) * grid_loss + rng.normal(0, 0.02, n_records),
        0.01, 0.35
    )
    true_diesel_kwh = total_true_energy_kwh * diesel_fraction
    true_elec_kwh = total_true_energy_kwh - true_diesel_kwh
    diesel_generator_consumption = np.round(true_diesel_kwh / DIESEL_KWH_EQUIVALENT, 2)
    fuel_consumption = np.round(diesel_generator_consumption * rng.uniform(1.02, 1.12, n_records), 2)

    # Sensitive & proxy attributes (operator/shift metadata; regional language correlates with region)
    # Regional workforce / shift demographics (synthetic)
    gender = rng.choice(
        ["Male", "Female", "Non-Binary"],
        size=n_records,
        p=[0.66, 0.31, 0.03],
    )
    age_group = rng.choice(
        ["18-30", "31-45", "46-60", "60+"],
        size=n_records,
        p=[0.28, 0.42, 0.24, 0.06],
    )

    # Preferred language strongly correlated with region (creating realistic proxy structure)
    preferred_language = np.empty(n_records, dtype=object)
    for reg, probs in [
        ("Indore Urban", [0.46, 0.08, 0.34, 0.10, 0.02]),
        ("Indore Industrial", [0.54, 0.14, 0.18, 0.10, 0.04]),
        ("Malwa Rural", [0.36, 0.48, 0.03, 0.04, 0.09]),
        ("Ujjain-Dewas Corridor", [0.42, 0.36, 0.06, 0.06, 0.10]),
    ]:
        mask = regions == reg
        preferred_language[mask] = rng.choice(
            ["Hindi", "Malwi", "English", "Marathi", "Bundeli"],
            size=mask.sum(),
            p=probs,
        )

    # Emission factors from different reporting years (data-quality issue)
    ef_years = rng.choice([2022, 2023, 2024, 2025], size=n_records, p=[0.12, 0.18, 0.25, 0.45])
    ef_map = {2022: 0.710, 2023: 0.716, 2024: 0.723, 2025: STANDARD_GRID_EF_2025}
    emission_factor = np.array([ef_map[y] for y in ef_years])

    carbon_emissions = np.round(
        true_elec_kwh * emission_factor + diesel_generator_consumption * STANDARD_DIESEL_EF, 2
    )

    # Data quality issue 1: Mixed kWh and MWh units (~14% in MWh)
    elec_unit = rng.choice(["kWh", "MWh"], size=n_records, p=[0.86, 0.14])
    electricity_consumption = np.where(
        elec_unit == "MWh",
        np.round(true_elec_kwh / 1000.0, 4),
        np.round(true_elec_kwh, 2),
    )
    meter_readings = np.round(electricity_consumption + rng.normal(0.0, 0.005, n_records) * np.where(elec_unit == "MWh", 1.0, 1000.0 * 0.005), 4)
    meter_readings = np.abs(meter_readings)

    # Data quality issue 2: Inconsistent date formats (~8% non-ISO)
    month_str = np.array([f"2025-{m:02d}" for m in month_nums], dtype=object)
    abbr = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fmt_choice = rng.random(n_records)
    slash_mask = fmt_choice < 0.03
    abbr_mask = (fmt_choice >= 0.03) & (fmt_choice < 0.06)
    full_mask = (fmt_choice >= 0.06) & (fmt_choice < 0.08)
    for idx in np.where(slash_mask)[0]:
        month_str[idx] = f"{month_nums[idx]:02d}/2025"
    for idx in np.where(abbr_mask)[0]:
        month_str[idx] = f"{abbr[month_nums[idx]-1]}-2025"
    for idx in np.where(full_mask)[0]:
        month_str[idx] = f"2025/{month_nums[idx]:02d}/01"

    # Data quality issue 3: Missing diesel generator logs (~8.5%)
    diesel_missing_mask = rng.random(n_records) < 0.085
    diesel_arr = diesel_generator_consumption.astype(float)
    diesel_arr[diesel_missing_mask] = np.nan

    # Data quality issue 4: Missing water consumption (~6.2%)
    water_missing_mask = rng.random(n_records) < 0.062
    water_arr = np.round(water_consumption, 2).astype(float)
    water_arr[water_missing_mask] = np.nan

    # Data quality issue 5: Outliers (~0.6% extreme spikes or sensor glitches)
    outlier_idx = rng.choice(n_records, size=int(n_records * 0.006), replace=False)
    half = len(outlier_idx) // 2
    # Extreme high electricity spikes
    electricity_consumption[outlier_idx[:half]] = np.where(
        elec_unit[outlier_idx[:half]] == "MWh",
        rng.uniform(28.0, 65.0, size=half),
        rng.uniform(25000.0, 65000.0, size=half),
    )
    # Extreme water spikes
    water_arr[outlier_idx[half:]] = rng.uniform(5500.0, 14000.0, size=len(outlier_idx) - half)

    # Synthetic PII / operator log field (strictly synthetic placeholders for Presidio audit demo)
    sample_names = ["Aarav Sharma", "Priya Patidar", "Rohan Joshi", "Kavita Verma", "Vikram Tiwari", "Neha Chouhan"]
    pii_mask = rng.random(n_records) < 0.025
    operator_log = np.full(n_records, "Routine telemetry check OK", dtype=object)
    pii_indices = np.where(pii_mask)[0]
    for i, idx in enumerate(pii_indices):
        nm = sample_names[i % len(sample_names)]
        phone = f"+91-98260{10000 + (i % 89999)}"
        email = f"{nm.lower().replace(' ', '.')}@malwagrid-demo.in"
        operator_log[idx] = f"Verified by {nm} ({email}, {phone})"

    df = pd.DataFrame({
        "record_id": [f"REC-{i+1:06d}" for i in range(n_records)],
        "site_id": site_ids,
        "site_name": site_names,
        "month": month_str,
        "electricity_consumption": electricity_consumption,
        "electricity_unit": elec_unit,
        "diesel_generator_consumption": diesel_arr,
        "water_consumption": water_arr,
        "fuel_consumption": fuel_consumption,
        "carbon_emissions": carbon_emissions,
        "meter_readings": meter_readings,
        "emission_factor": emission_factor,
        "emission_factor_year": ef_years,
        "renewable_energy_contribution": np.round(renewable_energy_contribution, 2),
        "gender": gender,
        "age_group": age_group,
        "region": regions,
        "preferred_language": preferred_language,
        "facility_type": facility_types,
        "operational_hours": np.round(operational_hours, 2),
        "equipment_utilization": np.round(equipment_utilization, 4),
        "production_volume": np.round(production_volume, 2),
        "site_location_category": location_cats,
        "operator_log": operator_log,
    })

    # Data quality issue 6: Duplicate records (~1.2% = 4,800 duplicated rows)
    n_dups = 4800
    dup_sample = df.sample(n=n_dups, random_state=seed)
    df = pd.concat([df, dup_sample], ignore_index=True)
    # Shuffle deterministically
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    df.to_parquet(save_path, index=False)

    generation_meta = {
        "raw_records": int(len(df)),
        "base_unique_records": int(n_records),
        "injected_duplicates": int(n_dups),
        "n_sites": N_SITES,
        "n_months": N_MONTHS,
        "missing_diesel_count": int(df["diesel_generator_consumption"].isna().sum()),
        "missing_water_count": int(df["water_consumption"].isna().sum()),
        "mixed_mwh_count": int((df["electricity_unit"] == "MWh").sum()),
        "outdated_ef_count": int((df["emission_factor_year"] < 2025).sum()),
        "inconsistent_date_count": int((~df["month"].str.match(r"^2025-\d{2}$")).sum()),
        "injected_outliers": int(len(outlier_idx)),
        "pii_tagged_logs": int(pii_mask.sum()),
        "dataset_path": str(save_path),
    }

    meta_path = DATA_DIR / "generation_summary.json"
    meta_path.write_text(json.dumps(generation_meta, indent=2), encoding="utf-8")
    return df, generation_meta
