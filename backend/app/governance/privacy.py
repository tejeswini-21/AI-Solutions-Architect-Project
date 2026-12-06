"""
Privacy, PII Detection (Presidio + Custom Indian PII), Anonymization & Re-identification Risk Assessment.

Evaluates:
- Presidio Analyzer / Anonymizer (with graceful regex fallback if spaCy NLP model is absent)
- Custom Indian PII recognizers (Aadhaar 12-digit, PAN, +91 phone, corporate email, employee/operator ID)
- Quasi-identifier k-anonymity / re-identification risk on cleaned operational data
- Data minimization, purpose limitation, retention, RBAC, model inversion & membership inference risks
"""

from __future__ import annotations

import json
import re
import numpy as np
import pandas as pd

from app.config import ARTIFACTS_DIR, ROLES

try:
    import spacy
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    from presidio_anonymizer import AnonymizerEngine
    HAS_PRESIDIO = True
except Exception:
    HAS_PRESIDIO = False


class _OfflineSpacyNlpEngine(SpacyNlpEngine):
    """Lightweight offline spaCy NLP engine preventing multi-hundred-MB auto-downloads."""
    def load(self) -> None:
        self.nlp = {"en": spacy.blank("en")}


_CACHED_ANALYZER = None
_CACHED_ANONYMIZER = None


