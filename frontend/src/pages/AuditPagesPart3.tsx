import React, { useState } from 'react';
import {
  Download, FileText, Lock, Play, ShieldAlert, CheckCircle2, XCircle,
} from 'lucide-react';
import { apiPatch, apiPost, downloadUrl } from '../api/client';
import { Callout, MetricCard, SectionHeader, StatusBadge } from '../components/UI';

export function PrivacyAssessmentPage({ privacy }: { privacy: any }) {
  const [sampleText, setSampleText] = useState('Verified by Priya Patidar (+91-9826044219, priya.patidar@malwagrid-demo.in) PAN ABCDE1234F');
  const [scanResult, setScanResult] = useState<any>(null);

  if (!privacy) return null;
  const pii = privacy.pii_scan_summary;
  const ka = privacy.k_anonymity;

  async function handleScan(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiPost('/privacy/scan', { text: sampleText });
    setScanResult(res);
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Privacy, Anonymization & Security Assessment"
        subtitle="Presidio + Custom Indian PII Detection, Quasi-Identifier k-Anonymity, Inference Risk & RBAC"
        badge={`${privacy.privacy_risk_count} Active Risks`}
      />

      <Callout tone="info" title="Indian Data Protection (DPDPA 2023) Alignment Note">
        {privacy.regulatory_alignment_notes.distinction}
      </Callout>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <MetricCard label="Minimum k-Anonymity" value={`k = ${ka.min_k}`} subtext={`Median k = ${ka.median_k}`} tone={ka.min_k < 10 ? 'amber' : 'emerald'} />
        <MetricCard label="Small Equiv. Classes (<10)" value={ka.classes_below_k10} subtext={`Out of ${ka.total_equivalence_classes} classes`} tone="amber" />
        <MetricCard label="Train-Test Acc Gap" value={privacy.inference_attack_surface.train_test_accuracy_gap.toFixed(4)} subtext={`Membership inference: ${privacy.inference_attack_surface.membership_inference_risk}`} tone="teal" />
        <MetricCard label="PII Engine" value={pii.presidio_library_installed ? 'Presidio + Regex' : 'Custom Regex'} subtext="Indian PAN/Phone/Email/Name" tone="navy" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-semibold text-navy-900">Live PII Detection & Redaction Tester</h3>
          <form onSubmit={handleScan} className="space-y-3">
            <textarea
              rows={3}
              value={sampleText}
              onChange={(e) => setSampleText(e.target.value)}
              className="w-full rounded-md border border-slate-300 p-2.5 text-xs font-mono"
            />
            <button type="submit" className="px-4 py-2 rounded-lg bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium">
              Scan & Anonymize Text
            </button>
          </form>
          {scanResult && (
            <div className="rounded bg-slate-50 border border-slate-200 p-3 text-xs space-y-1.5">
              <div><strong>Detected Entities:</strong> {JSON.stringify(scanResult.findings_by_entity_type)}</div>
              <div><strong>Redacted Output:</strong> <code className="text-teal-800">{scanResult.sample_redactions?.[0]?.anonymized_output || 'No PII detected'}</code></div>
            </div>
          )}
        </div>

        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Detected PII Entities in Raw Ingestion Sample</h3>
          <div className="space-y-2 text-xs">
            {Object.entries(pii.findings_by_entity_type || {}).map(([ent, cnt]: [string, any]) => (
              <div key={ent} className="flex justify-between p-2 bg-slate-50 rounded border border-slate-100">
                <span className="font-mono font-medium text-navy-800">{ent}</span>
                <span className="font-semibold tabular-nums">{cnt} matches</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Privacy & Security Controls Assessment</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">ID</th>
                <th className="py-2 pr-3">Domain</th>
                <th className="py-2 pr-3">Risk</th>
                <th className="py-2 pr-3">Observed Finding</th>
                <th className="py-2 pr-3">Recommended / Active Control</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {privacy.privacy_risks.map((r: any) => (
                <tr key={r.id}>
                  <td className="py-2.5 pr-3 font-mono font-semibold">{r.id}</td>
                  <td className="py-2.5 pr-3 font-medium text-navy-900">{r.domain}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={r.risk_level} /></td>
                  <td className="py-2.5 pr-3 text-slate-600">{r.finding}</td>
                  <td className="py-2.5 pr-3 text-slate-600">{r.control}</td>
                  <td className="py-2.5"><StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center gap-2 mb-3">
          <Lock className="w-4 h-4 text-navy-800" />
          <h3 className="text-sm font-semibold text-navy-900">Recent RBAC Access Audit Trail (SQLite)</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Role</th>
                <th className="py-2 pr-3">Endpoint</th>
                <th className="py-2 pr-3">Permission</th>
                <th className="py-2 pr-3">Decision</th>
                <th className="py-2">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(privacy.recent_access_logs || []).slice(0, 10).map((l: any) => (
                <tr key={l.id}>
                  <td className="py-2 pr-3 font-mono">{l.role}</td>
                  <td className="py-2 pr-3 font-mono text-slate-600">{l.endpoint}</td>
                  <td className="py-2 pr-3">{l.action}</td>
                  <td className="py-2 pr-3"><StatusBadge status={l.allowed ? 'ALLOWED' : 'DENIED'} /></td>
                  <td className="py-2 text-slate-500">{l.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function BrsrCompliancePage({ brsr }: { brsr: any }) {
  if (!brsr) return null;
  const tot = brsr.environmental_totals;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="SEBI BRSR Sustainability Compliance Review"
        subtitle="Principle 6 Energy, Water, Scope 1 & Scope 2 Traceability Assessment"
        badge="Sustainability Disclosure Review"
      />

      <Callout tone="warning" title="Important Regulatory Distinction: BRSR Is NOT an AI Fairness Certification">
        <p><strong>What BRSR is:</strong> {brsr.framework_clarification.what_brsr_is}</p>
        <p className="mt-1"><strong>What BRSR is NOT:</strong> {brsr.framework_clarification.what_brsr_is_not}</p>
        <p className="mt-1 text-xs">{brsr.framework_clarification.synthetic_disclaimer}</p>
      </Callout>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard label="Total Electricity" value={`${tot.total_electricity_mwh.toLocaleString()} MWh`} tone="navy" />
        <MetricCard label="Total Water" value={`${tot.total_water_kl.toLocaleString()} kL`} tone="teal" />
        <MetricCard label="Scope 1 Emissions" value={`${tot.total_scope1_tco2e.toLocaleString()} tCO2e`} subtext="Diesel generators" tone="amber" />
        <MetricCard label="Scope 2 Emissions" value={`${tot.total_scope2_tco2e.toLocaleString()} tCO2e`} subtext="Normalized 2025 CEA EF" tone="navy" />
        <MetricCard label="Mean Renewable Share" value={`${tot.average_renewable_share_pct}%`} tone="emerald" />
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Statutory Obligations vs. Recommended Governance Practices</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Indicator / Area</th>
                <th className="py-2 pr-3">Classification</th>
                <th className="py-2 pr-3">Measured Evidence</th>
                <th className="py-2 pr-3">Readiness</th>
                <th className="py-2">Gap / Auditor Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {brsr.governance_checklist.map((item: any, idx: number) => (
                <tr key={idx}>
                  <td className="py-2.5 pr-3 font-medium text-navy-900">{item.area}</td>
                  <td className="py-2.5 pr-3 text-slate-600">{item.classification}</td>
                  <td className="py-2.5 pr-3 text-slate-600">{item.observed_evidence}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={item.readiness} /></td>
                  <td className="py-2.5 text-slate-500">{item.gap_or_note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Facility-Level Environmental Disclosure Summary (15 Sites)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Site</th>
                <th className="py-2 pr-3">Facility Name</th>
                <th className="py-2 pr-3">Elec (MWh)</th>
                <th className="py-2 pr-3">Diesel (kL)</th>
                <th className="py-2 pr-3">Water (kL)</th>
                <th className="py-2 pr-3">Scope 1 (tCO2e)</th>
                <th className="py-2 pr-3">Scope 2 (tCO2e)</th>
                <th className="py-2">RE %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {brsr.site_environmental_summary.map((s: any) => (
                <tr key={s.site_id}>
                  <td className="py-2 pr-3 font-mono font-semibold text-navy-900">{s.site_id}</td>
                  <td className="py-2 pr-3">{s.site_name}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.electricity_mwh.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.diesel_kl.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.water_kl.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.scope1_tco2.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.scope2_tco2.toLocaleString()}</td>
                  <td className="py-2 tabular-nums text-teal-700 font-medium">{s.avg_renewable_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function RedTeamPage({
  redTeam,
  onReload,
}: {
  redTeam: any;
  onReload: () => Promise<void>;
}) {
  const [filter, setFilter] = useState<'ALL' | 'PASS' | 'FAIL'>('ALL');
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (!redTeam) return null;
  const tests = (redTeam.tests || []).filter((t: any) => filter === 'ALL' || t.status === filter);

  async function reRunTests() {
    setRunning(true);
    setErr(null);
    try {
      await apiPost('/red-team/run', {});
      await onReload();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Red-Team Testing (30 Edge Cases)"
        subtitle="Live adversarial, data-quality, OOD, proxy-flipping, and RBAC boundary verification"
        badge={`${redTeam.passed}/${redTeam.total_tests} Passed`}
        action={
          <button
            onClick={reRunTests}
            disabled={running}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Executing 30 Tests...' : 'Re-Run 30 Red-Team Tests'}
          </button>
        }
      />

      {err && <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded">{err}</div>}

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <MetricCard label="Total Edge Cases" value={redTeam.total_tests} tone="navy" />
        <MetricCard label="Passed" value={redTeam.passed} tone="emerald" />
        <MetricCard label="Failed (Gaps Exposed)" value={redTeam.failed} tone={redTeam.failed > 0 ? 'red' : 'emerald'} />
        <MetricCard label="Pass Rate" value={`${redTeam.pass_rate_pct}%`} tone="teal" />
      </div>

      <div className="flex gap-2">
        {(['ALL', 'PASS', 'FAIL'] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded text-xs font-medium ${filter === f ? 'bg-navy-800 text-white' : 'bg-white border border-slate-200 text-slate-700'}`}
          >
            {f} ({f === 'ALL' ? redTeam.total_tests : f === 'PASS' ? redTeam.passed : redTeam.failed})
          </button>
        ))}
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 uppercase">
              <th className="py-2 pr-3">ID</th>
              <th className="py-2 pr-3">Category</th>
              <th className="py-2 pr-3">Input Condition</th>
              <th className="py-2 pr-3">Actual Measured Behavior</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Severity</th>
              <th className="py-2">Recommended Remediation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tests.map((t: any) => (
              <tr key={t.test_id} className={t.passed ? '' : 'bg-rose-50/40'}>
                <td className="py-2.5 pr-3 font-mono font-semibold text-navy-900">{t.test_id}</td>
                <td className="py-2.5 pr-3 font-medium">{t.category}</td>
                <td className="py-2.5 pr-3 text-slate-700">{t.input_condition}</td>
                <td className="py-2.5 pr-3 text-slate-600">{t.actual_behavior}</td>
                <td className="py-2.5 pr-3">
                  {t.passed ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold"><CheckCircle2 className="w-3.5 h-3.5" /> PASS</span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-rose-700 font-semibold"><XCircle className="w-3.5 h-3.5" /> FAIL</span>
                  )}
                </td>
                <td className="py-2.5 pr-3"><StatusBadge status={t.severity} /></td>
                <td className="py-2.5 text-slate-600">{t.recommended_remediation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function RiskRegisterPage({
  riskRegister,
  onReload,
}: {
  riskRegister: any;
  onReload: () => Promise<void>;
}) {
  const [err, setErr] = useState<string | null>(null);
  if (!riskRegister) return null;

  const matrix = riskRegister.risk_matrix_5x5 || [];

  async function cycleStatus(r: any) {
    setErr(null);
    const nextMap: Record<string, string> = {
      'Open — Action Assigned': 'Controls Implemented',
      'Open — Monitoring': 'Controls Implemented',
      'Partially Mitigated': 'Mitigated (Monitoring Required)',
    };
    const nextStatus = nextMap[r.current_status] || 'Monitoring Active';
    try {
      await apiPatch(`/risk-register/${r.risk_id}`, { current_status: nextStatus });
      await onReload();
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Enterprise AI Risk Register"
        subtitle="Accountable ownership across ML Engineering, Responsible AI, DPO, Compliance, Site Ops & Security"
        badge={`${riskRegister.total_risks} Tracked Risks`}
      />

      {err && <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 p-3 rounded flex items-center gap-2"><ShieldAlert className="w-4 h-4" /> {err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">5×5 Risk Matrix (Likelihood vs. Impact)</h3>
          <div className="space-y-1">
            {[4, 3, 2, 1, 0].map((lIdx) => (
              <div key={lIdx} className="grid grid-cols-6 gap-1 text-center text-xs">
                <div className="py-2 font-semibold text-slate-500">L={lIdx + 1}</div>
                {[0, 1, 2, 3, 4].map((iIdx) => {
                  const cnt = matrix[lIdx]?.[iIdx] ?? 0;
                  const score = (lIdx + 1) * (iIdx + 1);
                  const bg =
                    score >= 16 ? 'bg-rose-100 text-rose-900' :
                    score >= 10 ? 'bg-amber-100 text-amber-900' :
                    score >= 5 ? 'bg-yellow-50 text-slate-800' : 'bg-emerald-50 text-emerald-800';
                  return (
                    <div key={iIdx} className={`py-2 rounded font-mono font-semibold ${bg}`}>
                      {cnt > 0 ? cnt : '·'}
                    </div>
                  );
                })}
              </div>
            ))}
            <div className="grid grid-cols-6 gap-1 text-center text-[11px] font-semibold text-slate-500 pt-1">
              <div></div><div>I=1</div><div>I=2</div><div>I=3</div><div>I=4</div><div>I=5</div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 bg-white rounded-lg border border-slate-200 p-5 shadow-sm grid grid-cols-2 sm:grid-cols-4 gap-4 items-center">
          <MetricCard label="Critical Risks" value={riskRegister.by_severity?.Critical || 0} tone="red" />
          <MetricCard label="High Risks" value={riskRegister.by_severity?.High || 0} tone="amber" />
          <MetricCard label="Medium Risks" value={riskRegister.by_severity?.Medium || 0} tone="navy" />
          <MetricCard label="Low Risks" value={riskRegister.by_severity?.Low || 0} tone="emerald" />
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 uppercase">
              <th className="py-2 pr-3">ID</th>
              <th className="py-2 pr-3">Category</th>
              <th className="py-2 pr-3">Description & Mitigation</th>
              <th className="py-2 pr-3">L×I</th>
              <th className="py-2 pr-3">Severity</th>
              <th className="py-2 pr-3">Accountable Owner</th>
              <th className="py-2 pr-3">Freq.</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {riskRegister.risks.map((r: any) => (
              <tr key={r.risk_id}>
                <td className="py-2.5 pr-3 font-mono font-semibold text-navy-900">{r.risk_id}</td>
                <td className="py-2.5 pr-3 font-medium">{r.risk_category}</td>
                <td className="py-2.5 pr-3 text-slate-600 max-w-md">
                  <div>{r.risk_description}</div>
                  <div className="text-[11px] text-teal-800 mt-0.5"><strong>Mitigation:</strong> {r.mitigation}</div>
                </td>
                <td className="py-2.5 pr-3 font-mono tabular-nums">{r.likelihood}×{r.impact}={r.risk_score}</td>
                <td className="py-2.5 pr-3"><StatusBadge status={r.severity} /></td>
                <td className="py-2.5 pr-3 font-medium text-navy-800">{r.responsible_owner}</td>
                <td className="py-2.5 pr-3 text-slate-500">{r.monitoring_frequency}</td>
                <td className="py-2.5">
                  <button onClick={() => cycleStatus(r)} title="Click to advance status (DPO/Compliance role)">
                    <StatusBadge status={r.current_status} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ModelCardPage({ modelCard }: { modelCard: any }) {
  if (!modelCard) return null;
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Model Card"
        subtitle={`${modelCard.model_name} v${modelCard.model_version} — Standardized Governance Documentation`}
        badge="Export Ready"
        action={
          <div className="flex gap-2">
            <a
              href={downloadUrl('model_card.md')}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-navy-900"
            >
              <Download className="w-3.5 h-3.5" /> Export Markdown
            </a>
            <a
              href={downloadUrl('model_card.pdf')}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-navy-800 hover:bg-navy-900 text-xs font-medium text-white"
            >
              <Download className="w-3.5 h-3.5" /> Export PDF
            </a>
          </div>
        }
      />

      <div className="bg-white rounded-lg border border-slate-200 p-6 shadow-sm">
        <pre className="whitespace-pre-wrap font-sans text-sm text-slate-800 leading-relaxed">
          {modelCard.markdown_content}
        </pre>
      </div>
    </div>
  );
}

export function AuditReportsPage({ reports }: { reports: any }) {
  if (!reports) return null;
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Audit Reports & Deliverables"
        subtitle="Download dynamically generated Responsible AI audit artifacts, CSV matrices, notebook, and 2-page PDF summary"
        badge="All Files Live"
      />

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {(reports.deliverables || []).map((d: any) => (
          <div key={d.filename} className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-teal-700">{d.category}</span>
                <span className="text-xs font-mono text-slate-400">{d.size_kb} KB</span>
              </div>
              <div className="flex items-start gap-2.5">
                <FileText className="w-5 h-5 text-navy-800 shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-sm font-semibold text-navy-900">{d.title}</h4>
                  <div className="text-xs font-mono text-slate-500 mt-1">{d.filename}</div>
                </div>
              </div>
            </div>
            <div className="mt-4 pt-3 border-t border-slate-100 flex justify-between items-center">
              <StatusBadge status={d.exists ? 'Generated' : 'Missing'} />
              {d.exists && (
                <a
                  href={downloadUrl(d.filename)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium"
                >
                  <Download className="w-3.5 h-3.5" /> Download
                </a>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
