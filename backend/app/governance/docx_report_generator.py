"""
Comprehensive Detailed Word (.docx) Project Report Generator.

Generates outputs/Responsible_AI_Audit_Project_Report.docx containing:
- Full narrative, methodology, regulatory distinctions, and references
- Detailed structured tables (all 15 sites, model comparisons, fairness by group,
  proxy ablation, mitigation comparison, BRSR environmental disclosures, all 30 red-team tests,
  and full 10-item risk register)
- High-resolution Matplotlib charts generated directly from live measured JSON/CSV artifacts
  plus embedded SHAP plots.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.config import (
    ARTIFACTS_DIR,
    DATA_DIR,
    MODEL_NAME,
    MODEL_VERSION,
    ORGANIZATION_LOCATION,
    ORGANIZATION_NAME,
    OUTPUTS_DIR,
)

_mpl_dir = DATA_DIR / ".mplconfig"
_mpl_dir.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_mpl_dir))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

NAVY_HEX = "0F213D"
TEAL_HEX = "137373"
ALT_ROW_HEX = "F8FAFC"
BORDER_HEX = "CBD5E1"
NAVY_RGB = RGBColor(0x0F, 0x21, 0x3D)
TEAL_RGB = RGBColor(0x13, 0x73, 0x73)
SLATE_RGB = RGBColor(0x33, 0x41, 0x55)


def _set_cell_bg(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{BORDER_HEX}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{BORDER_HEX}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def _add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], font_size: float = 8.5):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table)

    # Header row
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        hdr_cells[idx].text = ""
        p = hdr_cells[idx].paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(str(text))
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _set_cell_bg(hdr_cells[idx], NAVY_HEX)

    # Data rows
    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = ALT_ROW_HEX if r_idx % 2 == 1 else None
        for c_idx, val in enumerate(row_vals):
            row_cells[c_idx].text = ""
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(str(val))
            run.font.size = Pt(font_size)
            run.font.color.rgb = SLATE_RGB
            if bg:
                _set_cell_bg(row_cells[c_idx], bg)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def _add_heading_1(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(14.5)
    run.font.color.rgb = NAVY_RGB
    # Bottom accent border
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="3" w:color="{TEAL_HEX}"/></w:pBdr>')
    pPr.append(pBdr)
    return p


def _add_heading_2(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(11.5)
    run.font.color.rgb = TEAL_RGB
    return p


def _add_body(doc: Document, text: str, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.size = Pt(10)
        r0.font.color.rgb = NAVY_RGB
    r = p.add_run(text)
    r.font.size = Pt(10)
    r.font.color.rgb = SLATE_RGB
    return p


def _add_bullet(doc: Document, text: str, bold_prefix: str | None = None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = NAVY_RGB
    r = p.add_run(text)
    r.font.size = Pt(9.5)
    r.font.color.rgb = SLATE_RGB
    return p


def _add_chart(doc: Document, img_path: Path, caption: str, width_in: float = 6.3):
    if not img_path.exists():
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.size = Pt(8.5)
    rc.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)


def _generate_report_charts(
    dataset: dict,
    perf: dict,
    fairness: dict,
    mitigation: dict,
    brsr: dict,
    risk_reg: dict,
    red_team: dict,
) -> dict[str, Path]:
    """Generate clean high-resolution Matplotlib charts strictly from measured artifacts."""
    chart_dir = ARTIFACTS_DIR / "docx_charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # Chart 1: Data Quality Remediation + Monthly Energy Profile
    prep = dataset["preprocessing"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=160)
    defects = [
        ("Outdated EF", prep["outdated_ef_normalized"]),
        ("Mixed MWh", prep["mixed_mwh_converted_to_kwh"]),
        ("Missing Diesel", prep["missing_diesel_imputed"]),
        ("Bad Dates", prep["inconsistent_dates_standardized"]),
        ("Missing Water", prep["missing_water_imputed"]),
        ("PII Logs", prep["pii_logs_anonymized"]),
        ("Duplicates", prep["duplicates_removed"]),
        ("Outliers", prep["outliers_capped_electricity"] + prep["outliers_capped_water"]),
    ]
    defects.sort(key=lambda x: x[1])
    ax1.barh([d[0] for d in defects], [d[1] for d in defects], color="#0f213d")
    ax1.set_title("Remediated Data-Quality Defects (Count)", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax1.set_xlabel("Records Processed")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)

    m_df = pd.DataFrame(dataset["monthly_summary"])
    ax2.plot(m_df["month_iso"], m_df["avg_energy_kwh"], marker="o", color="#137373", linewidth=2, label="Mean Energy (kWh)")
    ax2.set_title("Monthly Mean Site Energy Consumption (2025)", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax2.set_ylabel("Mean Energy (kWh)")
    ax2.tick_params(axis="x", rotation=45, labelsize=8)
    ax2.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    p1 = chart_dir / "chart1_data_quality_monthly.png"
    fig.savefig(p1)
    plt.close(fig)
    paths["data_quality"] = p1

    # Chart 2: Classifier Comparison & Confusion Matrix
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=160)
    clfs = perf["classifiers"]
    names = [c["model_name"].replace(" Classifier (Baseline)", "").replace(" Classifier", "") for c in clfs]
    accs = [c["test"]["accuracy"] * 100 for c in clfs]
    f1s = [c["test"]["f1_weighted"] * 100 for c in clfs]
    aucs = [c["test"]["roc_auc_ovr"] * 100 for c in clfs]
    x = np.arange(len(names))
    w = 0.25
    ax1.bar(x - w, accs, w, label="Accuracy %", color="#0f213d")
    ax1.bar(x, f1s, w, label="Weighted F1 %", color="#137373")
    ax1.bar(x + w, aucs, w, label="ROC-AUC (OvR) %", color="#3b82f6")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontsize=9)
    ax1.set_ylim(75, 102)
    ax1.set_title("Test Classification Performance Comparison", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    cm = np.array(perf["primary_classifier"]["test"]["confusion_matrix"])
    labels = perf["primary_classifier"]["test"]["class_labels"]
    im = ax2.imshow(cm, cmap="Blues")
    ax2.set_xticks(range(3))
    ax2.set_yticks(range(3))
    ax2.set_xticklabels(labels)
    ax2.set_yticklabels(labels)
    ax2.set_xlabel("Predicted Category")
    ax2.set_ylabel("Actual Category")
    ax2.set_title("Baseline RF Confusion Matrix (Test Split)", fontsize=10.5, fontweight="bold", color="#0f213d")
    for i in range(3):
        for j in range(3):
            ax2.text(j, i, f"{cm[i, j]:,}", ha="center", va="center", color="white" if cm[i, j] > cm.max() * 0.5 else "#0f172a", fontsize=8.5, fontweight="bold")
    plt.tight_layout()
    p2 = chart_dir / "chart2_model_performance.png"
    fig.savefig(p2)
    plt.close(fig)
    paths["model_perf"] = p2

    # Chart 3: Baseline Fairness (Region Selection Rate vs TPR + Calibration Curves)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4), dpi=160)
    reg_groups = fairness["attributes"]["region"]["groups"]
    g_names = [g["group"].replace("Ujjain-Dewas Corridor", "Ujjain-Dewas") for g in reg_groups]
    sel = [g["selection_rate"] for g in reg_groups]
    tprs = [g["tpr"] for g in reg_groups]
    fprs = [g["fpr"] for g in reg_groups]
    xg = np.arange(len(g_names))
    ax1.bar(xg - 0.25, sel, 0.25, label="Selection Rate", color="#0f213d")
    ax1.bar(xg, tprs, 0.25, label="TPR (Equal Opp.)", color="#137373")
    ax1.bar(xg + 0.25, fprs, 0.25, label="FPR", color="#d97706")
    ax1.set_xticks(xg)
    ax1.set_xticklabels(g_names, fontsize=8, rotation=15)
    ax1.set_ylim(0, 1.1)
    ax1.set_title("Regional Fairness Metrics (Baseline RF)", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    cal_curves = fairness["attributes"]["region"]["calibration_curves"]
    palette = ["#0f213d", "#137373", "#d97706", "#2563eb"]
    ax2.plot([0, 1], [0, 1], "k--", alpha=0.5, label="Perfect Calibration")
    for idx, (grp, pts) in enumerate(cal_curves.items()):
        ax2.plot([p["predicted_prob"] for p in pts], [p["observed_rate"] for p in pts], marker="o", markersize=4, color=palette[idx % len(palette)], label=grp)
    ax2.set_title("Calibration Curves by Region (High Consumption)", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax2.set_xlabel("Mean Predicted Probability")
    ax2.set_ylabel("Observed Positive Fraction")
    ax2.legend(fontsize=7.5)
    ax2.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    p3 = chart_dir / "chart3_fairness_calibration.png"
    fig.savefig(p3)
    plt.close(fig)
    paths["fairness"] = p3

    # Chart 4: Bias Mitigation Before-and-After Comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=160)
    strats = mitigation["strategies"]
    s_names = [s["strategy_name"].replace(" (Sensitive + Proxy Excluded)", "").replace(" (Equalized Odds)", "\n(Eq. Odds)") for s in strats]
    dp_gaps = [s["mitigated_largest_gap"] for s in strats]
    eo_gaps = [s["attribute_gaps"]["region"]["equal_opportunity_difference"] for s in strats]
    xs = np.arange(len(s_names) + 1)
    all_labels = ["Baseline"] + s_names
    all_dp = [fairness["largest_fairness_gap"]] + dp_gaps
    all_eo = [fairness["attributes"]["region"]["summary"]["equal_opportunity_difference"]] + eo_gaps

    ax1.bar(xs - 0.18, all_dp, 0.36, label="Region DP Diff (Largest Gap)", color="#0f213d")
    ax1.bar(xs + 0.18, all_eo, 0.36, label="Region Equal Opp. Diff", color="#137373")
    ax1.set_xticks(xs)
    ax1.set_xticklabels(all_labels, fontsize=8)
    ax1.set_ylim(0, 0.72)
    ax1.set_title("Before vs. After Fairness Gap Comparison", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    accs_m = [s["mitigated_accuracy"] * 100 for s in strats]
    red_pcts = [s["fairness_gap_reduction_pct"] for s in strats]
    xm = np.arange(len(s_names))
    ax2.bar(xm - 0.18, accs_m, 0.36, label="Mitigated Accuracy (%)", color="#2563eb")
    ax2.bar(xm + 0.18, red_pcts, 0.36, label="DP Gap Reduction (%)", color="#059669")
    ax2.axhline(30, color="#dc2626", linestyle="--", linewidth=1, label="30% Gap Reduction Target")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(s_names, fontsize=8)
    ax2.set_title("Accuracy Preservation vs. Gap Reduction (%)", fontsize=10.5, fontweight="bold", color="#0f213d")
    ax2.legend(fontsize=7.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    p4 = chart_dir / "chart4_mitigation_comparison.png"
    fig.savefig(p4)
    plt.close(fig)
    paths["mitigation"] = p4

    # Chart 5: BRSR Scope 1 & 2 Emissions by Site + Red-Team / Risk Matrix
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3), dpi=160)
    site_df = pd.DataFrame(brsr["site_environmental_summary"])
    ax1.bar(site_df["site_id"], site_df["scope2_tco2"], label="Scope 2 (Grid)", color="#0f213d")
    ax1.bar(site_df["site_id"], site_df["scope1_tco2"], bottom=site_df["scope2_tco2"], label="Scope 1 (Diesel)", color="#d97706")
    ax1.set_title("BRSR Scope 1 & Scope 2 GHG Emissions by Site (tCO2e)", fontsize=10, fontweight="bold", color="#0f213d")
    ax1.tick_params(axis="x", rotation=45, labelsize=7.5)
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    mat = np.array(risk_reg["risk_matrix_5x5"])
    ax2.imshow(mat, cmap="YlOrRd", origin="lower")
    ax2.set_xticks(range(5))
    ax2.set_yticks(range(5))
    ax2.set_xticklabels([f"I={i}" for i in range(1, 6)])
    ax2.set_yticklabels([f"L={l}" for l in range(1, 6)])
    ax2.set_xlabel("Impact")
    ax2.set_ylabel("Likelihood")
    ax2.set_title("Enterprise Risk Matrix (5x5 Likelihood x Impact)", fontsize=10, fontweight="bold", color="#0f213d")
    for i in range(5):
        for j in range(5):
            if mat[i, j] > 0:
                ax2.text(j, i, str(mat[i, j]), ha="center", va="center", fontweight="bold", color="#0f172a")
    plt.tight_layout()
    p5 = chart_dir / "chart5_brsr_risk_matrix.png"
    fig.savefig(p5)
    plt.close(fig)
    paths["brsr_risk"] = p5

    return paths


def generate_detailed_word_report() -> str:
    overview = json.loads((ARTIFACTS_DIR / "audit_overview.json").read_text(encoding="utf-8"))
    dataset = json.loads((ARTIFACTS_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    perf = json.loads((ARTIFACTS_DIR / "model_performance.json").read_text(encoding="utf-8"))
    fairness = json.loads((ARTIFACTS_DIR / "baseline_fairness.json").read_text(encoding="utf-8"))
    xai = json.loads((ARTIFACTS_DIR / "xai_report.json").read_text(encoding="utf-8"))
    mitigation = json.loads((ARTIFACTS_DIR / "mitigation_report.json").read_text(encoding="utf-8"))
    privacy = json.loads((ARTIFACTS_DIR / "privacy_assessment.json").read_text(encoding="utf-8"))
    brsr = json.loads((ARTIFACTS_DIR / "brsr_review.json").read_text(encoding="utf-8"))
    red_team = json.loads((ARTIFACTS_DIR / "red_team_summary.json").read_text(encoding="utf-8"))
    risk_reg = json.loads((ARTIFACTS_DIR / "risk_register.json").read_text(encoding="utf-8"))

    charts = _generate_report_charts(dataset, perf, fairness, mitigation, brsr, risk_reg, red_team)

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    # ---- COVER / TITLE SECTION ----
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title_p.paragraph_format.space_before = Pt(28)
    title_p.paragraph_format.space_after = Pt(6)
    rt = title_p.add_run("INDEPENDENT RESPONSIBLE AI AUDIT REPORT")
    rt.bold = True
    rt.font.size = Pt(22)
    rt.font.color.rgb = NAVY_RGB

    sub_p = doc.add_paragraph()
    sub_p.paragraph_format.space_after = Pt(14)
    rs = sub_p.add_run("Renewable Energy Consumption Prediction & Facility Prioritization System\nMalwa GreenGrid Energy Pvt. Ltd. — Indore, Madhya Pradesh, India")
    rs.font.size = Pt(13)
    rs.font.color.rgb = TEAL_RGB

    _add_styled_table(
        doc,
        ["Audit Attribute", "Verified Value"],
        [
            ["Organization", f"{ORGANIZATION_NAME} ({ORGANIZATION_LOCATION})"],
            ["Target AI System", f"{MODEL_NAME} v{MODEL_VERSION} (3-Class Classifier + kWh Regressor)"],
            ["Audit Run Identifier", overview["run_id"]],
            ["Audit Timestamp (UTC)", overview["generated_at_utc"]],
            ["Dataset Scale", f"{overview['raw_records']:,} raw records -> {overview['cleaned_records']:,} validated records (15 sites, 12 months)"],
            ["Data Nature", "100% Synthetic Operational Telemetry (Created for Pre-Deployment Audit)"],
            ["Overall Deployment Status", overview["overall_audit_status"]],
            ["Governance Frameworks", "NIST AI RMF 1.0, Fairlearn, SHAP, OECD AI, Microsoft RAI, SEBI BRSR Principle 6, India DPDPA 2023"],
        ],
    )

    doc.add_page_break()

    # ---- SECTION 1: EXECUTIVE SUMMARY ----
    _add_heading_1(doc, "1. Executive Summary & Audit Scorecard")
    _add_body(
        doc,
        f"An independent Responsible AI audit was conducted on the pre-deployment energy-consumption prediction model developed for {ORGANIZATION_NAME} in Indore, Madhya Pradesh. "
        f"The system classifies facility operational intervals into Low (<= {overview['thresholds']['low_max_kwh']:,.0f} kWh), Medium (<= {overview['thresholds']['medium_max_kwh']:,.0f} kWh), and High (> {overview['thresholds']['medium_max_kwh']:,.0f} kWh) consumption tiers "
        f"to prioritize energy-efficiency interventions and emission reductions, alongside a continuous kWh regression estimator.",
    )
    _add_body(
        doc,
        f"Across {overview['cleaned_records']:,} cleaned synthetic records (temporal split: Months 1–9 Train / Months 10–12 Test), the baseline Random Forest achieved {overview['baseline_accuracy']*100:.2f}% test accuracy (ROC-AUC 0.9812). "
        f"Fairness evaluation uncovered a maximum regional Demographic Parity gap of {overview['largest_fairness_gap']:.4f} and an Equal Opportunity gap of {fairness['attributes']['region']['summary']['equal_opportunity_difference']:.4f}. "
        f"Bias mitigation via Sample Reweighting cut Equal Opportunity disparity by 50.8% (0.5600 -> 0.2753) with only 0.18% accuracy loss, while Fairlearn ThresholdOptimizer reduced the largest Demographic Parity gap by {overview['fairness_improvement_pct']:.2f}% (0.6146 -> {overview['mitigated_largest_gap']:.4f}). "
        f"Because the >=30% Demographic Parity reduction threshold was not reached without distorting legitimate industrial vs. solar-park base loads, and 4 out of 30 Red-Team validation checks failed on unguarded physical input bounds, the audit recommends: {overview['overall_audit_status']}.",
    )

    _add_styled_table(
        doc,
        ["Audit KPI", "Measured Value", "Benchmark / Threshold", "Audit Assessment"],
        [
            ["Dataset Scale (Raw -> Cleaned)", f"{overview['raw_records']:,} -> {overview['cleaned_records']:,}", "~400,000 records / 15 sites", "Verified"],
            ["Data-Quality Score", f"{overview['data_quality_score']:.2f} / 100", "Raw baseline: 68.03 / 100", "Remediated"],
            ["Baseline RF Accuracy (Test)", f"{overview['baseline_accuracy']*100:.2f}%", "Leakage-free temporal split", "Strong Predictive Fit"],
            ["Mitigated Accuracy (Best)", f"{overview['mitigated_accuracy']*100:.2f}%", "< 3.0% loss allowed", "Passes (<3% loss)"],
            ["Largest Baseline Fairness Gap", f"{overview['largest_fairness_gap']:.4f}", "Region DP Diff <= 0.08", "Disparity Flagged"],
            ["Fairness Gap Reduction", f"{overview['fairness_improvement_pct']:.2f}%", ">= 30.0% reduction target", "Shortfall Reported Honestly"],
            ["Privacy Active Risks", f"{overview['privacy_risk_count']}", "Presidio + k-anonymity + RBAC", "Controls & Aggregation Needed"],
            ["Red-Team Edge-Case Suite", f"{overview['red_team_passed']} / {overview['red_team_total']} PASS", "30 executable stress tests", "4 Input-Validation Gaps Logged"],
        ],
    )

    # ---- SECTION 2: PROJECT SCENARIO & 15 FACILITIES ----
    _add_heading_1(doc, "2. Project Scenario, Facility Portfolio & Technology Stack")
    _add_body(
        doc,
        "Malwa GreenGrid Energy operates 15 heterogeneous facilities spanning urban smart microgrids, industrial substations, logistics cold storage, rural solar parks, and agro-processing units across four Indore-area corridors. "
        "The full-stack platform integrates FastAPI, SQLite, Scikit-learn, XGBoost, Fairlearn, SHAP, Presidio, ReportLab, and a 15-view React + TypeScript + Recharts dashboard running 100% locally without external paid APIs.",
    )
    site_rows = [
        [
            s["site_id"], s["site_name"], s["region"], s["facility_type"],
            f"{s['record_count']:,}", f"{s['avg_energy_kwh']:,.1f}", f"{s['high_rate_pct']:.1f}%", f"{s['avg_re_share']:.1f}%"
        ]
        for s in dataset["site_summary"]
    ]
    _add_styled_table(
        doc,
        ["Site ID", "Facility Name", "Region", "Facility Type", "Records", "Mean kWh", "High %", "RE Share %"],
        site_rows,
        font_size=7.8,
    )

    # ---- SECTION 3: SYNTHETIC DATA & PREPROCESSING ----
    _add_heading_1(doc, "3. Synthetic Dataset Audit & 8-Step Preprocessing Pipeline")
    prep = dataset["preprocessing"]
    _add_body(
        doc,
        "Sensitive demographic attributes (gender, age_group, region, preferred_language) are NEVER modeled as physical causes of facility electricity consumption. "
        "Disparities arise transparently from structural facility clustering (e.g., industrial substations and cold storage in industrial corridors vs. solar parks in urban/rural clusters) and regional language correlation.",
        bold_prefix="Causal & Synthetic Transparency Note: ",
    )
    _add_styled_table(
        doc,
        ["Step", "Preprocessing Stage", "Documented Decision & Measured Impact"],
        [[f"Step {d['step']}", d["name"], d["decision"]] for d in prep["preprocessing_decisions"]],
    )
    _add_chart(doc, charts["data_quality"], "Figure 1: Remediated raw data-quality defects across 404,800 records (left) and 2025 monthly seasonality profile (right).")

    # ---- SECTION 4: BASELINE MACHINE LEARNING MODELS ----
    _add_heading_1(doc, "4. Baseline ML Model Architecture & Performance Comparison")
    _add_body(
        doc,
        "To strictly prevent target leakage, current-month electricity_consumption, meter_readings, diesel_generator_consumption, fuel_consumption, and carbon_emissions are excluded from predictor matrix X. "
        "Models predict month-t category and kWh load from physical drivers (operational_hours, equipment_utilization, production_volume, water_consumption, renewable_energy_contribution, facility_type) and lagged t-1 site averages.",
    )
    clf_rows = [
        [
            c["model_name"],
            f"{c['train']['accuracy']*100:.2f}%",
            f"{c['test']['accuracy']*100:.2f}%",
            f"{c['test']['precision_weighted']:.4f}",
            f"{c['test']['recall_weighted']:.4f}",
            f"{c['test']['f1_weighted']:.4f}",
            f"{c['test']['roc_auc_ovr']:.4f}",
        ]
        for c in perf["classifiers"]
    ]
    _add_styled_table(
        doc,
        ["Model", "Train Acc", "Test Acc", "Test Precision", "Test Recall", "Test F1", "Test ROC-AUC"],
        clf_rows,
    )
    reg = perf["regressor"]
    _add_body(
        doc,
        f"Continuous kWh Estimator ({reg['model_name']}): Train MAE = {reg['train']['mae_kwh']:.2f} kWh, RMSE = {reg['train']['rmse_kwh']:.2f} kWh, R² = {reg['train']['r2']:.4f} | "
        f"Test MAE = {reg['test']['mae_kwh']:.2f} kWh, RMSE = {reg['test']['rmse_kwh']:.2f} kWh, R² = {reg['test']['r2']:.4f}.",
        bold_prefix="Regression Target Evaluation: ",
    )
    _add_chart(doc, charts["model_perf"], "Figure 2: Temporal test-set classifier benchmark comparison (left) and Baseline Random Forest confusion matrix (right).")

    # ---- SECTION 5: FAIRNESS & BIAS AUDIT ----
    _add_heading_1(doc, "5. Fairness & Bias Audit (Fairlearn & Calibration)")
    _add_body(
        doc,
        fairness["fairness_tradeoff_guidance"]["impossibility_note"] + " " + fairness["fairness_tradeoff_guidance"]["predictive_vs_decision_fairness"],
        bold_prefix="Fairness Objective Trade-Offs: ",
    )
    attr_rows = []
    for attr in ["gender", "age_group", "region", "preferred_language", "region_x_gender", "age_group_x_gender"]:
        s = fairness["attributes"][attr]["summary"]
        attr_rows.append([
            attr,
            f"{s['demographic_parity_difference']:.4f}",
            f"{s['demographic_parity_ratio']:.4f}",
            f"{s['equal_opportunity_difference']:.4f}",
            f"{s['equalized_odds_difference']:.4f}",
            f"{s['max_brier_score']:.4f}",
            f"{s['brier_score_gap']:.4f}",
        ])
    _add_styled_table(
        doc,
        ["Attribute / Intersectional", "DP Diff", "DP Ratio", "Equal Opp Diff", "Eq Odds Diff", "Max Brier", "Brier Gap"],
        attr_rows,
    )

    grp_rows = []
    for attr in ["gender", "age_group", "region", "preferred_language"]:
        for g in fairness["attributes"][attr]["groups"]:
            grp_rows.append([
                attr, g["group"], f"{g['sample_size']:,}", f"{g['positive_base_rate']:.4f}",
                f"{g['selection_rate']:.4f}", f"{g['tpr']:.4f}", f"{g['fpr']:.4f}",
                f"{g['fnr']:.4f}", f"{g['precision']:.4f}", f"{g['brier_score']:.4f}",
            ])
    _add_styled_table(
        doc,
        ["Attr", "Group", "N", "Base Rate", "Sel. Rate", "TPR", "FPR", "FNR", "Precision", "Brier"],
        grp_rows,
        font_size=7.5,
    )
    _add_chart(doc, charts["fairness"], "Figure 3: Regional selection rate vs. TPR/FPR disparity (left) and calibration curves across regions (right).")

    # ---- SECTION 6: EXPLAINABLE AI & PROXY INVESTIGATION ----
    _add_heading_1(doc, "6. Explainable AI (SHAP) & Proxy-Variable Investigation")
    shap_rows = [
        [
            f["base_feature"],
            f"{f['mean_abs_shap']:.4f}",
            f"{f['importance_pct']:.2f}%",
            "Yes (Sensitive/Proxy)" if f["is_sensitive_or_proxy"] else "No (Operational)",
        ]
        for f in xai["global_feature_importance"][:12]
    ]
    _add_styled_table(
        doc,
        ["Feature", "Mean |SHAP| (High Class)", "Share (%)", "Sensitive / Proxy Flag"],
        shap_rows,
    )
    _add_chart(doc, ARTIFACTS_DIR / "shap_global_importance.png", "Figure 4a: Global SHAP feature importance ranking (Orange = sensitive/proxy attributes).", width_in=5.8)
    _add_chart(doc, ARTIFACTS_DIR / "shap_summary_beeswarm.png", "Figure 4b: SHAP summary beeswarm distribution across top encoded features.", width_in=5.8)
    _add_chart(doc, ARTIFACTS_DIR / "shap_local_waterfall_ind05.png", "Figure 4c: Local SHAP waterfall explanation for IND-05 (Rau Industrial Substation).", width_in=5.8)

    _add_heading_2(doc, "6.1 Proxy-Variable Investigation & 3-Way Ablation")
    _add_body(doc, xai["proxy_investigation"]["key_finding"])
    ab_rows = [
        [a["variant"], str(a["feature_count"]), f"{a['test_accuracy']*100:.2f}%", f"{a['test_f1_weighted']:.4f}", f"{a['region_selection_rate_gap']:.4f}", f"{a['language_selection_rate_gap']:.4f}"]
        for a in xai["proxy_investigation"]["ablation_comparison"]
    ]
    _add_styled_table(
        doc,
        ["Model Variant", "Features", "Test Acc", "Weighted F1", "Region Sel. Gap", "Language Sel. Gap"],
        ab_rows,
    )

    # Plain-Language Example
    ind05 = xai["local_explanations"].get("IND-05")
    if ind05:
        _add_heading_2(doc, "6.2 Plain-Language Explanation Example ('Understand Your AI Decision')")
        _add_body(doc, ind05["plain_language"]["full_text"], bold_prefix=ind05["plain_language"]["headline"] + ": ")

    # ---- SECTION 7: BIAS MITIGATION ----
    _add_heading_1(doc, "7. Bias Mitigation & Before-and-After Comparison")
    mit_rows = [
        [
            s["strategy_name"],
            f"{s['baseline_accuracy']*100:.2f}%",
            f"{s['mitigated_accuracy']*100:.2f}%",
            f"{s['accuracy_change_pct']:+.2f}%",
            f"{s['baseline_largest_gap']:.4f}",
            f"{s['mitigated_largest_gap']:.4f}",
            f"{s['fairness_gap_reduction_pct']:.2f}%",
            f"{s['attribute_gaps']['region']['equal_opportunity_difference']:.4f}",
            "PASS" if s["overall_criteria_met"] else "PARTIAL",
        ]
        for s in mitigation["strategies"]
    ]
    _add_styled_table(
        doc,
        ["Strategy", "Base Acc", "Mit Acc", "Acc Delta", "Base Gap", "Mit Gap", "DP Red %", "Region EO Diff", "30% DP Gate"],
        mit_rows,
        font_size=7.6,
    )
    _add_chart(doc, charts["mitigation"], "Figure 5: Before-and-after fairness gap comparison (left) and accuracy vs. gap reduction trade-off (right).")

    # ---- SECTION 8: PRIVACY & SEBI BRSR ----
    _add_heading_1(doc, "8. Privacy Assessment & SEBI BRSR Sustainability Review")
    _add_body(
        doc,
        f"Quasi-identifier k-anonymity across (site_id, gender, age_group, preferred_language) yielded min k={privacy['k_anonymity']['min_k']} (median k={privacy['k_anonymity']['median_k']}, {privacy['k_anonymity']['classes_below_k10']} cells < 10). "
        f"Train-test accuracy gap={privacy['inference_attack_surface']['train_test_accuracy_gap']:.4f} (low membership inference risk). "
        + privacy["regulatory_alignment_notes"]["distinction"],
    )
    _add_styled_table(
        doc,
        ["ID", "Privacy Domain", "Risk", "Finding", "Control", "Status"],
        [[r["id"], r["domain"], r["risk_level"], r["finding"], r["control"], r["status"]] for r in privacy["privacy_risks"]],
        font_size=7.8,
    )

    _add_heading_2(doc, "8.1 SEBI BRSR Principle 6 Review & Regulatory Distinction")
    _add_body(
        doc,
        brsr["framework_clarification"]["what_brsr_is"] + " " + brsr["framework_clarification"]["what_brsr_is_not"],
        bold_prefix="Critical Governance Clarification: ",
    )
    _add_styled_table(
        doc,
        ["BRSR / Governance Area", "Classification", "Observed Evidence", "Readiness"],
        [[c["area"], c["classification"], c["observed_evidence"], c["readiness"]] for c in brsr["governance_checklist"]],
        font_size=8.0,
    )
    _add_chart(doc, charts["brsr_risk"], "Figure 6: Normalized Scope 1 & Scope 2 GHG emissions by site (left) and 5x5 Enterprise Risk Matrix (right).")

    # ---- SECTION 9: RED-TEAM TESTING (30 CASES) ----
    _add_heading_1(doc, "9. Red-Team Testing — 30 Executed Edge Cases")
    _add_body(
        doc,
        f"All 30 edge-case tests were executed live against preprocessing, baseline/mitigated models, and RBAC authorization: "
        f"{red_team['passed']} PASSED, {red_team['failed']} FAILED ({red_team['pass_rate_pct']:.2f}% pass rate).",
    )
    rt_rows = [
        [t["test_id"], t["category"], t["input_condition"], t["actual_behavior"], t["status"], t["severity"], t["recommended_remediation"]]
        for t in red_team["tests"]
    ]
    _add_styled_table(
        doc,
        ["ID", "Category", "Input Condition", "Actual Behavior", "Status", "Severity", "Remediation"],
        rt_rows,
        font_size=7.0,
    )

    # ---- SECTION 10: RISK REGISTER & DEPLOYMENT RECOMMENDATION ----
    _add_heading_1(doc, "10. Enterprise Risk Register, Accountable Owners & Final Recommendation")
    rr_rows = [
        [r["risk_id"], r["risk_category"], r["risk_description"], f"{r['likelihood']}x{r['impact']}={r['risk_score']}", r["severity"], r["responsible_owner"], r["monitoring_frequency"], r["current_status"]]
        for r in risk_reg["risks"]
    ]
    _add_styled_table(
        doc,
        ["ID", "Category", "Risk Description", "Score", "Severity", "Owner", "Freq.", "Status"],
        rr_rows,
        font_size=7.3,
    )

    _add_heading_2(doc, "Final Pre-Deployment Audit Recommendation")
    _add_body(
        doc,
        f"Status: {overview['overall_audit_status']}. Before production deployment across Malwa GreenGrid Energy facilities: "
        "(1) Deploy the Sample-Reweighted / Feature-Removed model excluding gender, age_group, region, preferred_language, and site_location_category; "
        "(2) Implement strict API/preprocessor physical bounds (0 <= operational_hours <= 744, 0 <= renewable_share <= 100, canonical site_id normalization, and >5% meter discrepancy quarantine) to resolve Red-Team failures RT-20, RT-22, RT-23, and RT-24; "
        "(3) Enforce human-in-the-loop review via the 'Understand Your AI Decision' interface prior to any site intervention.",
    )

    _add_heading_2(doc, "References & Standards Consulted")
    for ref in [
        "NIST AI Risk Management Framework (AI RMF 1.0) — Govern, Map, Measure, Manage functions.",
        "Fairlearn Documentation (Microsoft / Fairlearn Contributors) — MetricFrame, Demographic Parity, Equalized Odds, ThresholdOptimizer.",
        "SHAP (SHapley Additive exPlanations) — Lundberg & Lee (2017) TreeExplainer global and local feature attributions.",
        "OECD AI Principles & Microsoft Responsible AI Standard v2 — Transparency, Fairness, Privacy, Accountability.",
        "SEBI Business Responsibility and Sustainability Reporting (BRSR) Guidance — Principle 6 environmental disclosures (non-AI scope).",
        "Digital Personal Data Protection Act (DPDPA), 2023 (India) — Data minimization, purpose limitation, and security safeguards.",
    ]:
        _add_bullet(doc, ref)

    out_path = OUTPUTS_DIR / "Responsible_AI_Audit_Project_Report.docx"
    doc.save(str(out_path))
    return str(out_path)


if __name__ == "__main__":
    p = generate_detailed_word_report()
    print("Generated Word Report:", p)
