import React from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';

export function SectionHeader({
  title,
  subtitle,
  badge,
  action,
}: {
  title: string;
  subtitle: string;
  badge?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-200 mb-6">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 className="text-xl font-semibold text-navy-900 tracking-tight">{title}</h1>
          {badge && (
            <span className="px-2.5 py-0.5 text-xs font-medium rounded-full bg-teal-50 text-teal-700 border border-teal-200">
              {badge}
            </span>
          )}
        </div>
        <p className="text-sm text-slate-500 mt-1">{subtitle}</p>
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  subtext,
  tone = 'neutral',
  icon,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  tone?: 'neutral' | 'teal' | 'navy' | 'amber' | 'red' | 'emerald';
  icon?: React.ReactNode;
}) {
  const toneBorder = {
    neutral: 'border-slate-200',
    teal: 'border-l-4 border-l-teal-600 border-slate-200',
    navy: 'border-l-4 border-l-navy-800 border-slate-200',
    amber: 'border-l-4 border-l-amber-500 border-slate-200',
    red: 'border-l-4 border-l-rose-600 border-slate-200',
    emerald: 'border-l-4 border-l-emerald-600 border-slate-200',
  }[tone];

  return (
    <div className={`bg-white rounded-lg border ${toneBorder} p-4 shadow-sm`}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-500">{label}</span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className="mt-2 text-2xl font-bold text-navy-900 tabular-nums">{value}</div>
      {subtext && <div className="mt-1 text-xs text-slate-500">{subtext}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (s.includes('pass') || s.includes('compliant') || s.includes('mitigated') || s.includes('controlled') || s.includes('implemented') || s.includes('approved') || s.includes('conditional')) {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (s.includes('fail') || s.includes('critical') || s.includes('high') || s.includes('denied') || s.includes('remediation')) {
    cls = 'bg-rose-50 text-rose-700 border-rose-200';
  } else if (s.includes('partial') || s.includes('medium') || s.includes('open') || s.includes('action') || s.includes('needs')) {
    cls = 'bg-amber-50 text-amber-800 border-amber-200';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${cls}`}>
      {status}
    </span>
  );
}

export function Callout({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warning' | 'success';
  title: string;
  children: React.ReactNode;
}) {
  const styles = {
    info: { box: 'bg-slate-50 border-navy-700/25 text-slate-700', Icon: Info, iconCls: 'text-navy-700' },
    warning: { box: 'bg-amber-50/70 border-amber-300 text-amber-950', Icon: AlertTriangle, iconCls: 'text-amber-600' },
    success: { box: 'bg-teal-50/70 border-teal-300 text-teal-950', Icon: CheckCircle2, iconCls: 'text-teal-700' },
  }[tone];
  const Icon = styles.Icon;
  return (
    <div className={`rounded-lg border p-4 flex gap-3 ${styles.box}`}>
      <Icon className={`w-5 h-5 shrink-0 mt-0.5 ${styles.iconCls}`} />
      <div className="text-sm leading-relaxed">
        <div className="font-semibold mb-0.5">{title}</div>
        <div>{children}</div>
      </div>
    </div>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 flex items-center gap-3 text-rose-800 text-sm">
      <ShieldAlert className="w-5 h-5 shrink-0 text-rose-600" />
      <span>{message}</span>
    </div>
  );
}
