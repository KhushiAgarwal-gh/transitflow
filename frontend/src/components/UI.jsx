import React from 'react'
import { AlertTriangle, Database, RefreshCw } from 'lucide-react'

export function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = 'blue',
  badge,
}) {
  const accentMap = {
    blue: 'bg-blue-50 text-blue-600 ring-blue-100',
    teal: 'bg-teal-50 text-teal-600 ring-teal-100',
    sky: 'bg-sky-50 text-sky-600 ring-sky-100',
    emerald: 'bg-emerald-50 text-emerald-600 ring-emerald-100',
    amber: 'bg-amber-50 text-amber-600 ring-amber-100',
    rose: 'bg-rose-50 text-rose-600 ring-rose-100',
    slate: 'bg-slate-100 text-slate-600 ring-slate-200',
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200/80 shadow-card hover:shadow-cardHover transition-shadow p-5 flex flex-col justify-between">
      <div className="flex items-start justify-between gap-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          {title}
        </span>
        {Icon && (
          <div className={`p-2 rounded-lg ring-1 ${accentMap[accent] || accentMap.blue}`}>
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-baseline justify-between gap-2">
        <span className="text-2xl font-bold text-slate-900 tracking-tight tabular-nums">
          {value}
        </span>
        {badge && (
          <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
            {badge}
          </span>
        )}
      </div>
      {subtitle && (
        <p className="mt-1.5 text-xs text-slate-500 leading-relaxed">{subtitle}</p>
      )}
    </div>
  )
}

export function ChartCard({ title, subtitle, action, children, className = '' }) {
  return (
    <div className={`bg-white rounded-xl border border-slate-200/80 shadow-card p-5 flex flex-col ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
          {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
      <div className="flex-1 min-h-0">{children}</div>
    </div>
  )
}

export function StatusBadge({ label, variant = 'neutral' }) {
  const variants = {
    success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    warning: 'bg-amber-50 text-amber-700 border-amber-200',
    danger: 'bg-rose-50 text-rose-700 border-rose-200',
    info: 'bg-sky-50 text-sky-700 border-sky-200',
    teal: 'bg-teal-50 text-teal-700 border-teal-200',
    neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  }
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${
        variants[variant] || variants.neutral
      }`}
    >
      {label}
    </span>
  )
}

export function LoadingState({ label = 'Loading analytics from backend...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 text-slate-500">
      <div className="h-9 w-9 rounded-full border-2 border-slate-200 border-t-sky-600 animate-spin mb-3" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  )
}

export function EmptyState({
  title = 'No data available',
  description = 'Try adjusting your filters or ingest a dataset in the Data Pipeline module.',
  action,
}) {
  return (
    <div className="flex flex-col items-center justify-center py-14 px-6 text-center bg-slate-50/70 rounded-xl border border-dashed border-slate-300">
      <div className="h-11 w-11 rounded-full bg-white border border-slate-200 flex items-center justify-center mb-3 shadow-sm">
        <Database className="h-5 w-5 text-slate-400" />
      </div>
      <h4 className="text-sm font-semibold text-slate-800">{title}</h4>
      <p className="text-xs text-slate-500 max-w-md mt-1">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3.5 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-start gap-2.5 text-rose-800">
        <AlertTriangle className="h-5 w-5 shrink-0 text-rose-600 mt-0.5" />
        <div>
          <p className="text-sm font-semibold">Unable to load data</p>
          <p className="text-xs text-rose-700 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-rose-200 text-xs font-medium text-rose-700 hover:bg-rose-100 transition-colors"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      )}
    </div>
  )
}

export const tierBadgeVariant = (tier) => {
  if (tier === 'Excellent') return 'success'
  if (tier === 'Good') return 'info'
  if (tier === 'Needs Attention') return 'warning'
  return 'danger'
}

export const delayBadgeVariant = (category) => {
  if (category === 'On Time') return 'success'
  if (category === 'Minor Delay') return 'warning'
  if (category === 'Moderate Delay') return 'warning'
  return 'danger'
}