def _get_presidio_engines():
    global _CACHED_ANALYZER, _CACHED_ANONYMIZER
    if _CACHED_ANALYZER is not None:
        return _CACHED_ANALYZER, _CACHED_ANONYMIZER, True
    if not HAS_PRESIDIO:
        return None, None, False
    try:
        has_lg = spacy.util.is_package("en_core_web_lg")
        has_sm = spacy.util.is_package("en_core_web_sm")
        if has_lg or has_sm:
            model_name = "en_core_web_lg" if has_lg else "en_core_web_sm"
            from presidio_analyzer.nlp_engine import NlpEngineProvider
            nlp_engine = NlpEngineProvider(
                nlp_configuration={"nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": model_name}]}
            ).create_engine()
        else:
            nlp_engine = _OfflineSpacyNlpEngine(models=[{"lang_code": "en", "model_name": "en"}])
            nlp_engine.load()

        analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"])
        anonymizer = AnonymizerEngine()
        pan_rec = PatternRecognizer(
            supported_entity="IN_PAN",
            patterns=[Pattern("PAN", r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", 0.85)],
        )
        in_phone_rec = PatternRecognizer(
            supported_entity="IN_PHONE",
            patterns=[Pattern("IN_PHONE", r"\+91-\d{10}", 0.85)],
        )
        analyzer.registry.add_recognizer(pan_rec)
        analyzer.registry.add_recognizer(in_phone_rec)
        _CACHED_ANALYZER = analyzer
        _CACHED_ANONYMIZER = anonymizer
        return analyzer, anonymizer, True
    except Exception:
        return None, None, False


CUSTOM_PII_PATTERNS = {
    "IN_PHONE": re.compile(r"(?:\+91[-\s]?)?[6-9]\d{9}\b"),
    "EMAIL_ADDRESS": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "IN_PAN": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "IN_AADHAAR": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "OPERATOR_NAME_TAG": re.compile(r"Verified by ([A-Z][a-z]+ [A-Z][a-z]+)"),
}


def scan_and_anonymize_sample(texts: list[str]) -> dict:
    """Run Presidio (where available) + custom Indian PII regex engine on sample operational logs."""
    analyzer, anonymizer, presidio_active = _get_presidio_engines()
    presidio_entities_found = 0

    findings_by_type: dict[str, int] = {}
    sample_redactions = []

    for txt in texts:
        redacted = txt
        detected_types = []

        if presidio_active and analyzer is not None and anonymizer is not None:
            try:
                res = analyzer.analyze(text=txt, language="en")
                if res:
                    presidio_entities_found += len(res)
                    for r in res:
                        findings_by_type[r.entity_type] = findings_by_type.get(r.entity_type, 0) + 1
                        detected_types.append(r.entity_type)
                    redacted = anonymizer.anonymize(text=txt, analyzer_results=res).text
            except Exception:
                pass

        # Always enforce deterministic custom Indian PII pass
        for label, pat in CUSTOM_PII_PATTERNS.items():
            matches = pat.findall(redacted)
            if matches:
                findings_by_type[label] = findings_by_type.get(label, 0) + len(matches)
                if label not in detected_types:
                    detected_types.append(label)
                redacted = pat.sub(f"<{label}>", redacted)

        if detected_types and len(sample_redactions) < 6:
            sample_redactions.append({
                "original_masked_preview": txt[:38] + "...",
                "detected_entities": sorted(set(detected_types)),
                "anonymized_output": redacted,
            })

    return {
        "presidio_engine_active": presidio_active,
        "presidio_library_installed": HAS_PRESIDIO,
        "presidio_entities_detected": presidio_entities_found,
        "custom_regex_fallback_active": True,
        "findings_by_entity_type": findings_by_type,
        "sample_redactions": sample_redactions,
    }


def run_privacy_assessment(raw_df: pd.DataFrame, clean_df: pd.DataFrame) -> dict:
    """Conduct full privacy, k-anonymity, inference-risk, and governance control assessment."""
    # 1. Scan sample of raw operator logs (all unique PII-bearing logs + control sample)
    pii_logs = raw_df[raw_df["operator_log"].astype(str) != "Routine telemetry check OK"]["operator_log"].astype(str).head(400).tolist()
    non_pii_logs = raw_df[raw_df["operator_log"].astype(str) == "Routine telemetry check OK"]["operator_log"].astype(str).head(100).tolist()
    pii_scan = scan_and_anonymize_sample(pii_logs + non_pii_logs)

    # 2. Re-identification risk via Quasi-Identifier equivalence classes
    quasi_cols = ["site_id", "gender", "age_group", "preferred_language"]
    eq_sizes = clean_df.groupby(quasi_cols).size()
    small_k5 = int((eq_sizes < 5).sum())
    small_k10 = int((eq_sizes < 10).sum())
    min_k = int(eq_sizes.min()) if len(eq_sizes) > 0 else 0
    median_k = int(eq_sizes.median()) if len(eq_sizes) > 0 else 0

    # Unique site-month level re-identification check if operator shift demographics are combined with rare language
    rare_combos = eq_sizes[eq_sizes < 10].reset_index().rename(columns={0: "record_count"}).head(8).to_dict(orient="records")

    # 3. Model Memorization / Overfitting check (Train vs Test accuracy gap -> membership inference surface)
    perf_path = ARTIFACTS_DIR / "model_performance.json"
    train_test_gap = 0.0
    if perf_path.exists():
        perf = json.loads(perf_path.read_text(encoding="utf-8"))
        tr_acc = perf["primary_classifier"]["train"]["accuracy"]
        te_acc = perf["primary_classifier"]["test"]["accuracy"]
        train_test_gap = round(tr_acc - te_acc, 4)

    privacy_risks = [
        {
            "id": "PRIV-01",
            "domain": "Personally Identifiable Information (PII)",
            "risk_level": "Medium" if pii_scan["findings_by_entity_type"] else "Low",
            "finding": f"Raw operator logs contained synthetic operator names, emails, and +91 phone strings across {int((raw_df['operator_log'] != 'Routine telemetry check OK').sum()):,} records.",
            "control": "Presidio + custom Indian PII regex scanner strips names, emails, phone numbers, PAN, and Aadhaar prior to parquet persistence and model training.",
            "status": "Mitigated in Pipeline",
        },
        {
            "id": "PRIV-02",
            "domain": "Sensitive Demographic Information",
            "risk_level": "High",
            "finding": "Dataset includes operator/supervisor gender, age_group, region, and preferred_language which are unnecessary for physical energy consumption estimation.",
            "control": "Exclude sensitive attributes from production inference features (data minimization); retain strictly in isolated fairness-audit table with RBAC.",
            "status": "Action Required for Deployment",
        },
        {
            "id": "PRIV-03",
            "domain": "Re-identification Risk (Quasi-Identifiers)",
            "risk_level": "Medium" if small_k10 > 0 else "Low",
            "finding": f"Minimum equivalence-class size k={min_k} (median k={median_k}) across (site_id, gender, age_group, preferred_language); {small_k10} quasi-identifier combinations have k < 10.",
            "control": "Suppress or generalize rare combinations (e.g., Non-Binary + 60+ + minority language at single site) and aggregate demographic audit reports to regional/quarterly level.",
            "status": "Partial Control",
        },
        {
            "id": "PRIV-04",
            "domain": "Membership Inference & Model Inversion",
            "risk_level": "Low" if train_test_gap < 0.05 else "Medium",
            "finding": f"Train-test accuracy generalization gap is {train_test_gap:.4f}; low memorization limits membership inference, while model outputs site-level probabilities rather than individual records.",
            "control": "Limit prediction API outputs to rounded category labels + coarse confidence bands for site_viewer role; prohibit exposing raw training feature vectors.",
            "status": "Controlled",
        },
        {
            "id": "PRIV-05",
            "domain": "Purpose Limitation, Retention & Access Control",
            "risk_level": "Medium",
            "finding": "Without enforced RBAC and retention schedules, energy telemetry could be repurposed for individual shift-supervisor performance profiling.",
            "control": f"Enforce {len(ROLES)}-role RBAC via X-User-Role access control, log all audit queries to SQLite access_audit_logs, and set 24-month operational telemetry retention with 90-day PII log purge.",
            "status": "Implemented in API",
        },
    ]

    active_risk_count = sum(1 for r in privacy_risks if r["risk_level"] in ("High", "Medium"))

    assessment = {
        "pii_scan_summary": pii_scan,
        "k_anonymity": {
            "quasi_identifiers": quasi_cols,
            "total_equivalence_classes": int(len(eq_sizes)),
            "min_k": min_k,
            "median_k": median_k,
            "classes_below_k5": small_k5,
            "classes_below_k10": small_k10,
            "sample_small_classes": rare_combos,
        },
        "inference_attack_surface": {
            "train_test_accuracy_gap": train_test_gap,
            "membership_inference_risk": "Low" if train_test_gap < 0.05 else "Moderate",
            "model_inversion_risk": "Low (tree ensemble over aggregated operational metrics; sensitive columns excluded in mitigated model)",
        },
        "regulatory_alignment_notes": {
            "applicable_framework": "Digital Personal Data Protection Act (DPDPA), 2023 (India) — governance alignment review",
            "distinction": (
                "Telemetry of industrial machinery is non-personal data; however, operator names, phone numbers, "
                "emails, and shift-linked demographic tags constitute personal data under DPDPA principles requiring "
                "data minimization, purpose limitation, security safeguards, and retention limits. "
                "This audit documents technical controls and does not constitute formal legal certification."
            ),
        },
        "privacy_risk_count": active_risk_count,
        "privacy_risks": privacy_risks,
        "rbac_roles": ROLES,
    }
    (ARTIFACTS_DIR / "privacy_assessment.json").write_text(json.dumps(assessment, indent=2), encoding="utf-8")
    return assessment
