import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity, AlertTriangle, BarChart3, BookOpen, CheckSquare, Database, FileCheck,
  FileText, FolderDown, Layers, Lock, Scale, Shield, Sliders, Sparkles, UserCheck,
} from 'lucide-react';
import { apiGet, setCurrentRole } from './api/client';
import { ErrorBanner } from './components/UI';
import {
  DatasetAuditPage, DataQualityPage, ModelPerformancePage, ModelTrainingPage, OverviewPage,
} from './pages/AuditPagesPart1';
import {
  BiasMitigationPage, ExplainableAIPage, FairnessAuditPage, UnderstandDecisionPage,
} from './pages/AuditPagesPart2';
import {
  AuditReportsPage, BrsrCompliancePage, ModelCardPage, PrivacyAssessmentPage, RedTeamPage, RiskRegisterPage,
} from './pages/AuditPagesPart3';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: BarChart3 },
  { id: 'dataset', label: 'Dataset Audit', icon: Database },
  { id: 'quality', label: 'Data Quality', icon: CheckSquare },
  { id: 'training', label: 'Model Training', icon: Sliders },
  { id: 'performance', label: 'Model Performance', icon: Activity },
  { id: 'fairness', label: 'Fairness Audit', icon: Scale },
  { id: 'explainability', label: 'Explainable AI', icon: Layers },
  { id: 'understand', label: 'Understand Your AI Decision', icon: Sparkles },
  { id: 'mitigation', label: 'Bias Mitigation', icon: UserCheck },
  { id: 'privacy', label: 'Privacy Assessment', icon: Lock },
  { id: 'brsr', label: 'BRSR Compliance', icon: FileCheck },
  { id: 'redteam', label: 'Red-Team Testing', icon: Shield },
  { id: 'risks', label: 'Risk Register', icon: AlertTriangle },
  { id: 'modelcard', label: 'Model Card', icon: BookOpen },
  { id: 'reports', label: 'Audit Reports', icon: FolderDown },
];

