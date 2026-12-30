import React, { useCallback, useEffect, useState } from 'react'
import {
  ArrowRight,
  Clock,
  MapPin,
  Search,
  Users,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getRouteDetail, getRoutes } from '../services/api'
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  delayBadgeVariant,
  tierBadgeVariant,
} from '../components/UI'
import { formatDateShort, formatDecimal, formatNumber, formatPct } from '../utils/format'

export default function RoutesPage() {
  const [routes, setRoutes] = useState([])
  const [routeTypes, setRouteTypes] = useState([])
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('ALL')
  const [tierFilter, setTierFilter] = useState('ALL')
  const [sortBy, setSortBy] = useState('total_passengers')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  const fetchRoutes = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getRoutes({
        search: search || undefined,
        route_type: typeFilter !== 'ALL' ? typeFilter : undefined,
        performance_tier: tierFilter !== 'ALL' ? tierFilter : undefined,
        sort_by: sortBy,
        sort_order: sortBy === 'avg_delay_min' ? 'asc' : 'desc',
      })
      setRoutes(res.items || [])
      setRouteTypes(res.route_types || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [search, typeFilter, tierFilter, sortBy])

  useEffect(() => {
    const timer = setTimeout(fetchRoutes, 200)
    return () => clearTimeout(timer)
  }, [fetchRoutes])

  const openDetail = async (routeId) => {
    setSelectedId(routeId)
    setDetailLoading(true)
    try {
      const res = await getRouteDetail(routeId)
      setDetail(res)
    } catch {
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Controls */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-4">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          <div className="md:col-span-5 relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search by route ID, name, origin, or destination..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            >
              <option value="ALL">All Modes</option>
              {routeTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            >
              <option value="ALL">All Tiers</option>
              <option value="Excellent">Excellent</option>
              <option value="Good">Good</option>
              <option value="Needs Attention">Needs Attention</option>
              <option value="Critical">Critical</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
            >
              <option value="total_passengers">Sort: Total Passengers</option>
              <option value="on_time_pct">Sort: On-Time % (Highest)</option>
              <option value="avg_delay_min">Sort: Avg Delay (Lowest)</option>
              <option value="total_trips">Sort: Total Trips</option>
              <option value="avg_utilization_pct">Sort: Utilization %</option>
            </select>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchRoutes} />}

      {loading ? (
        <LoadingState label="Loading route analytics..." />
      ) : routes.length === 0 ? (
        <EmptyState
          title="No routes match your filters"
          description="Clear search terms or choose a different transit mode or performance tier."
        />
      ) : (
        <>
          {/* Route Comparison Chart */}
          <ChartCard
            title="Route Performance Comparison"
            subtitle="Total passengers vs. average delay across matching routes"
          >
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={routes} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis
                    dataKey="route_id"
                    tick={{ fontSize: 11, fill: '#475569', fontWeight: 500 }}
                    tickLine={false}
                    axisLine={{ stroke: '#E2E8F0' }}
                  />
                  <YAxis
                    yAxisId="left"
                    tick={{ fontSize: 11, fill: '#64748B' }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <YAxis
                    yAxisId="right"
                    orientation="right"
                    unit="m"
                    tick={{ fontSize: 11, fill: '#64748B' }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0F172A',
                      border: '1px solid #334155',
                      borderRadius: 8,
                      color: '#F8FAFC',
                      fontSize: 12,
                    }}
                  />
                  <Bar
                    yAxisId="left"
                    dataKey="total_passengers"
                    name="Total Passengers"
                    fill="#0284C7"
                    radius={[5, 5, 0, 0]}
                    maxBarSize={36}
                  />
                  <Bar
                    yAxisId="right"
                    dataKey="avg_delay_min"
                    name="Avg Delay (min)"
                    fill="#F59E0B"
                    radius={[5, 5, 0, 0]}
                    maxBarSize={22}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          {/* Route Table */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-card overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  All Routes ({routes.length})
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Click any route to view its daily trend, hourly load profile, and recent trips.
                </p>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                    <th className="py-3 px-4">Route</th>
                    <th className="py-3 px-4">Mode</th>
                    <th className="py-3 px-4">Corridor</th>
                    <th className="py-3 px-4 text-right">Trips</th>
                    <th className="py-3 px-4 text-right">Passengers</th>
                    <th className="py-3 px-4 text-right">Avg Delay</th>
                    <th className="py-3 px-4 text-right">On-Time</th>
                    <th className="py-3 px-4 text-right">Utilization</th>
                    <th className="py-3 px-4">Performance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {routes.map((r) => (
                    <tr
                      key={r.route_id}
                      onClick={() => openDetail(r.route_id)}
                      className={`cursor-pointer transition-colors hover:bg-sky-50/60 ${
                        selectedId === r.route_id ? 'bg-sky-50' : ''
                      }`}
                    >
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-900">{r.route_id}</div>
                        <div className="text-slate-500">{r.route_name}</div>
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge label={r.route_type} variant="info" />
                      </td>
                      <td className="py-3.5 px-4 text-slate-600">
                        <div className="flex items-center gap-1 whitespace-nowrap">
                          <span>{r.origin}</span>
                          <ArrowRight className="h-3 w-3 text-slate-400" />
                          <span>{r.destination}</span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-right font-medium tabular-nums text-slate-700">
                        {formatNumber(r.total_trips)}
                      </td>
                      <td className="py-3.5 px-4 text-right font-semibold tabular-nums text-slate-900">
                        {formatNumber(r.total_passengers)}
                      </td>
                      <td className="py-3.5 px-4 text-right tabular-nums">
                        <span
                          className={`font-semibold ${
                            r.avg_delay_min > 8
                              ? 'text-rose-600'
                              : r.avg_delay_min > 5
                              ? 'text-amber-600'
                              : 'text-emerald-600'
                          }`}
                        >
                          {formatDecimal(r.avg_delay_min, 1)} min
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right tabular-nums font-medium text-slate-700">
                        {formatPct(r.on_time_pct)}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <div className="w-16 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-teal-500 rounded-full"
                              style={{ width: `${Math.min(100, r.avg_utilization_pct)}%` }}
                            />
                          </div>
                          <span className="tabular-nums text-slate-700 w-10 text-right">
                            {formatPct(r.avg_utilization_pct, 0)}
                          </span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge
                          label={r.performance_tier}
                          variant={tierBadgeVariant(r.performance_tier)}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Route Detail Drawer / Modal */}
      {selectedId && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-[2px]">
          <div className="w-full max-w-3xl bg-white h-full shadow-2xl overflow-y-auto flex flex-col">
            <div className="sticky top-0 z-10 bg-white border-b border-slate-200 px-6 py-4 flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold px-2 py-0.5 rounded bg-slate-900 text-white">
                    {selectedId}
                  </span>
                  {detail && (
                    <StatusBadge
                      label={detail.route.performance_tier}
                      variant={tierBadgeVariant(detail.route.performance_tier)}
                    />
                  )}
                </div>
                <h2 className="text-lg font-bold text-slate-900 mt-1">
                  {detail?.route.route_name || 'Route Details'}
                </h2>
                {detail && (
                  <p className="text-xs text-slate-500 flex items-center gap-1.5 mt-0.5">
                    <MapPin className="h-3.5 w-3.5" />
                    {detail.route.origin} → {detail.route.destination} ({detail.route.route_type})
                  </p>
                )}
              </div>
              <button
                onClick={() => {
                  setSelectedId(null)
                  setDetail(null)
                }}
                className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {detailLoading ? (
              <LoadingState label="Loading route profile..." />
            ) : detail ? (
              <div className="p-6 space-y-6">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                      <Users className="h-3 w-3" /> Passengers
                    </div>
                    <div className="text-lg font-bold text-slate-900 tabular-nums mt-1">
                      {formatNumber(detail.route.total_passengers)}
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-semibold uppercase text-slate-500">
                      Total Trips
                    </div>
                    <div className="text-lg font-bold text-slate-900 tabular-nums mt-1">
                      {formatNumber(detail.route.total_trips)}
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                      <Clock className="h-3 w-3" /> Avg Delay
                    </div>
                    <div className="text-lg font-bold text-slate-900 tabular-nums mt-1">
                      {formatDecimal(detail.route.avg_delay_min, 1)} min
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-semibold uppercase text-slate-500">
                      On-Time Rate
                    </div>
                    <div className="text-lg font-bold text-emerald-700 tabular-nums mt-1">
                      {formatPct(detail.route.on_time_pct)}
                    </div>
                  </div>
                </div>

                <ChartCard title="Daily Ridership Trend" subtitle="Passengers carried per day">
                  <div className="h-[200px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={detail.daily_trends}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                        <XAxis
                          dataKey="date"
                          tickFormatter={formatDateShort}
                          tick={{ fontSize: 10, fill: '#64748B' }}
                          minTickGap={20}
                        />
                        <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                        <Tooltip labelFormatter={formatDateShort} />
                        <Line
                          type="monotone"
                          dataKey="passengers"
                          stroke="#0284C7"
                          strokeWidth={2}
                          dot={false}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <ChartCard title="Hourly Ridership Profile" subtitle="Average demand by departure hour">
                  <div className="h-[190px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={detail.hourly_profile}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#64748B' }} />
                        <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                        <Tooltip />
                        <Bar dataKey="passengers" fill="#0D9488" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
                    Recent Trips
                  </h4>
                  <div className="border border-slate-200 rounded-lg overflow-hidden">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3">Trip ID</th>
                          <th className="py-2 px-3">Date</th>
                          <th className="py-2 px-3">Time</th>
                          <th className="py-2 px-3 text-right">Pax</th>
                          <th className="py-2 px-3 text-right">Delay</th>
                          <th className="py-2 px-3">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {detail.recent_trips.map((t) => (
                          <tr key={t.trip_id + t.service_date}>
                            <td className="py-2 px-3 font-medium text-slate-800">{t.trip_id}</td>
                            <td className="py-2 px-3 text-slate-600">{t.service_date}</td>
                            <td className="py-2 px-3 text-slate-600 tabular-nums">
                              {t.departure_time} → {t.arrival_time}
                            </td>
                            <td className="py-2 px-3 text-right tabular-nums">
                              {t.passenger_count}
                            </td>
                            <td className="py-2 px-3 text-right tabular-nums font-medium">
                              {t.delay_min > 0 ? `+${t.delay_min}` : t.delay_min} min
                            </td>
                            <td className="py-2 px-3">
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
                </div>
              </div>
            ) : (
              <ErrorBanner message="Failed to load route details." />
            )}
          </div>
        </div>
      )}
    </div>
  )
}
