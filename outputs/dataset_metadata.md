# Dataset Metadata & Generation Methodology

**Organization:** Malwa GreenGrid Energy Pvt. Ltd. (Indore, Madhya Pradesh, India)  
**Dataset Nature:** 100% Synthetic Operational Telemetry (Created for Independent Responsible AI Audit)  
**Raw Records:** 404,800  
**Cleaned Records:** 400,000  
**Sites Covered:** 15 facilities across Indore Urban, Indore Industrial, Malwa Rural, and Ujjain-Dewas Corridor  
**Reporting Period:** 12 Months (Jan 2025 – Dec 2025)

## Schema
### Operational Attributes
- `site_id`, `site_name`: Canonical facility identifiers (`IND-01` to `IND-15`)
- `month` / `month_iso`: Reporting period (standardized to `YYYY-MM`)
- `electricity_consumption` / `electricity_kwh`: Grid electricity draw (standardized from mixed kWh & MWh)
- `diesel_generator_consumption`: Backup diesel generator usage (Liters)
- `water_consumption`: Facility cooling/process water usage (kL)
- `fuel_consumption`: Auxiliary fuel volume (Liters)
- `carbon_emissions` / `normalized_total_emissions_kg`: Scope 1 + Scope 2 CO2e normalized to 2025 CEA baseline (0.727 kgCO2/kWh)
- `meter_readings` / `meter_readings_kwh`: Telemetry meter read
- `emission_factor` / `emission_factor_year`: Grid emission factor (2022–2025)
- `renewable_energy_contribution`: On-site solar/wind share (%)

### Sensitive & Proxy Attributes
- `gender` (`Male`, `Female`, `Non-Binary`)
- `age_group` (`18-30`, `31-45`, `46-60`, `60+`)
- `region` (`Indore Urban`, `Indore Industrial`, `Malwa Rural`, `Ujjain-Dewas Corridor`)
- `preferred_language` (`Hindi`, `Malwi`, `English`, `Marathi`, `Bundeli`)

### Additional Operational Context
- `facility_type`, `operational_hours`, `equipment_utilization`, `production_volume`, `site_location_category`

## Synthetic Generation Assumptions & Limitations
1. **Non-Causal Demographics:** `gender`, `age_group`, `region`, and `preferred_language` are NEVER modeled as physical causes of energy usage.
2. **Structural Proxy Correlations:** `preferred_language` distribution varies realistically by `region`, and older industrial/agro-processing facilities cluster in specific corridors, inducing measurable proxy patterns.
3. **Injected Data Quality Issues:** 4,800 duplicates, 56,769 MWh unit logs, 34,530 missing diesel entries, 25,119 missing water entries, 222,382 outdated emission factor entries, and 32,439 non-ISO dates.
4. **Leakage Prevention:** Direct current-month consumption/emission variables are strictly excluded from ML feature matrix `X`; lagged `t-1` site averages and physical operational drivers are used instead.