const ROLE_OPTIONS = [
  { value: 'auditor', label: 'Responsible AI Auditor' },
  { value: 'ml_engineer', label: 'ML Engineering Lead' },
  { value: 'dpo', label: 'Data Protection Officer' },
  { value: 'compliance', label: 'Compliance Manager' },
  { value: 'site_viewer', label: 'Site Operations Viewer (Restricted)' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [role, setRole] = useState('auditor');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [data, setData] = useState<Record<string, any>>({});

  const loadTabData = useCallback(async (tab: string) => {
    setError(null);
    try {
      if (tab === 'overview') {
        const res = await apiGet('/overview');
        setData((d) => ({ ...d, overview: res }));
      } else if (tab === 'dataset' || tab === 'quality') {
        const res = await apiGet('/dataset');
        setData((d) => ({ ...d, dataset: res }));
      } else if (tab === 'training') {
        const [perf, ds] = await Promise.all([apiGet('/models/performance'), apiGet('/dataset')]);
        setData((d) => ({ ...d, perf, dataset: ds }));
      } else if (tab === 'performance') {
        const res = await apiGet('/models/performance');
        setData((d) => ({ ...d, perf: res }));
      } else if (tab === 'fairness') {
        const res = await apiGet('/fairness');
        setData((d) => ({ ...d, fairness: res }));
      } else if (tab === 'explainability' || tab === 'understand') {
        const res = await apiGet('/explainability');
        setData((d) => ({ ...d, xai: res }));
      } else if (tab === 'mitigation') {
        const res = await apiGet('/mitigation');
        setData((d) => ({ ...d, mitigation: res }));
      } else if (tab === 'privacy') {
        const res = await apiGet('/privacy');
        setData((d) => ({ ...d, privacy: res }));
      } else if (tab === 'brsr') {
        const res = await apiGet('/brsr');
        setData((d) => ({ ...d, brsr: res }));
      } else if (tab === 'redteam') {
        const res = await apiGet('/red-team');
        setData((d) => ({ ...d, redTeam: res }));
      } else if (tab === 'risks') {
        const res = await apiGet('/risk-register');
        setData((d) => ({ ...d, riskRegister: res }));
      } else if (tab === 'modelcard') {
        const res = await apiGet('/model-card');
        setData((d) => ({ ...d, modelCard: res }));
      } else if (tab === 'reports') {
        const res = await apiGet('/reports/list');
        setData((d) => ({ ...d, reports: res }));
      }
    } catch (e: any) {
      setError(e.message || 'Failed to load audit data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    loadTabData(activeTab);
  }, [activeTab, role, loadTabData]);

  function handleRoleChange(newRole: string) {
    setCurrentRole(newRole);
    setRole(newRole);
  }

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="w-64 bg-navy-950 text-slate-200 flex flex-col shrink-0 border-r border-navy-800">
        <div className="p-5 border-b border-navy-800">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-teal-600 flex items-center justify-center text-white font-bold text-sm">
              MG
            </div>
            <div>
              <div className="text-sm font-semibold text-white leading-tight">Malwa GreenGrid</div>
              <div className="text-[11px] text-teal-300">Responsible AI Audit</div>
            </div>
          </div>
          <div className="mt-2.5 text-[11px] text-slate-400">Indore, Madhya Pradesh, India</div>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors text-left ${
                  active
                    ? 'bg-teal-600/20 text-teal-300 border border-teal-500/30'
                    : 'text-slate-300 hover:bg-navy-900 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-navy-800 text-[11px] text-slate-400">
          <div>Platform v1.2.0 • Local SQLite</div>
          <div className="mt-0.5 text-slate-500">Zero external AI APIs</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <FileText className="w-4 h-4 text-teal-600" />
            <span>Independent Pre-Deployment Audit Console • Renewable Energy Consumption Prediction</span>
          </div>
          <div className="flex items-center gap-2.5 text-xs">
            <span className="text-slate-500 font-medium">Active RBAC Role:</span>
            <select
              value={role}
              onChange={(e) => handleRoleChange(e.target.value)}
              className="border border-slate-300 rounded-md px-2.5 py-1.5 text-xs font-medium text-navy-900 bg-white"
            >
              {ROLE_OPTIONS.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </select>
          </div>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
          {error && <div className="mb-6"><ErrorBanner message={error} /></div>}
          {loading ? (
            <div className="py-16 text-center text-sm text-slate-500">Loading live audit telemetry...</div>
          ) : (
            <>
              {activeTab === 'overview' && <OverviewPage overview={data.overview} onNavigate={setActiveTab} />}
              {activeTab === 'dataset' && <DatasetAuditPage dataset={data.dataset} />}
              {activeTab === 'quality' && <DataQualityPage dataset={data.dataset} />}
              {activeTab === 'training' && (
                <ModelTrainingPage
                  perf={data.perf}
                  dataset={data.dataset}
                  onPipelineReload={() => loadTabData('training')}
                />
              )}
              {activeTab === 'performance' && <ModelPerformancePage perf={data.perf} />}
              {activeTab === 'fairness' && <FairnessAuditPage fairness={data.fairness} />}
              {activeTab === 'explainability' && <ExplainableAIPage xai={data.xai} onNavigate={setActiveTab} />}
              {activeTab === 'understand' && <UnderstandDecisionPage xai={data.xai} />}
              {activeTab === 'mitigation' && <BiasMitigationPage mitigation={data.mitigation} />}
              {activeTab === 'privacy' && <PrivacyAssessmentPage privacy={data.privacy} />}
              {activeTab === 'brsr' && <BrsrCompliancePage brsr={data.brsr} />}
              {activeTab === 'redteam' && <RedTeamPage redTeam={data.redTeam} onReload={() => loadTabData('redteam')} />}
              {activeTab === 'risks' && <RiskRegisterPage riskRegister={data.riskRegister} onReload={() => loadTabData('risks')} />}
              {activeTab === 'modelcard' && <ModelCardPage modelCard={data.modelCard} />}
              {activeTab === 'reports' && <AuditReportsPage reports={data.reports} />}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
