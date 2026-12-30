import React, { useCallback, useEffect, useState } from 'react'
import {
  ClockAlert,
  Download,
  FileBarChart2,
  Route as RouteIcon,
  Users,
} from 'lucide-react'
import {
  downloadReportCsv,
  getDelayReport,
  getRidershipReport,
  getRoutes,
  getRoutesReport,
} from '../services/api'
import { EmptyState, ErrorBanner, LoadingState } from '../components/UI'
import { useToast } from '../components/Toast'
import { cleanParams, formatNumber } from '../utils/format'

const TABS = [
  {
    id: 'routes',
    label: 'Route Performance',
    icon: RouteIcon,
    endpoint: '/api/reports/routes',
    filename: 'transitflow_route_performance_report.csv',
    description: 'Comprehensive ridership, on-time rate, delay, and capacity utilization by route.',
  },
  {
    id: 'ridership',
    label: 'Daily Ridership',
    icon: Users,
    endpoint: '/api/reports/ridership',
    filename: 'transitflow_daily_ridership_report.csv',
    description: 'Day-by-day passenger totals, active routes, trips, and average load factors.',
  },
  {
    id: 'delays',
    label: 'Delay Analysis',
    icon: ClockAlert,
    endpoint: '/api/reports/delays',
    filename: 'transitflow_delay_report.csv',
    description: 'Route delay rates, maximum delays, and operational action statuses.',
  },
]

const formatHeader = (col) =>
  col
    .replace(/_pct$/g, ' (%)')
    .replace(/_min$/g, ' (min)')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())

export default function ReportsPage() {
  const { showToast } = useToast()
  const [activeTab, setActiveTab] = useState('routes')
  const [routes, setRoutes] = useState([])
  const [filters, setFilters] = useState({ start_date: '', end_date: '', route_id: 'ALL' })
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getRoutes()
      .then((res) => setRoutes(res.items || []))
      .catch(() => {})
  }, [])

  const fetchReport = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params = cleanParams(filters)
      let res
      if (activeTab === 'routes') res = await getRoutesReport()
      else if (activeTab === 'ridership') res = await getRidershipReport(params)
      else res = await getDelayReport(params)
      setReport(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeTab, filters])

  useEffect(() => {
    fetchReport()
  }, [fetchReport])

  const currentTabMeta = TABS.find((t) => t.id === activeTab)

  const handleDownload = async () => {
    setDownloading(true)
    try {
      const params = activeTab === 'routes' ? {} : cleanParams(filters)
      await downloadReportCsv(currentTabMeta.endpoint, params, currentTabMeta.filename)
      showToast(`Downloaded ${currentTabMeta.filename}`, 'success')
    } catch (err) {
      showToast(`Export failed: ${err.message}`, 'error')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Report Selector Tabs */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {TABS.map(({ id, label, icon: Icon, description }) => {
          const active = activeTab === id
          return (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`text-left p-4 rounded-xl border transition-all ${
                active
                  ? 'bg-white border-sky-500 ring-2 ring-sky-500/15 shadow-cardHover'
                  : 'bg-white border-slate-200/80 hover:border-slate-300 shadow-card'
              }`}
            >
              <div className="flex items-center gap-2.5">
                <div
                  className={`p-2 rounded-lg ${
                    active ? 'bg-sky-50 text-sky-600' : 'bg-slate-100 text-slate-500'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </div>
                <span className="text-sm font-semibold text-slate-900">{label}</span>
              </div>
              <p className="text-xs text-slate-500 mt-2 leading-relaxed">{description}</p>
            </button>
          )
        })}
      </div>

      {/* Filters & Export Action Bar */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-4 flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-3">
          {activeTab !== 'routes' ? (
            <>
              <div>
                <label className="block text-[11px] font-medium text-slate-500 mb-1">
                  Start Date
                </label>
                <input
                  type="date"
                  value={filters.start_date}
                  onChange={(e) => setFilters((f) => ({ ...f, start_date: e.target.value }))}
                  className="px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-500 mb-1">
                  End Date
                </label>
                <input
                  type="date"
                  value={filters.end_date}
                  onChange={(e) => setFilters((f) => ({ ...f, end_date: e.target.value }))}
                  className="px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white outline-none"
                />
              </div>
              <div className="min-w-[190px]">
                <label className="block text-[11px] font-medium text-slate-500 mb-1">
                  Route
                </label>
                <select
                  value={filters.route_id}
                  onChange={(e) => setFilters((f) => ({ ...f, route_id: e.target.value }))}
                  className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white outline-none"
                >
                  <option value="ALL">All Routes</option>
                  {routes.map((r) => (
                    <option key={r.route_id} value={r.route_id}>
                      {r.route_id} — {r.route_name}
                    </option>
                  ))}
                </select>
              </div>
            </>
          ) : (
            <div className="flex items-center gap-2 text-xs text-slate-600 py-1.5">
              <FileBarChart2 className="h-4 w-4 text-sky-600" />
              <span>Summary generated across all active routes from the Gold layer.</span>
            </div>
          )}
        </div>

        <button
          onClick={handleDownload}
          disabled={downloading || !report?.rows?.length}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold disabled:opacity-50 transition-colors"
        >
          <Download className="h-4 w-4" />
          {downloading ? 'Preparing CSV...' : 'Download CSV Report'}
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchReport} />}

      {/* Summary Totals Strip */}
      {report?.totals && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {Object.entries(report.totals).map(([key, val]) => (
            <div
              key={key}
              className="bg-white rounded-xl border border-slate-200/80 shadow-card px-5 py-3.5"
            >
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                {formatHeader(key)}
              </div>
              <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
                {typeof val === 'number' ? formatNumber(val) : val}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Preview Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">
            {currentTabMeta.label} Preview ({report?.total_rows ?? 0} rows)
          </h3>
        </div>
        {loading ? (
          <LoadingState label="Generating report preview..." />
        ) : !report?.rows?.length ? (
          <div className="p-8">
            <EmptyState
              title="No rows for this report"
              description="Adjust your filters or ingest data in the Data Pipeline page."
            />
          </div>
        ) : (
          <div className="overflow-x-auto max-h-[520px] overflow-y-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500 sticky top-0 border-b border-slate-200">
                <tr>
                  {report.columns.map((col) => (
                    <th key={col} className="py-3 px-4 whitespace-nowrap">
                      {formatHeader(col)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    {report.columns.map((col) => (
                      <td
                        key={col}
                        className="py-2.5 px-4 whitespace-nowrap tabular-nums text-slate-700"
                      >
                        {typeof row[col] === 'number'
                          ? row[col].toLocaleString(undefined, { maximumFractionDigits: 2 })
                          : row[col]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
