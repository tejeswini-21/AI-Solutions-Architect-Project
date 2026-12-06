# Responsible AI Audit Platform — Renewable Energy Consumption Prediction

**Organization:** Malwa GreenGrid Energy Pvt. Ltd. (Indore, Madhya Pradesh, India)  
**Scope:** Independent pre-deployment Responsible AI audit of facility energy-consumption prediction (`Low` / `Medium` / `High`) and continuous energy estimation (kWh) across 15 facilities and 12 months (~400,000 synthetic operational records).

---

## Architecture

- **Backend (`backend/app/`):** FastAPI REST API, SQLite persistence (`data/audit_platform.db`), Role-Based Access Control (5 roles via `X-User-Role`), and modular ML & Governance engines:
  - `ml/data_generator.py`: ~400,000-row synthetic Indore facility telemetry with injected data-quality issues (duplicates, mixed kWh/MWh, outdated emission factors, missing diesel/water logs, outliers, inconsistent dates).
  - `ml/preprocessor.py`: 8-step preprocessing pipeline with leakage-free lagged site features and temporal Train/Test split (Months 1–9 vs Months 10–12).
  - `ml/trainer.py`: Random Forest Classifier (primary baseline), Logistic Regression, XGBoost Classifier, and Random Forest Regressor (kWh).
  - `ml/fairness.py`: Fairlearn `MetricFrame` + custom Demographic Parity, Equal Opportunity, Equalized Odds, calibration curves, Brier scores, and intersectional group checks.
  - `ml/explainability.py`: SHAP `TreeExplainer` global/local attributions, proxy-variable Cramér's V investigation, 3-way feature ablation, and plain-language decision explainer.
  - `ml/mitigation.py`: Feature Removal, Sample Reweighting, and Fairlearn `ThresholdOptimizer`.
  - `governance/privacy.py`: Presidio + custom Indian PII scanner (PAN, Aadhaar, `+91` phones, emails, names), k-anonymity check, inference attack surface, and DPDPA 2023 alignment notes.
  - `governance/brsr.py`: SEBI BRSR Principle 6 environmental review (Scope 1, Scope 2, energy, water) with explicit clarification that BRSR is a sustainability disclosure framework, not an AI fairness certification.
  - `governance/red_team.py`: 30 executable edge-case tests covering data quality, physical validity bounds, OOD inputs, proxy flipping, drift, and RBAC.
  - `governance/risk_register.py`: 10-risk enterprise register with accountable owners and 5×5 matrix.
  - `governance/model_card.py` & `governance/report_generator.py`: Automated `model_card.md`, `model_card.pdf`, `dataset_metadata.md`, `audit_notebook.ipynb`, and exact two-page `audit_summary.pdf`.
- **Frontend (`frontend/`):** React 18 + TypeScript + Tailwind CSS + Recharts + Lucide React enterprise GRC dashboard with 15 views (all 14 audit sections + "Understand Your AI Decision" plain-language simulator).

---

## Local Setup & Execution

### 1. Python Backend Environment
```powershell
uv venv --system-site-packages .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```

### 2. Execute the End-to-End Audit Pipeline
Generates the ~400k synthetic dataset, trains all models, executes fairness/SHAP/mitigation/privacy/BRSR/30 red-team tests, populates SQLite, and writes all deliverables into `outputs/`:
```powershell
.venv\Scripts\python.exe backend\app\ml\pipeline_runner.py
```

### 3. Run Automated Verification Tests
```powershell
.venv\Scripts\python.exe -m pytest backend\tests\test_audit_system.py -v
```

### 4. Start the Backend API Server
```powershell
$env:PYTHONPATH = "backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 5. Start the React Dashboard (in a second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173` in your browser (Vite proxies `/api` requests to FastAPI on port `8000`).

---

## Deliverables (`outputs/`)
1. `outputs/audit_notebook.ipynb` — Reproducible end-to-end Jupyter Notebook
2. `outputs/fairness_comparison.csv` — Baseline vs. Mitigated group metrics across all sensitive attributes
3. `outputs/model_card.md` — Comprehensive Model Card (+ PDF export via dashboard/API)
4. `outputs/risk_register.csv` — Risk register with accountable owners
5. `outputs/audit_summary.pdf` — Exact two-page executive Responsible AI audit report
6. `outputs/red_team_report.csv` — Execution results of all 30 edge-case tests
7. `outputs/dataset_metadata.md` — Synthetic data schema, assumptions, and limitations
8. `requirements.txt` — Pinned Python dependencies
9. `README.md` — Architecture, setup, and limitations

---

## Key Limitations
- All operational, environmental, and demographic records are **synthetic**; production deployment requires validation on calibrated SCADA telemetry.
- Sensitive attributes (`gender`, `age_group`, `region`, `preferred_language`) are never modeled as physical causes of energy consumption.
- SEBI BRSR Principle 6 indicators assess sustainability reporting traceability and do not constitute AI fairness certification.
