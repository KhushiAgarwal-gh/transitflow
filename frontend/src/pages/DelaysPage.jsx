import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Filter,
  RotateCcw,
  TrendingDown,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getDelayAnalytics, getRoutes } from '../services/api'
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingState,
  StatusBadge,
} from '../components/UI'
import {
  cleanParams,
  formatDateShort,
  formatDecimal,
  formatNumber,
  formatPct,
} from '../utils/format'

const PIE_COLORS = ['#0D9488', '#E11D48']

export default function DelaysPage() {
  const [routes, setRoutes] = useState([])
  const [filters, setFilters] = useState({ start_date: '', end_date: '', route_id: 'ALL' })
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    getRoutes()
      .then((res) => setRoutes(res.items || []))
      .catch(() => {})
  }, [])

  const fetchDelays = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await getDelayAnalytics(cleanParams(filters))
      setData(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => {
    fetchDelays()
  }, [fetchDelays])

  const reset = () => setFilters({ start_date: '', end_date: '', route_id: 'ALL' })

  if (loading && !data) return <LoadingState label="Analyzing trip delays..." />

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 pb-2">
              <Filter className="h-3.5 w-3.5" /> Filter
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Start Date
              </label>
              <input
                type="date"
                value={filters.start_date}
                onChange={(e) => setFilters((f) => ({ ...f, start_date: e.target.value }))}
                className="px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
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
                className="px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
              />
            </div>
            <div className="min-w-[200px]">
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Route
              </label>
              <select
                value={filters.route_id}
                onChange={(e) => setFilters((f) => ({ ...f, route_id: e.target.value }))}
                className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 outline-none"
              >
                <option value="ALL">All Routes</option>
                {routes.map((r) => (
                  <option key={r.route_id} value={r.route_id}>
                    {r.route_id} — {r.route_name}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {(filters.start_date || filters.end_date || filters.route_id !== 'ALL') && (
            <button
              onClick={reset}
              className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset
            </button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchDelays} />}

      {data && data.summary.total_trips === 0 ? (
        <EmptyState
          title="No delay data in this range"
          description="Select a wider date range or another route to view delay metrics."
        />
      ) : (
        data && (
          <>
            {/* Summary KPIs */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <KpiCard
                title="Average Delay"
                value={`${formatDecimal(data.summary.avg_delay_min, 2)} min`}
                subtitle={`Max recorded delay: ${data.summary.max_delay_min} min`}
                icon={Clock}
                accent="amber"
              />
              <KpiCard
                title="On-Time Trips"
                value={formatPct(data.summary.on_time_pct)}
                subtitle={`${formatNumber(data.summary.on_time_trips)} trips ≤ ${data.summary.on_time_threshold_min} min late`}
                icon={CheckCircle2}
                accent="emerald"
              />
              <KpiCard
                title="Delayed Trips"
                value={formatPct(data.summary.delayed_pct)}
                subtitle={`${formatNumber(data.summary.delayed_trips)} trips exceeded threshold`}
                icon={TrendingDown}
                accent="rose"
              />
              <KpiCard
                title="Major Delays (>20m)"
                value={formatNumber(data.summary.major_delays)}
                subtitle={`${data.routes_requiring_improvement.length} routes flagged for review`}
                icon={AlertOctagon}
                accent="rose"
              />
            </div>

            {/* Charts Row 1 */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <ChartCard
                title="Most Delayed Routes"
                subtitle="Ranked by average delay (minutes)"
                className="lg:col-span-2"
              >
                <div className="h-[300px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.most_delayed_routes}
                      layout="vertical"
                      margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                      <XAxis
                        type="number"
                        unit="m"
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                      />
                      <YAxis
                        type="category"
                        dataKey="route_id"
                        width={58}
                        tick={{ fontSize: 11, fill: '#334155', fontWeight: 500 }}
                        tickLine={false}
                      />
                      <Tooltip
                        formatter={(val) => [`${val} min`, 'Avg Delay']}
                        contentStyle={{
                          backgroundColor: '#0F172A',
                          borderRadius: 8,
                          border: '1px solid #334155',
                          color: '#F8FAFC',
                          fontSize: 12,
                        }}
                      />
                      <Bar dataKey="avg_delay_min" radius={[0, 5, 5, 0]} barSize={18}>
                        {data.most_delayed_routes.map((r, i) => (
                          <Cell
                            key={i}
                            fill={
                              r.avg_delay_min >= 8.5
                                ? '#E11D48'
                                : r.avg_delay_min >= 5
                                ? '#F59E0B'
                                : '#0D9488'
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="On-Time vs. Delayed"
                subtitle="Proportion of trips within SLA threshold"
              >
                <div className="h-[300px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.on_time_vs_delayed}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="46%"
                        innerRadius={62}
                        outerRadius={94}
                        paddingAngle={3}
                      >
                        {data.on_time_vs_delayed.map((_e, idx) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend
                        verticalAlign="bottom"
                        iconType="circle"
                        iconSize={8}
                        wrapperStyle={{ fontSize: 12 }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            {/* Charts Row 2 */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <ChartCard
                title="Delay Distribution"
                subtitle="Trip frequency across delay severity buckets"
              >
                <div className="h-[270px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.delay_distribution}
                      margin={{ top: 8, right: 12, left: 0, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="bucket"
                        tick={{ fontSize: 11, fill: '#475569' }}
                        tickLine={false}
                      />
                      <YAxis tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar
                        dataKey="count"
                        name="Trips"
                        fill="#2563EB"
                        radius={[6, 6, 0, 0]}
                        maxBarSize={48}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Daily Delay Trends"
                subtitle="Average delay (minutes) per service day"
              >
                <div className="h-[270px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={data.daily_delay_trends}
                      margin={{ top: 8, right: 12, left: 0, bottom: 4 }}
                    >
                      <defs>
                        <linearGradient id="delayGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#E11D48" stopOpacity={0.22} />
                          <stop offset="95%" stopColor="#E11D48" stopOpacity={0.01} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="date"
                        tickFormatter={formatDateShort}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        minTickGap={22}
                      />
                      <YAxis unit="m" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} />
                      <Tooltip labelFormatter={formatDateShort} />
                      <Area
                        type="monotone"
                        dataKey="avg_delay_min"
                        name="Avg Delay (min)"
                        stroke="#E11D48"
                        strokeWidth={2}
                        fill="url(#delayGrad)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            {/* Routes Requiring Improvement */}
            <div className="bg-white rounded-xl border border-slate-200/80 shadow-card overflow-hidden">
              <div className="px-5 py-4 border-b border-slate-100 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-500" />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Routes Requiring Improvement ({data.routes_requiring_improvement.length})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Flagged automatically when avg delay ≥ 5.0 min or delay rate ≥ 35%.
                  </p>
                </div>
              </div>
              {data.routes_requiring_improvement.length === 0 ? (
                <div className="p-8 text-center text-sm text-emerald-700 bg-emerald-50/40">
                  All routes are currently performing within acceptable delay thresholds.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                        <th className="py-3 px-4">Route</th>
                        <th className="py-3 px-4">Severity</th>
                        <th className="py-3 px-4 text-right">Avg Delay</th>
                        <th className="py-3 px-4 text-right">Max Delay</th>
                        <th className="py-3 px-4 text-right">Delay Rate</th>
                        <th className="py-3 px-4 text-right">Major Delays</th>
                        <th className="py-3 px-4">Recommended Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.routes_requiring_improvement.map((r) => (
                        <tr key={r.route_id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4">
                            <div className="font-semibold text-slate-900">{r.route_id}</div>
                            <div className="text-slate-500">{r.route_name}</div>
                          </td>
                          <td className="py-3.5 px-4">
                            <StatusBadge
                              label={r.severity}
                              variant={r.severity === 'High' ? 'danger' : 'warning'}
                            />
                          </td>
                          <td className="py-3.5 px-4 text-right tabular-nums font-semibold text-rose-600">
                            {formatDecimal(r.avg_delay_min, 1)} min
                          </td>
                          <td className="py-3.5 px-4 text-right tabular-nums text-slate-700">
                            {r.max_delay_min} min
                          </td>
                          <td className="py-3.5 px-4 text-right tabular-nums font-medium text-slate-800">
                            {formatPct(r.delay_rate_pct)}
                          </td>
                          <td className="py-3.5 px-4 text-right tabular-nums text-slate-700">
                            {r.major_delays}
                          </td>
                          <td className="py-3.5 px-4 text-slate-600 max-w-xs">
                            {r.recommendation}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )
      )}
    </div>
  )
}
