import React, { useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, LineChart, Line, ScatterChart, Scatter, Cell,
} from 'recharts';
import { Sparkles, CheckCircle2, AlertTriangle } from 'lucide-react';
import { apiPost, downloadUrl } from '../api/client';
import { Callout, MetricCard, SectionHeader, StatusBadge } from '../components/UI';

export function FairnessAuditPage({ fairness }: { fairness: any }) {
  const [selectedAttr, setSelectedAttr] = useState('region');
  const [dpThreshold, setDpThreshold] = useState(0.08);
  const [eoThreshold, setEoThreshold] = useState(0.08);

  if (!fairness) return null;
  const attrs = Object.keys(fairness.attributes || {});
  const attrData = fairness.attributes[selectedAttr];
  const calEntries = Object.entries(attrData?.calibration_curves || {}) as [string, any[]][];

  const primaryAttrSummaries = ['gender', 'age_group', 'region', 'preferred_language'].map((a) => ({
    attribute: a,
    ...fairness.attributes[a].summary,
  }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Fairness & Bias Audit"
        subtitle="Demographic Parity, Equal Opportunity, Calibration Curves, Brier Scores, and Intersectional Analysis"
        badge={`Max Gap: ${fairness.largest_fairness_gap.toFixed(4)}`}
      />

      <Callout tone="info" title="Fairness Objective Trade-Offs & Downstream Decision Distinction">
        <p className="mb-1">{fairness.fairness_tradeoff_guidance.impossibility_note}</p>
        <p>{fairness.fairness_tradeoff_guidance.predictive_vs_decision_fairness}</p>
      </Callout>

      <div className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-slate-600 uppercase">Attribute Slice:</span>
          {attrs.map((a) => (
            <button
              key={a}
              onClick={() => setSelectedAttr(a)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                selectedAttr === a ? 'bg-navy-800 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {a.replace(/_x_/g, ' x ').replace(/_/g, ' ')}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-4 text-xs">
          <label className="flex items-center gap-1.5">
            DP Threshold:
            <input type="number" step="0.01" value={dpThreshold} onChange={(e) => setDpThreshold(Number(e.target.value))} className="w-16 border border-slate-300 rounded px-1.5 py-1" />
          </label>
          <label className="flex items-center gap-1.5">
            EO Threshold:
            <input type="number" step="0.01" value={eoThreshold} onChange={(e) => setEoThreshold(Number(e.target.value))} className="w-16 border border-slate-300 rounded px-1.5 py-1" />
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <MetricCard
          label="Demographic Parity Diff"
          value={attrData.summary.demographic_parity_difference.toFixed(4)}
          subtext={`Ratio: ${attrData.summary.demographic_parity_ratio.toFixed(4)}`}
          tone={attrData.summary.demographic_parity_difference > dpThreshold ? 'red' : 'emerald'}
        />
        <MetricCard
          label="Equal Opportunity Diff"
          value={attrData.summary.equal_opportunity_difference.toFixed(4)}
          subtext={`Threshold <= ${eoThreshold}`}
          tone={attrData.summary.equal_opportunity_difference > eoThreshold ? 'red' : 'emerald'}
        />
        <MetricCard
          label="Equalized Odds Diff"
          value={attrData.summary.equalized_odds_difference.toFixed(4)}
          subtext="Max(TPR diff, FPR diff)"
          tone="navy"
        />
        <MetricCard
          label="Max Group Brier Score"
          value={attrData.summary.max_brier_score.toFixed(4)}
          subtext={`Brier Gap: ${attrData.summary.brier_score_gap.toFixed(4)}`}
          tone="teal"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Group Selection Rate vs. True Positive Rate (TPR)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={attrData.groups}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="group" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="selection_rate" name="Selection Rate" fill="#173229" radius={[4, 4, 0, 0]} />
                <Bar dataKey="tpr" name="TPR (Recall)" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="fpr" name="FPR" fill="#d97706" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Calibration Curves by Group (Predicted vs Observed)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis type="number" dataKey="predicted_prob" domain={[0, 1]} name="Predicted Prob" tick={{ fontSize: 11 }} />
                <YAxis type="number" domain={[0, 1]} name="Observed Rate" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                {calEntries.slice(0, 5).map(([grp, pts], i) => {
                  const palette = ['#047857', '#d97706', '#4f46e5', '#0f766e', '#e11d48'];
                  return (
                    <Line
                      key={grp}
                      data={pts}
                      dataKey="observed_rate"
                      name={grp}
                      stroke={palette[i % palette.length]}
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                  );
                })}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Fairness Heatmap Across Primary Attributes</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Attribute</th>
                <th className="py-2 pr-3">DP Difference</th>
                <th className="py-2 pr-3">DP Ratio</th>
                <th className="py-2 pr-3">Equal Opportunity Diff</th>
                <th className="py-2 pr-3">Equalized Odds Diff</th>
                <th className="py-2">Disparity Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {primaryAttrSummaries.map((row) => {
                const flagged = row.demographic_parity_difference > dpThreshold || row.equal_opportunity_difference > eoThreshold;
                return (
                  <tr key={row.attribute}>
                    <td className="py-2.5 pr-3 font-medium text-navy-900">{row.attribute}</td>
                    <td className={`py-2.5 pr-3 font-mono ${row.demographic_parity_difference > dpThreshold ? 'bg-rose-50 text-rose-700 font-semibold' : 'bg-emerald-50 text-emerald-700'}`}>
                      {row.demographic_parity_difference.toFixed(4)}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{row.demographic_parity_ratio.toFixed(4)}</td>
                    <td className={`py-2.5 pr-3 font-mono ${row.equal_opportunity_difference > eoThreshold ? 'bg-amber-50 text-amber-800 font-semibold' : 'bg-emerald-50 text-emerald-700'}`}>
                      {row.equal_opportunity_difference.toFixed(4)}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{row.equalized_odds_difference.toFixed(4)}</td>
                    <td className="py-2.5"><StatusBadge status={flagged ? 'High Disparity' : 'Within Threshold'} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Detailed Group Metrics ({selectedAttr})</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Group</th>
                <th className="py-2 pr-3">N</th>
                <th className="py-2 pr-3">Selection Rate</th>
                <th className="py-2 pr-3">TPR</th>
                <th className="py-2 pr-3">FPR</th>
                <th className="py-2 pr-3">FNR</th>
                <th className="py-2 pr-3">Precision</th>
                <th className="py-2 pr-3">Recall</th>
                <th className="py-2">Brier Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {attrData.groups.map((g: any) => (
                <tr key={g.group}>
                  <td className="py-2 pr-3 font-medium text-navy-900">{g.group}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.sample_size.toLocaleString()}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.selection_rate.toFixed(4)}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.tpr.toFixed(4)}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.fpr.toFixed(4)}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.fnr.toFixed(4)}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.precision.toFixed(4)}</td>
                  <td className="py-2 pr-3 tabular-nums">{g.recall.toFixed(4)}</td>
                  <td className="py-2 tabular-nums">{g.brier_score?.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function ExplainableAIPage({
  xai,
  onNavigate,
}: {
  xai: any;
  onNavigate: (tab: string) => void;
}) {
  const [selectedSite, setSelectedSite] = useState('IND-05');
  const [depFeature, setDepFeature] = useState('operational_hours');
  if (!xai) return null;

  const siteIds = Object.keys(xai.local_explanations || {}).sort();
  const local = xai.local_explanations[selectedSite] || xai.local_explanations[siteIds[0]];
  const depKeys = Object.keys(xai.dependence_data || {});
  const depPoints = xai.dependence_data?.[depFeature] || [];

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Explainable AI (SHAP) & Proxy Investigation"
        subtitle="Global & local SHAP attributions, feature dependence, and 3-way sensitive/proxy ablation analysis"
        badge="TreeExplainer"
        action={
          <button
            onClick={() => onNavigate('understand')}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold shadow-sm transition-colors"
          >
            <Sparkles className="w-4 h-4 text-amber-300" />
            Open Plain-Language Decision Explorer
          </button>
        }
      />

      <Callout tone="warning" title="Proxy-Variable Audit Finding">
        {xai.proxy_investigation.key_finding}
      </Callout>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">Global SHAP Feature Importance (High-Consumption Class)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={xai.global_feature_importance.slice(0, 12)} layout="vertical" margin={{ left: 30, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="base_feature" type="category" width={160} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="mean_abs_shap" name="Mean |SHAP|" radius={[0, 5, 5, 0]}>
                  {xai.global_feature_importance.slice(0, 12).map((entry: any, idx: number) => (
                    <Cell key={idx} fill={entry.is_sensitive_or_proxy ? '#d97706' : '#047857'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="text-[11px] text-stone-500 mt-2">Emerald = Operational features | Solar Amber = Sensitive / Proxy attributes</div>
        </div>

        <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy-900">SHAP Dependence Plot</h3>
            <select
              value={depFeature}
              onChange={(e) => setDepFeature(e.target.value)}
              className="text-xs border border-stone-300 rounded-md px-2 py-1"
            >
              {depKeys.map((k) => <option key={k} value={k}>{k}</option>)}
            </select>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis type="number" dataKey="feature_value" name={depFeature} tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey="shap_value" name="SHAP Value" tick={{ fontSize: 11 }} />
                <Tooltip cursor={{ strokeDasharray: '3 3' }} />
                <Scatter data={depPoints} fill="#059669" fillOpacity={0.7} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-navy-900 mb-3">3-Way Feature Ablation Comparison</h3>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-2">Model Variant</th>
                <th className="py-2 pr-2">Features</th>
                <th className="py-2 pr-2">Test Acc</th>
                <th className="py-2 pr-2">Region Gap</th>
                <th className="py-2">Lang Gap</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {xai.proxy_investigation.ablation_comparison.map((a: any) => (
                <tr key={a.variant}>
                  <td className="py-2.5 pr-2 font-medium text-navy-900">{a.variant}</td>
                  <td className="py-2.5 pr-2 tabular-nums">{a.feature_count}</td>
                  <td className="py-2.5 pr-2 tabular-nums">{(a.test_accuracy * 100).toFixed(2)}%</td>
                  <td className="py-2.5 pr-2 font-mono">{a.region_selection_rate_gap.toFixed(4)}</td>
                  <td className="py-2.5 font-mono">{a.language_selection_rate_gap.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy-900">Local SHAP Drivers (Site Waterfall Breakdown)</h3>
            <select
              value={selectedSite}
              onChange={(e) => setSelectedSite(e.target.value)}
              className="text-xs border border-slate-300 rounded px-2 py-1"
            >
              {siteIds.map((id) => <option key={id} value={id}>{id}</option>)}
            </select>
          </div>
          {local && (
            <div className="space-y-2">
              <div className="text-xs text-slate-600 mb-2">
                <strong>{local.site_name}</strong> ({local.month}) — Predicted: <StatusBadge status={local.predicted_category} />
              </div>
              {local.top_contributions.slice(0, 7).map((c: any) => (
                <div key={c.feature} className="flex items-center justify-between text-xs py-1 border-b border-slate-100">
                  <span className="font-mono text-slate-700">{c.feature}</span>
                  <span className={`font-mono font-semibold ${c.shap_value >= 0 ? 'text-rose-700' : 'text-emerald-700'}`}>
                    {c.shap_value >= 0 ? '+' : ''}{c.shap_value.toFixed(4)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
          <h4 className="text-xs font-semibold text-navy-900 uppercase mb-2">Rendered SHAP Beeswarm Plot</h4>
          <img src={downloadUrl('shap_summary_beeswarm.png')} alt="SHAP Beeswarm" className="w-full rounded border border-slate-100" />
        </div>
        <div className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
          <h4 className="text-xs font-semibold text-navy-900 uppercase mb-2">Rendered Local Waterfall Plot (IND-05)</h4>
          <img src={downloadUrl('shap_local_waterfall_ind05.png')} alt="SHAP Waterfall" className="w-full rounded border border-slate-100" />
        </div>
      </div>
    </div>
  );
}

export function UnderstandDecisionPage({ xai }: { xai: any }) {
  const siteIds = Object.keys(xai?.local_explanations || {}).sort();
  const [selectedSite, setSelectedSite] = useState(siteIds[0] || 'IND-05');
  const [customHours, setCustomHours] = useState(560);
  const [customUtil, setCustomUtil] = useState(0.84);
  const [customPrevKwh, setCustomPrevKwh] = useState(4450);
  const [customFuel, setCustomFuel] = useState(65);
  const [customRe, setCustomRe] = useState(28);
  const [liveResult, setLiveResult] = useState<any>(null);

  const siteLocal = xai?.local_explanations?.[selectedSite];

  async function runCustomExplain(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiPost('/predict/explain', {
      site_name: 'Custom Indore Simulation Site',
      facility_type: 'Industrial Substation',
      operational_hours: Number(customHours),
      equipment_utilization: Number(customUtil),
      production_volume: 1450,
      water_consumption: 340,
      renewable_energy_contribution: Number(customRe),
      month_num: 10,
      prev_month_site_avg_kwh: Number(customPrevKwh),
      prev_month_site_fuel_l: Number(customFuel),
      prev_month_site_elec_kwh: Number(customPrevKwh) * 0.85,
    });
    setLiveResult(res);
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Understand Your AI Decision"
        subtitle="Plain-language explanation interface for site operators and compliance reviewers"
        badge="Human-in-the-Loop"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-navy-900">1. Inspect Sample Facility Decision</h3>
            <select
              value={selectedSite}
              onChange={(e) => setSelectedSite(e.target.value)}
              className="text-xs border border-slate-300 rounded-md px-3 py-1.5"
            >
              {siteIds.map((id) => (
                <option key={id} value={id}>
                  {id} — {xai.local_explanations[id].site_name}
                </option>
              ))}
            </select>
          </div>

          {siteLocal && (
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-navy-900">{siteLocal.plain_language.headline}</span>
                <StatusBadge status={siteLocal.predicted_category} />
              </div>
              {siteLocal.plain_language.paragraphs.map((p: string, idx: number) => (
                <p key={idx} className="text-sm text-slate-700 leading-relaxed">{p}</p>
              ))}
              <div className="pt-3 border-t border-slate-200 grid grid-cols-3 gap-2 text-xs text-slate-600">
                <div><strong>Hours:</strong> {siteLocal.operational_snapshot.operational_hours} hrs</div>
                <div><strong>Utilization:</strong> {(siteLocal.operational_snapshot.equipment_utilization * 100).toFixed(1)}%</div>
                <div><strong>RE Share:</strong> {siteLocal.operational_snapshot.renewable_energy_contribution}%</div>
              </div>
            </div>
          )}
        </div>

        <div className="bg-white rounded-lg border border-slate-200 p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-semibold text-navy-900">2. Interactive What-If Decision Simulator (Mitigated Model)</h3>
          <form onSubmit={runCustomExplain} className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-600 mb-1">Operational Hours (0–744)</label>
              <input type="number" value={customHours} onChange={(e) => setCustomHours(Number(e.target.value))} className="w-full border border-slate-300 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block font-medium text-slate-600 mb-1">Equipment Utilization (0–1)</label>
              <input type="number" step="0.01" value={customUtil} onChange={(e) => setCustomUtil(Number(e.target.value))} className="w-full border border-slate-300 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block font-medium text-slate-600 mb-1">Prior Month Avg (kWh)</label>
              <input type="number" value={customPrevKwh} onChange={(e) => setCustomPrevKwh(Number(e.target.value))} className="w-full border border-slate-300 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block font-medium text-slate-600 mb-1">Prior Fuel Usage (L)</label>
              <input type="number" value={customFuel} onChange={(e) => setCustomFuel(Number(e.target.value))} className="w-full border border-slate-300 rounded px-2.5 py-1.5" />
            </div>
            <div className="col-span-2">
              <label className="block font-medium text-slate-600 mb-1">Renewable Energy Share (%)</label>
              <input type="number" value={customRe} onChange={(e) => setCustomRe(Number(e.target.value))} className="w-full border border-slate-300 rounded px-2.5 py-1.5" />
            </div>
            <button type="submit" className="col-span-2 py-2 rounded-lg bg-navy-800 hover:bg-navy-900 text-white font-medium text-sm">
              Generate Live Plain-Language Explanation
            </button>
          </form>

          {liveResult && (
            <div className="rounded-lg bg-teal-50/70 border border-teal-200 p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-navy-900">{liveResult.plain_language.headline}</span>
                <StatusBadge status={liveResult.predicted_category} />
              </div>
              {liveResult.plain_language.paragraphs.map((p: string, idx: number) => (
                <p key={idx} className="text-xs text-slate-700 leading-relaxed">{p}</p>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function BiasMitigationPage({ mitigation }: { mitigation: any }) {
  if (!mitigation) return null;
  const rec = mitigation.recommended_strategy;

  const chartData = mitigation.strategies.map((s: any) => ({
    name: s.strategy_name.split(' (')[0],
    BaselineGap: s.baseline_largest_gap,
    MitigatedGap: s.mitigated_largest_gap,
    GapReductionPct: s.fairness_gap_reduction_pct,
  }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Bias Mitigation & Trade-Off Evaluation"
        subtitle="Before-and-after comparison across Feature Removal, Sample Reweighting, and Fairlearn ThresholdOptimizer"
        badge={rec.overall_criteria_met ? 'Criteria Met' : 'Partial Criteria'}
      />

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <MetricCard label="Recommended Strategy" value={rec.strategy_name.split(' (')[0]} subtext={rec.overall_criteria_met ? 'Meets >=30% gap & <3% acc loss' : 'Best available trade-off'} tone="teal" />
        <MetricCard label="Fairness Gap Reduction" value={`${rec.fairness_gap_reduction_pct.toFixed(1)}%`} subtext={`${rec.baseline_largest_gap.toFixed(4)} -> ${rec.mitigated_largest_gap.toFixed(4)}`} tone="emerald" />
        <MetricCard label="Accuracy Change" value={`${rec.accuracy_change_pct >= 0 ? '+' : ''}${rec.accuracy_change_pct.toFixed(2)}%`} subtext={`Target loss < ${mitigation.criteria.max_accuracy_loss_pct}%`} tone="navy" />
        <MetricCard label="Mitigated F1 Score" value={rec.mitigated_f1.toFixed(4)} subtext="Same temporal test set" tone="teal" />
      </div>

      <div className="bg-white rounded-xl border border-stone-200/90 p-5 shadow-[0_1px_3px_rgba(11,22,18,0.05)]">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Largest Fairness Gap: Baseline vs. Mitigated Strategies</h3>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="BaselineGap" name="Baseline Largest Gap" fill="#9ca3af" radius={[4, 4, 0, 0]} />
              <Bar dataKey="MitigatedGap" name="Post-Mitigation Largest Gap" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-navy-900 mb-3">Before-and-After Mitigation Comparison Matrix</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                <th className="py-2 pr-3">Strategy</th>
                <th className="py-2 pr-3">Base Acc</th>
                <th className="py-2 pr-3">Mit Acc</th>
                <th className="py-2 pr-3">Acc Delta</th>
                <th className="py-2 pr-3">Base Gap</th>
                <th className="py-2 pr-3">Mit Gap</th>
                <th className="py-2 pr-3">Reduction</th>
                <th className="py-2">Criteria Check</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {mitigation.strategies.map((s: any) => (
                <tr key={s.strategy_key}>
                  <td className="py-2.5 pr-3 font-medium text-navy-900">
                    {s.strategy_name}
                    <div className="text-[11px] text-slate-500 font-normal mt-0.5">{s.tradeoff_note}</div>
                  </td>
                  <td className="py-2.5 pr-3 tabular-nums">{(s.baseline_accuracy * 100).toFixed(2)}%</td>
                  <td className="py-2.5 pr-3 tabular-nums">{(s.mitigated_accuracy * 100).toFixed(2)}%</td>
                  <td className="py-2.5 pr-3 tabular-nums">{s.accuracy_change_pct >= 0 ? '+' : ''}{s.accuracy_change_pct.toFixed(2)}%</td>
                  <td className="py-2.5 pr-3 font-mono">{s.baseline_largest_gap.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 font-mono font-semibold text-teal-700">{s.mitigated_largest_gap.toFixed(4)}</td>
                  <td className="py-2.5 pr-3 font-mono">{s.fairness_gap_reduction_pct.toFixed(1)}%</td>
                  <td className="py-2.5">
                    {s.overall_criteria_met ? (
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold"><CheckCircle2 className="w-4 h-4" /> PASS</span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-amber-700 font-semibold"><AlertTriangle className="w-4 h-4" /> PARTIAL</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
