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
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-5 border-b border-emerald-950/10 mb-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold text-navy-900 tracking-tight">{title}</h1>
          {badge && (
            <span className="px-3 py-0.5 text-xs font-semibold rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200/80 shadow-2xs">
              {badge}
            </span>
          )}
        </div>
        <p className="text-sm text-stone-500 mt-1">{subtitle}</p>
      </div>
      {action && <div className="shrink-0">{action}</div>}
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
  const toneStyles = {
    neutral: {
      bar: 'bg-stone-300',
      iconBg: 'bg-stone-100 text-stone-600',
    },
    teal: {
      bar: 'bg-emerald-600',
      iconBg: 'bg-emerald-50 text-emerald-700',
    },
    navy: {
      bar: 'bg-navy-800',
      iconBg: 'bg-emerald-950/5 text-navy-800',
    },
    amber: {
      bar: 'bg-amber-500',
      iconBg: 'bg-amber-50 text-amber-700',
    },
    red: {
      bar: 'bg-rose-600',
      iconBg: 'bg-rose-50 text-rose-700',
    },
    emerald: {
      bar: 'bg-emerald-500',
      iconBg: 'bg-emerald-50 text-emerald-700',
    },
  }[tone];

  return (
    <div className="relative overflow-hidden bg-white rounded-xl border border-stone-200/90 p-4 shadow-[0_1px_3px_rgba(11,22,18,0.05)] hover:shadow-[0_4px_12px_rgba(11,22,18,0.07)] transition-shadow">
      <div className={`absolute inset-x-0 top-0 h-1 ${toneStyles.bar}`} />
      <div className="flex items-center justify-between gap-2 pt-0.5">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">{label}</span>
        {icon && <span className={`p-1.5 rounded-lg ${toneStyles.iconBg}`}>{icon}</span>}
      </div>
      <div className="mt-2 text-2xl font-bold text-navy-900 tabular-nums tracking-tight">{value}</div>
      {subtext && <div className="mt-1 text-xs text-stone-500 leading-snug">{subtext}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  let cls = 'bg-stone-100 text-stone-700 border-stone-200';
  if (
    s.includes('pass') ||
    s.includes('compliant') ||
    s.includes('mitigated') ||
    s.includes('controlled') ||
    s.includes('implemented') ||
    s.includes('approved') ||
    s.includes('conditional') ||
    s.includes('generated') ||
    s.includes('allowed') ||
    s.includes('within')
  ) {
    cls = 'bg-emerald-50 text-emerald-800 border-emerald-200';
  } else if (
    s.includes('fail') ||
    s.includes('critical') ||
    s.includes('high') ||
    s.includes('denied') ||
    s.includes('remediation') ||
    s.includes('missing')
  ) {
    cls = 'bg-rose-50 text-rose-700 border-rose-200';
  } else if (
    s.includes('partial') ||
    s.includes('medium') ||
    s.includes('open') ||
    s.includes('action') ||
    s.includes('needs') ||
    s.includes('monitoring')
  ) {
    cls = 'bg-amber-50 text-amber-800 border-amber-200';
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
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
    info: { box: 'bg-white border-emerald-900/15 text-stone-700 shadow-2xs', Icon: Info, iconCls: 'text-emerald-700 bg-emerald-50' },
    warning: { box: 'bg-amber-50/75 border-amber-300/80 text-amber-950', Icon: AlertTriangle, iconCls: 'text-amber-700 bg-amber-100/70' },
    success: { box: 'bg-emerald-50/75 border-emerald-300/80 text-emerald-950', Icon: CheckCircle2, iconCls: 'text-emerald-700 bg-emerald-100/70' },
  }[tone];
  const Icon = styles.Icon;
  return (
    <div className={`rounded-xl border p-4 flex gap-3.5 items-start ${styles.box}`}>
      <div className={`p-2 rounded-lg shrink-0 ${styles.iconCls}`}>
        <Icon className="w-4 h-4" />
      </div>
      <div className="text-sm leading-relaxed">
        <div className="font-semibold text-navy-900 mb-0.5">{title}</div>
        <div>{children}</div>
      </div>
    </div>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 flex items-center gap-3 text-rose-800 text-sm shadow-2xs">
      <ShieldAlert className="w-5 h-5 shrink-0 text-rose-600" />
      <span>{message}</span>
    </div>
  );
}
