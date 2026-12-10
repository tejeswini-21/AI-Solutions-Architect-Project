import React, { useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, LineChart, Line,
} from 'recharts';
import {
  Activity, AlertCircle, CheckCircle, Database, Play, ShieldCheck, Sliders, Sparkles,
} from 'lucide-react';
import { apiPost } from '../api/client';
import { Callout, MetricCard, SectionHeader, StatusBadge } from '../components/UI';

export function OverviewPage({
  overview,
  onNavigate,
}: {
  overview: any;
  onNavigate: (tab: string) => void;
}) {
  if (!overview) return null;

  const summaryBars = [
    { metric: 'Baseline Acc %', value: +(overview.baseline_accuracy * 100).toFixed(2) },
    { metric: 'Mitigated Acc %', value: +(overview.mitigated_accuracy * 100).toFixed(2) },
    { metric: 'Data Quality %', value: +overview.data_quality_score.toFixed(2) },
    { metric: 'Red-Team Pass %', value: +((overview.red_team_passed / overview.red_team_total) * 100).toFixed(2) },
  ];

  return (
    <div className="space-y-6">
      <SectionHeader
        title="VeritasGrid Executive Audit Overview"
        subtitle="Audited Entity: Malwa GreenGrid Energy Pvt. Ltd. — Indore, Madhya Pradesh, India"
        badge={overview.overall_audit_status}
        action={
          <button
            onClick={() => onNavigate('understand')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-semibold shadow-sm transition-colors"
          >
            <Sparkles className="w-4 h-4 text-amber-300" />
            Understand Your AI Decision
          </button>
        }
      />

      <Callout tone="info" title="Synthetic Audit Scope & Dynamic Computation">
        All metrics below are computed directly from the executed local pipeline on{' '}
        <strong>{overview.raw_records.toLocaleString()}</strong> raw synthetic records ({overview.cleaned_records.toLocaleString()} cleaned) across{' '}
        <strong>{overview.num_sites}</strong> Indore-region renewable and hybrid facilities.
      </Callout>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard
          label="Dataset Size (Cleaned)"
          value={overview.cleaned_records.toLocaleString()}
          subtext={`From ${overview.raw_records.toLocaleString()} raw logs`}
          tone="navy"
          icon={<Database className="w-4 h-4" />}
        />
        <MetricCard
          label="Monitored Sites"
          value={overview.num_sites}
          subtext="12 months (Jan–Dec 2025)"
          tone="teal"
        />
        <MetricCard
          label="Data-Quality Score"
          value={`${overview.data_quality_score.toFixed(1)} / 100`}
          subtext={`Raw baseline: ${overview.raw_data_quality_score.toFixed(1)}`}
          tone="emerald"
        />
        <MetricCard
          label="Baseline Accuracy"
          value={`${(overview.baseline_accuracy * 100).toFixed(2)}%`}
          subtext="Random Forest (Months 10–12 test)"
          tone="navy"
        />
        <MetricCard
          label="Mitigated Accuracy"
          value={`${(overview.mitigated_accuracy * 100).toFixed(2)}%`}
          subtext={overview.recommended_mitigation}
          tone="teal"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard
          label="Largest Fairness Gap"
          value={overview.largest_fairness_gap.toFixed(4)}
          subtext={`${overview.largest_fairness_gap_detail.attribute} (${overview.largest_fairness_gap_detail.metric.replace(/_/g, ' ')})`}
          tone="amber"
        />
        <MetricCard
          label="Fairness Improvement"
          value={`${overview.fairness_improvement_pct.toFixed(1)}%`}
          subtext={`Post-mitigation gap: ${overview.mitigated_largest_gap.toFixed(4)}`}
          tone="emerald"
        />
        <MetricCard
          label="Privacy Risk Count"
          value={overview.privacy_risk_count}
          subtext="Medium/High DPDPA review items"
          tone="amber"
        />
        <MetricCard
          label="Red-Team Summary"
          value={`${overview.red_team_passed} / ${overview.red_team_total} Pass`}
          subtext={`${overview.red_team_failed} edge-case gaps flagged`}
          tone={overview.red_team_failed > 0 ? 'amber' : 'emerald'}
        />
        <MetricCard
          label="Overall Audit Status"
          value={overview.overall_audit_status.includes('Conditional') ? 'Conditional' : 'Remediation'}
          subtext={overview.overall_audit_status}
          tone="teal"
          icon={<ShieldCheck className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-4">Audit Pillar Readiness Benchmarks (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summaryBars} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" fill="#059669" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-4">Recent Audit Run Ledger (SQLite)</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 uppercase">
                  <th className="py-2 pr-3">Run ID</th>
                  <th className="py-2 pr-3">Base Acc</th>
                  <th className="py-2 pr-3">Mit Acc</th>
                  <th className="py-2 pr-3">Gap Red.</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(overview.audit_history || []).map((run: any) => (
                  <tr key={run.run_id}>
                    <td className="py-2 pr-3 font-mono text-navy-800">{run.run_id}</td>
                    <td className="py-2 pr-3 tabular-nums">{(run.baseline_accuracy * 100).toFixed(2)}%</td>
                    <td className="py-2 pr-3 tabular-nums">{(run.mitigated_accuracy * 100).toFixed(2)}%</td>
                    <td className="py-2 pr-3 tabular-nums text-emerald-700 font-medium">{run.fairness_improvement_pct.toFixed(1)}%</td>
                    <td className="py-2"><StatusBadge status={run.overall_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap gap-2 text-xs text-slate-500">
            <span className="px-2 py-1 bg-slate-100 rounded">NIST AI RMF 1.0</span>
            <span className="px-2 py-1 bg-slate-100 rounded">Fairlearn & SHAP</span>
            <span className="px-2 py-1 bg-slate-100 rounded">OECD AI Principles</span>
            <span className="px-2 py-1 bg-slate-100 rounded">SEBI BRSR Principle 6</span>
            <span className="px-2 py-1 bg-slate-100 rounded">India DPDPA 2023 Alignment</span>
          </div>
        </div>
      </div>
    </div>
  );
}

export function DatasetAuditPage({ dataset }: { dataset: any }) {
  if (!dataset) return null;
  const prep = dataset.preprocessing;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Dataset Audit"
        subtitle="15 Indore-region facilities across 12 reporting months (~400,000 synthetic operational records)"
        badge="Synthetic Data"
      />

      <Callout tone="warning" title="Synthetic Generation Transparency & Causal Limitation">
        This dataset is 100% synthetic. Sensitive demographic fields (<code>gender</code>, <code>age_group</code>, <code>region</code>,{' '}
        <code>preferred_language</code>) are NOT physical causes of facility electricity or fuel consumption; group patterns reflect
        documented regional infrastructure clustering and synthetic workforce distributions.
      </Callout>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Monthly Mean Energy Consumption (kWh) & High-Tier Rate (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dataset.monthly_summary}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="month_iso" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line yAxisId="left" type="monotone" dataKey="avg_energy_kwh" name="Avg Energy (kWh)" stroke="#047857" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line yAxisId="right" type="monotone" dataKey="high_rate_pct" name="High-Tier Rate (%)" stroke="#d97706" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Site-Wise Mean Energy (kWh) Across 15 Indore Facilities</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dataset.site_summary}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="site_id" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_energy_kwh" name="Mean kWh" fill="#047857" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Facility Portfolio Summary (15 Sites)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Site ID</th>
                <th className="py-2 pr-3">Facility Name</th>
                <th className="py-2 pr-3">Region</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Records</th>
                <th className="py-2 pr-3">Avg kWh</th>
                <th className="py-2 pr-3">High Tier %</th>
                <th className="py-2">Avg RE %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {dataset.site_summary.map((s: any) => (
                <tr key={s.site_id} className="hover:bg-slate-50">
                  <td className="py-2 pr-3 font-mono font-semibold text-navy-800">{s.site_id}</td>
                  <td className="py-2 pr-3">{s.site_name}</td>
                  <td className="py-2 pr-3">{s.region}</td>
                  <td className="py-2 pr-3">{s.facility_type}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.record_count.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.avg_energy_kwh.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{s.high_rate_pct}%</td>
                  <td className="py-2 tabular-nums text-teal-700 font-medium">{s.avg_re_share}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {Object.entries(dataset.demographic_distributions).map(([attr, counts]: [string, any]) => (
          <div key={attr} className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">{attr.replace('_', ' ')}</h4>
            <div className="space-y-1.5 text-xs">
              {Object.entries(counts).map(([k, v]: [string, any]) => (
                <div key={k} className="flex justify-between">
                  <span className="text-slate-700">{k}</span>
                  <span className="font-mono font-medium text-navy-900">{Number(v).toLocaleString()}</span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function DataQualityPage({ dataset }: { dataset: any }) {
  if (!dataset) return null;
  const prep = dataset.preprocessing;

  const defects = [
    { issue: 'Duplicates Removed', count: prep.duplicates_removed },
    { issue: 'Mixed MWh -> kWh', count: prep.mixed_mwh_converted_to_kwh },
    { issue: 'Outdated EF Normalized', count: prep.outdated_ef_normalized },
    { issue: 'Missing Diesel Imputed', count: prep.missing_diesel_imputed },
    { issue: 'Inconsistent Dates Fixed', count: prep.inconsistent_dates_standardized },
    { issue: 'Missing Water Imputed', count: prep.missing_water_imputed },
    { issue: 'PII Logs Anonymized', count: prep.pii_logs_anonymized },
    { issue: 'Outliers Capped (3xIQR)', count: prep.outliers_capped_electricity + prep.outliers_capped_water },
  ];

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Data Quality & Preprocessing Audit"
        subtitle="8-step deterministic data cleansing, unit standardization, and temporal split validation"
        badge={`Score: ${prep.post_cleaning_data_quality_score}/100`}
      />

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <MetricCard label="Raw Quality Score" value={`${prep.raw_data_quality_score}/100`} tone="amber" />
        <MetricCard label="Post-Cleaning Score" value={`${prep.post_cleaning_data_quality_score}/100`} tone="emerald" />
        <MetricCard label="Duplicates Removed" value={prep.duplicates_removed.toLocaleString()} tone="navy" />
        <MetricCard label="MWh -> kWh Converted" value={prep.mixed_mwh_converted_to_kwh.toLocaleString()} tone="teal" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Remediated Data-Quality Defects (Record Counts)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={defects} layout="vertical" margin={{ left: 30, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="issue" type="category" width={150} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#173229" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Automated Validation Gates</h3>
          <div className="space-y-2.5">
            {Object.entries(prep.validation_checks).map(([k, ok]: [string, any]) => (
              <div key={k} className="flex items-center justify-between p-2.5 rounded bg-slate-50 border border-slate-100">
                <span className="text-xs font-medium text-slate-700">{k.replace(/_/g, ' ').toUpperCase()}</span>
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle className="w-4 h-4" />
                  {ok ? 'VERIFIED' : 'FAILED'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Documented Preprocessing Decisions</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Step</th>
                <th className="py-2 pr-3">Stage</th>
                <th className="py-2">Audit Decision & Measured Impact</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {prep.preprocessing_decisions.map((d: any) => (
                <tr key={d.step}>
                  <td className="py-2.5 pr-3 font-mono font-semibold text-navy-900">0{d.step}</td>
                  <td className="py-2.5 pr-3 font-medium text-navy-800">{d.name}</td>
                  <td className="py-2.5 text-slate-600">{d.decision}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function ModelTrainingPage({
  perf,
  dataset,
  onPipelineReload,
}: {
  perf: any;
  dataset: any;
  onPipelineReload: () => Promise<void>;
}) {
  const thresholds = dataset?.preprocessing?.thresholds || { low_max_kwh: 2200, medium_max_kwh: 4200 };
  const [lowMax, setLowMax] = useState(thresholds.low_max_kwh);
  const [medMax, setMedMax] = useState(thresholds.medium_max_kwh);
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function handleRetrain() {
    setRunning(true);
    setMsg(null);
    setErr(null);
    try {
      const res = await apiPost('/pipeline/run', {
        low_max_kwh: Number(lowMax),
        medium_max_kwh: Number(medMax),
        regenerate_data: false,
      });
      await onPipelineReload();
      setMsg(`Audit pipeline completed (Run ID: ${res.overview.run_id}).`);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Model Training & Configuration"
        subtitle="Temporal split architecture, leakage-prevention guardrails, and configurable consumption thresholds"
        badge="No Target Leakage"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-navy-900 font-semibold text-sm">
            <Sliders className="w-4 h-4 text-teal-600" />
            Configurable Energy-Consumption Thresholds (kWh Equivalent)
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Low Max Threshold (kWh)</label>
              <input
                type="number"
                value={lowMax}
                onChange={(e) => setLowMax(Number(e.target.value))}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Medium Max Threshold (kWh)</label>
              <input
                type="number"
                value={medMax}
                onChange={(e) => setMedMax(Number(e.target.value))}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <p className="text-xs text-slate-500">
            High consumption tier applies strictly above {medMax.toLocaleString()} kWh. Re-running retrains all classifiers,
            regressor, SHAP, fairness, mitigation, red-team, and PDF artifacts. (Requires ML Engineering Lead or Auditor role.)
          </p>
          <button
            onClick={handleRetrain}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white text-sm font-medium"
          >
            <Play className="w-4 h-4" />
            {running ? 'Executing Full 400k Audit Pipeline...' : 'Re-Run Training & Full Audit Pipeline'}
          </button>
          {msg && <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 p-2.5 rounded">{msg}</div>}
          {err && <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 p-2.5 rounded flex items-center gap-1.5"><AlertCircle className="w-4 h-4" /> {err}</div>}
        </div>

        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-navy-900 font-semibold text-sm">
            <Activity className="w-4 h-4 text-teal-600" />
            Leakage Prevention & Temporal Validation
          </div>
          <div className="text-xs text-slate-600 space-y-2">
            <div><strong>Temporal Split:</strong> {perf?.leakage_guard?.temporal_split}</div>
            <div><strong>Train Rows:</strong> {perf?.train_size?.toLocaleString()} | <strong>Test Rows:</strong> {perf?.test_size?.toLocaleString()}</div>
            <div>
              <strong>Excluded Direct Target Columns:</strong>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                {(perf?.leakage_guard?.excluded_direct_target_columns || []).map((col: string) => (
                  <span key={col} className="px-2 py-0.5 bg-slate-100 border border-slate-200 rounded font-mono text-[11px]">{col}</span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function ModelPerformancePage({ perf }: { perf: any }) {
  if (!perf) return null;
  const prim = perf.primary_classifier;
  const reg = perf.regressor;

  const chartData = perf.classifiers.map((c: any) => ({
    name: c.model_name.replace(' Classifier (Baseline)', '').replace(' Classifier', ''),
    Accuracy: +(c.test.accuracy * 100).toFixed(2),
    F1: +(c.test.f1_weighted * 100).toFixed(2),
    ROC_AUC: +(c.test.roc_auc_ovr * 100).toFixed(2),
  }));

  const cm = prim.test.confusion_matrix;
  const labels = prim.test.class_labels;

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Model Performance & Reliability"
        subtitle="Classification benchmarks (Random Forest, Logistic Regression, Gradient Boosting) & continuous kWh Regression"
        badge={`Test Acc: ${(prim.test.accuracy * 100).toFixed(2)}%`}
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard label="RF Test Accuracy" value={`${(prim.test.accuracy * 100).toFixed(2)}%`} subtext={`Train: ${(prim.train.accuracy * 100).toFixed(2)}%`} tone="navy" />
        <MetricCard label="RF Weighted F1" value={prim.test.f1_weighted.toFixed(4)} subtext={`ROC-AUC (OvR): ${prim.test.roc_auc_ovr.toFixed(4)}`} tone="teal" />
        <MetricCard label="Regressor RMSE (Test)" value={`${reg.test.rmse_kwh.toFixed(1)} kWh`} subtext={`MAE: ${reg.test.mae_kwh.toFixed(1)} kWh`} tone="navy" />
        <MetricCard label="Regressor R² Score" value={reg.test.r2.toFixed(4)} subtext={`Train R²: ${reg.train.r2.toFixed(4)}`} tone="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Classifier Test Comparison (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis domain={[50, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Accuracy" fill="#173229" radius={[4, 4, 0, 0]} />
                <Bar dataKey="F1" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ROC_AUC" name="ROC-AUC" fill="#d97706" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Baseline Random Forest Confusion Matrix (Test Split)</h3>
          <div className="overflow-x-auto mt-4">
            <table className="w-full text-center text-xs border border-slate-200">
              <thead>
                <tr className="bg-navy-900 text-white">
                  <th className="p-2.5 text-left">Actual \ Predicted</th>
                  {labels.map((l: string) => <th key={l} className="p-2.5">{l}</th>)}
                </tr>
              </thead>
              <tbody>
                {cm.map((row: number[], rIdx: number) => (
                  <tr key={labels[rIdx]} className="border-t border-slate-200">
                    <td className="p-2.5 text-left font-semibold bg-slate-50">{labels[rIdx]}</td>
                    {row.map((val: number, cIdx: number) => (
                      <td
                        key={cIdx}
                        className={`p-3 font-mono tabular-nums ${rIdx === cIdx ? 'bg-teal-50 text-teal-800 font-bold' : 'text-slate-600'}`}
                      >
                        {val.toLocaleString()}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Detailed Train vs. Test Evaluation Table</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Model</th>
                <th className="py-2 pr-3">Train Acc</th>
                <th className="py-2 pr-3">Test Acc</th>
                <th className="py-2 pr-3">Test Precision</th>
                <th className="py-2 pr-3">Test Recall</th>
                <th className="py-2 pr-3">Test F1</th>
                <th className="py-2">Test ROC-AUC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {perf.classifiers.map((c: any) => (
                <tr key={c.model_name}>
                  <td className="py-2.5 pr-3 font-medium text-navy-900">{c.model_name}</td>
                  <td className="py-2.5 pr-3 tabular-nums">{(c.train.accuracy * 100).toFixed(2)}%</td>
                  <td className="py-2.5 pr-3 tabular-nums font-semibold">{(c.test.accuracy * 100).toFixed(2)}%</td>
                  <td className="py-2.5 pr-3 tabular-nums">{c.test.precision_weighted.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 tabular-nums">{c.test.recall_weighted.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 tabular-nums">{c.test.f1_weighted.toFixed(4)}</td>
                  <td className="py-2.5 tabular-nums">{c.test.roc_auc_ovr.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
