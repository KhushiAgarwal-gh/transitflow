import React, { useCallback, useEffect, useState } from 'react'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  Search,
} from 'lucide-react'
import { getRoutes, getTrips } from '../services/api'
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  delayBadgeVariant,
} from '../components/UI'
import { cleanParams, formatNumber, formatPct } from '../utils/format'

const COLUMNS = [
  { key: 'trip_id', label: 'Trip ID', sortable: true },
  { key: 'route_id', label: 'Route', sortable: true },
  { key: 'service_date', label: 'Date', sortable: true },
  { key: 'departure_time', label: 'Schedule', sortable: true },
  { key: 'passenger_count', label: 'Passengers', sortable: true, align: 'right' },
  { key: 'utilization_pct', label: 'Load', sortable: true, align: 'right' },
  { key: 'scheduled_duration_min', label: 'Sched / Actual', sortable: true, align: 'right' },
  { key: 'delay_min', label: 'Delay', sortable: true, align: 'right' },
  { key: 'status', label: 'Status', sortable: false },
]

export default function TripsPage() {
  const [routes, setRoutes] = useState([])
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [filters, setFilters] = useState({
    search: '',
    route_id: 'ALL',
    start_date: '',
    end_date: '',
    delay_status: 'ALL',
    sort_by: 'service_date',
    sort_order: 'desc',
    page: 1,
    page_size: 20,
  })

  useEffect(() => {
    getRoutes()
      .then((res) => setRoutes(res.items || []))
      .catch(() => {})
  }, [])

  const fetchTrips = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getTrips(cleanParams(filters))
      setData(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => {
    const timer = setTimeout(fetchTrips, 180)
    return () => clearTimeout(timer)
  }, [fetchTrips])

  const toggleSort = (key) => {
    setFilters((prev) => ({
      ...prev,
      sort_by: key,
      sort_order: prev.sort_by === key && prev.sort_order === 'desc' ? 'asc' : 'desc',
      page: 1,
    }))
  }

  const updateFilter = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value, page: 1 }))
  }

  const resetFilters = () => {
    setFilters({
      search: '',
      route_id: 'ALL',
      start_date: '',
      end_date: '',
      delay_status: 'ALL',
      sort_by: 'service_date',
      sort_order: 'desc',
      page: 1,
      page_size: 20,
    })
  }

  const SortIcon = ({ colKey }) => {
    if (filters.sort_by !== colKey) return <ArrowUpDown className="h-3 w-3 opacity-40" />
    return filters.sort_order === 'asc' ? (
      <ArrowUp className="h-3 w-3 text-sky-600" />
    ) : (
      <ArrowDown className="h-3 w-3 text-sky-600" />
    )
  }

  return (
    <div className="space-y-5">
      {/* Filter Toolbar */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-end">
          <div className="lg:col-span-3">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              Search Trips
            </label>
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Trip ID, route, vehicle..."
                value={filters.search}
                onChange={(e) => updateFilter('search', e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
              />
            </div>
          </div>
          <div className="lg:col-span-2">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              Route
            </label>
            <select
              value={filters.route_id}
              onChange={(e) => updateFilter('route_id', e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            >
              <option value="ALL">All Routes</option>
              {routes.map((r) => (
                <option key={r.route_id} value={r.route_id}>
                  {r.route_id} — {r.route_name}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-2">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              From Date
            </label>
            <input
              type="date"
              value={filters.start_date}
              onChange={(e) => updateFilter('start_date', e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            />
          </div>
          <div className="lg:col-span-2">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              To Date
            </label>
            <input
              type="date"
              value={filters.end_date}
              onChange={(e) => updateFilter('end_date', e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            />
          </div>
          <div className="lg:col-span-2">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              Delay Status
            </label>
            <select
              value={filters.delay_status}
              onChange={(e) => updateFilter('delay_status', e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            >
              <option value="ALL">All Statuses</option>
              <option value="on_time">On Time (≤ 5 min)</option>
              <option value="delayed">All Delayed</option>
              <option value="Minor Delay">Minor Delay</option>
              <option value="Moderate Delay">Moderate Delay</option>
              <option value="Major Delay">Major Delay</option>
            </select>
          </div>
          <div className="lg:col-span-1">
            <button
              onClick={resetFilters}
              className="w-full inline-flex items-center justify-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100"
              title="Reset filters"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchTrips} />}

      {/* Data Table Card */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
          <div className="text-xs text-slate-600">
            Showing{' '}
            <strong className="text-slate-900 tabular-nums">
              {formatNumber(data.items.length)}
            </strong>{' '}
            of{' '}
            <strong className="text-slate-900 tabular-nums">
              {formatNumber(data.total)}
            </strong>{' '}
            cleaned trip records
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>Rows per page:</span>
            <select
              value={filters.page_size}
              onChange={(e) =>
                setFilters((p) => ({
                  ...p,
                  page_size: Number(e.target.value),
                  page: 1,
                }))
              }
              className="px-2 py-1 rounded border border-slate-200 bg-slate-50 text-slate-700"
            >
              {[15, 20, 35, 50].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <LoadingState label="Querying trip records..." />
        ) : data.items.length === 0 ? (
          <div className="p-8">
            <EmptyState
              title="No trips found"
              description="No cleaned trip records matched your search or filter criteria."
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                    {COLUMNS.map((col) => (
                      <th
                        key={col.key}
                        onClick={() => col.sortable && toggleSort(col.key)}
                        className={`py-3 px-4 whitespace-nowrap ${
                          col.sortable ? 'cursor-pointer hover:text-slate-900 select-none' : ''
                        } ${col.align === 'right' ? 'text-right' : ''}`}
                      >
                        <span
                          className={`inline-flex items-center gap-1 ${
                            col.align === 'right' ? 'justify-end' : ''
                          }`}
                        >
                          {col.label}
                          {col.sortable && <SortIcon colKey={col.key} />}
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {data.items.map((t) => (
                    <tr key={t.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3 px-4">
                        <div className="font-semibold text-slate-900 font-mono text-[11px]">
                          {t.trip_id}
                        </div>
                        <div className="text-[11px] text-slate-400">{t.vehicle_id}</div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="font-medium text-slate-800">{t.route_id}</div>
                        <div className="text-[11px] text-slate-500 truncate max-w-[180px]">
                          {t.route_name}
                        </div>
                      </td>
                      <td className="py-3 px-4 whitespace-nowrap">
                        <div className="text-slate-800 tabular-nums">{t.service_date}</div>
                        <div className="text-[11px] text-slate-400">{t.peak_period}</div>
                      </td>
                      <td className="py-3 px-4 whitespace-nowrap tabular-nums text-slate-700">
                        {t.departure_time} <span className="text-slate-400">→</span>{' '}
                        {t.arrival_time}
                      </td>
                      <td className="py-3 px-4 text-right tabular-nums">
                        <span className="font-semibold text-slate-900">
                          {t.passenger_count}
                        </span>
                        <span className="text-slate-400"> / {t.vehicle_capacity}</span>
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <div className="w-12 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className={`h-full rounded-full ${
                                t.utilization_pct > 95
                                  ? 'bg-rose-500'
                                  : t.utilization_pct > 75
                                  ? 'bg-sky-500'
                                  : 'bg-teal-500'
                              }`}
                              style={{ width: `${Math.min(100, t.utilization_pct)}%` }}
                            />
                          </div>
                          <span className="tabular-nums text-slate-600 w-9 text-right">
                            {formatPct(t.utilization_pct, 0)}
                          </span>
                        </div>
                      </td>
                      <td className="py-3 px-4 text-right tabular-nums text-slate-600 whitespace-nowrap">
                        {t.scheduled_duration_min}m /{' '}
                        <span className="font-medium text-slate-900">
                          {t.actual_duration_min}m
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right tabular-nums whitespace-nowrap">
                        <span
                          className={`font-semibold ${
                            t.delay_min > 12
                              ? 'text-rose-600'
                              : t.delay_min > 5
                              ? 'text-amber-600'
                              : 'text-emerald-600'
                          }`}
                        >
                          {t.delay_min > 0 ? `+${t.delay_min}` : t.delay_min} min
                        </span>
                      </td>
                      <td className="py-3 px-4 whitespace-nowrap">
                        <StatusBadge
                          label={t.delay_category}
                          variant={delayBadgeVariant(t.delay_category)}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            <div className="px-5 py-3.5 border-t border-slate-100 bg-slate-50/50 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-slate-500 tabular-nums">
                Page <strong className="text-slate-800">{data.page}</strong> of{' '}
                <strong className="text-slate-800">{data.total_pages}</strong>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  disabled={data.page <= 1}
                  onClick={() => setFilters((p) => ({ ...p, page: Math.max(1, p.page - 1) }))}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Previous
                </button>
                <button
                  disabled={data.page >= data.total_pages}
                  onClick={() =>
                    setFilters((p) => ({
                      ...p,
                      page: Math.min(data.total_pages, p.page + 1),
                    }))
                  }
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
