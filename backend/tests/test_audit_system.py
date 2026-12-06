import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient
from pypdf import PdfReader

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.config import OUTPUTS_DIR  # noqa: E402

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_overview_and_metrics_dynamic():
    res = client.get("/api/overview", headers={"X-User-Role": "auditor"})
    assert res.status_code == 200
    data = res.json()
    assert data["cleaned_records"] >= 390_000
    assert data["num_sites"] == 15
    assert 0.5 <= data["baseline_accuracy"] <= 1.0
    assert data["red_team_total"] == 30


def test_rbac_enforcement():
    # site_viewer can read overview & plain language
    ok_res = client.get("/api/overview", headers={"X-User-Role": "site_viewer"})
    assert ok_res.status_code == 200

    # site_viewer must be blocked from fairness/training/red-team mutations
    deny_fair = client.get("/api/fairness", headers={"X-User-Role": "site_viewer"})
    assert deny_fair.status_code == 403

    deny_train = client.post(
        "/api/pipeline/run",
        json={"low_max_kwh": 2200, "medium_max_kwh": 4200},
        headers={"X-User-Role": "site_viewer"},
    )
    assert deny_train.status_code == 403

    deny_unknown = client.get("/api/overview", headers={"X-User-Role": "unknown_hacker"})
    assert deny_unknown.status_code == 403


def test_live_plain_language_prediction():
    res = client.post(
        "/api/predict/explain",
        json={
            "site_name": "Test Indore Solar Hub",
            "facility_type": "Industrial Substation",
            "operational_hours": 610,
            "equipment_utilization": 0.85,
            "production_volume": 1600,
            "water_consumption": 350,
            "renewable_energy_contribution": 25,
            "month_num": 10,
            "prev_month_site_avg_kwh": 4600,
            "prev_month_site_fuel_l": 70,
            "prev_month_site_elec_kwh": 3950,
        },
        headers={"X-User-Role": "site_viewer"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["predicted_category"] in ("Low", "Medium", "High")
    assert "human reviewer" in body["plain_language"]["full_text"].lower()


def test_live_pii_scanner():
    res = client.post(
        "/api/privacy/scan",
        json={"text": "Checked by Rohan Joshi (+91-9826012345, rohan@malwagrid-demo.in, ABCDE1234F)"},
        headers={"X-User-Role": "dpo"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["findings_by_entity_type"]


def test_deliverables_and_exact_two_page_pdf():
    expected_files = [
        "audit_notebook.ipynb",
        "fairness_comparison.csv",
        "model_card.md",
        "risk_register.csv",
        "audit_summary.pdf",
        "red_team_report.csv",
        "dataset_metadata.md",
    ]
    for fname in expected_files:
        p = OUTPUTS_DIR / fname
        assert p.exists(), f"Missing deliverable: {p}"
        assert p.stat().st_size > 0, f"Empty deliverable: {p}"

    reader = PdfReader(str(OUTPUTS_DIR / "audit_summary.pdf"))
    assert len(reader.pages) == 2, f"Expected 2 pages, got {len(reader.pages)}"


def test_all_api_sections():
    for ep in [
        "/api/dataset",
        "/api/models/performance",
        "/api/fairness",
        "/api/explainability",
        "/api/mitigation",
        "/api/privacy",
        "/api/brsr",
        "/api/red-team",
        "/api/risk-register",
        "/api/model-card",
        "/api/reports/list",
    ]:
        r = client.get(ep, headers={"X-User-Role": "auditor"})
        assert r.status_code == 200, f"Endpoint {ep} failed: {r.text}"
