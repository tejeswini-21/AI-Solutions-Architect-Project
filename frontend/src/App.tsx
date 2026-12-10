import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity, AlertTriangle, BarChart3, BookOpen, CheckSquare, Database, FileCheck,
  FolderDown, Layers, Lock, Menu, Scale, Shield, Sliders, Sparkles, UserCheck, X,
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

const NAV_GROUPS = [
  {
    group: 'Executive & Data',
    items: [
      { id: 'overview', label: 'Overview', icon: BarChart3 },
      { id: 'dataset', label: 'Dataset Audit', icon: Database },
      { id: 'quality', label: 'Data Quality', icon: CheckSquare },
    ],
  },
  {
    group: 'Modeling & Fairness',
    items: [
      { id: 'training', label: 'Model Training', icon: Sliders },
      { id: 'performance', label: 'Model Performance', icon: Activity },
      { id: 'fairness', label: 'Fairness Audit', icon: Scale },
      { id: 'explainability', label: 'Explainable AI', icon: Layers },
      { id: 'understand', label: 'Understand Your AI Decision', icon: Sparkles },
      { id: 'mitigation', label: 'Bias Mitigation', icon: UserCheck },
    ],
  },
  {
    group: 'Governance & Security',
    items: [
      { id: 'privacy', label: 'Privacy Assessment', icon: Lock },
      { id: 'brsr', label: 'BRSR Compliance', icon: FileCheck },
      { id: 'redteam', label: 'Red-Team Testing', icon: Shield },
      { id: 'risks', label: 'Risk Register', icon: AlertTriangle },
    ],
  },
  {
    group: 'Documentation',
    items: [
      { id: 'modelcard', label: 'Model Card', icon: BookOpen },
      { id: 'reports', label: 'Audit Reports', icon: FolderDown },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

const ROLE_OPTIONS = [
  { value: 'auditor', label: 'Responsible AI Auditor' },
  { value: 'ml_engineer', label: 'ML Engineering Lead' },
  { value: 'dpo', label: 'Data Protection Officer' },
  { value: 'compliance', label: 'Compliance Manager' },
  { value: 'site_viewer', label: 'Site Operations Viewer (Restricted)' },
];

function BrandMark() {
  return (
    <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500 via-emerald-600 to-teal-700 flex items-center justify-center shadow-md shadow-emerald-950/40 ring-1 ring-emerald-300/30 shrink-0">
      <svg viewBox="0 0 24 24" className="w-5 h-5 text-white" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2L4 6v6c0 5.25 3.4 9.95 8 11 4.6-1.05 8-5.75 8-11V6l-8-4z" />
        <path d="M9 12l2 2 4-4" stroke="#fde68a" strokeWidth="2.2" />
      </svg>
    </div>
  );
}

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [role, setRole] = useState('auditor');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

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

  function selectTab(id: string) {
    setActiveTab(id);
    setMobileNavOpen(false);
  }

  const activeLabel = ALL_ITEMS.find((i) => i.id === activeTab)?.label || 'Overview';

  const sidebarContent = (
    <>
      <div className="p-5 border-b border-emerald-900/50 bg-gradient-to-b from-navy-900 to-navy-950">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <BrandMark />
            <div>
              <div className="text-sm font-bold text-white tracking-tight leading-tight">
                VeritasGrid <span className="text-amber-400">AI</span>
              </div>
              <div className="text-[11px] font-medium text-emerald-300/90">Malwa GreenGrid Audit</div>
            </div>
          </div>
          <button
            onClick={() => setMobileNavOpen(false)}
            className="lg:hidden p-1 rounded text-stone-400 hover:text-white"
            aria-label="Close navigation"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="mt-3 flex items-center gap-1.5 text-[11px] text-stone-400">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Indore, Madhya Pradesh · Local</span>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto sidebar-scroll py-3 px-3 space-y-4">
        {NAV_GROUPS.map((grp) => (
          <div key={grp.group}>
            <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-emerald-400/60">
              {grp.group}
            </div>
            <div className="space-y-0.5">
              {grp.items.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => selectTab(item.id)}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all text-left ${
                      active
                        ? 'bg-gradient-to-r from-emerald-600/25 to-emerald-500/10 text-emerald-200 border border-emerald-500/35 shadow-sm'
                        : 'text-stone-300 hover:bg-navy-800/80 hover:text-white border border-transparent'
                    }`}
                  >
                    <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-amber-300' : 'text-stone-400'}`} />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-emerald-900/50 bg-navy-950/90 text-[11px] text-stone-400 space-y-1">
        <div className="flex items-center justify-between">
          <span className="font-medium text-stone-300">VeritasGrid v2.0</span>
          <span className="px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-800/60 text-[10px]">
            SQLite
          </span>
        </div>
        <div className="text-stone-500">Offline Sovereign Audit Engine</div>
      </div>
    </>
  );

  return (
    <div className="min-h-screen flex bg-[#f4f7f5] text-stone-900">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex w-64 bg-navy-950 text-stone-200 flex-col shrink-0 border-r border-emerald-950">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileNavOpen(false)} />
          <aside className="relative w-64 bg-navy-950 text-stone-200 flex flex-col z-10 h-full">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 bg-white/95 backdrop-blur border-b border-emerald-950/10 px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3 shadow-2xs">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-stone-200 text-stone-700 hover:bg-stone-100"
              aria-label="Open navigation"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 text-xs">
              <span className="hidden sm:inline font-semibold text-emerald-700">VeritasGrid AI</span>
              <span className="hidden sm:inline text-stone-300">/</span>
              <span className="font-semibold text-navy-900">{activeLabel}</span>
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <button
              onClick={() => selectTab('understand')}
              className="hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200/80 font-semibold transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-600" />
              Decision Explainer
            </button>
            <div className="flex items-center gap-2">
              <span className="hidden sm:inline text-stone-500 font-medium">RBAC Role:</span>
              <select
                value={role}
                onChange={(e) => handleRoleChange(e.target.value)}
                className="border border-stone-300 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-navy-900 bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/30 focus:border-emerald-600"
              >
                {ROLE_OPTIONS.map((r) => (
                  <option key={r.value} value={r.value}>{r.label}</option>
                ))}
              </select>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          {error && <div className="mb-6"><ErrorBanner message={error} /></div>}
          {loading ? (
            <div className="py-20 text-center text-sm text-stone-500 flex flex-col items-center gap-2">
              <div className="w-7 h-7 rounded-full border-2 border-emerald-600 border-t-transparent animate-spin" />
              <span>Loading live audit telemetry...</span>
            </div>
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
