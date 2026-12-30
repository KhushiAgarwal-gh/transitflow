import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  Calendar,
  CheckCircle2,
  Clock,
  Filter,
  Gauge,
  RefreshCw,
  Route as RouteIcon,
  RotateCcw,
  Users,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getDashboardStats, getRidershipTrends, getRoutes } from '../services/api'
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingState,
} from '../components/UI'
import {
  cleanParams,
  formatDateShort,
  formatDecimal,
  formatNumber,
  formatPct,
} from '../utils/format'

const PIE_COLORS = ['#0284C7', '#0D9488', '#2563EB', '#64748B', '#F59E0B']

const CustomTooltip = ({ active, payload, label, labelFormatter }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-slate-900 text-white rounded-lg shadow-xl border border-slate-700 px-3 py-2 text-xs">
      {label !== undefined && (
        <div className="font-semibold text-slate-200 mb-1">
          {labelFormatter ? labelFormatter(label) : label}
        </div>
      )}
      {payload.map((entry, idx) => (
        <div key={idx} className="flex items-center justify-between gap-4 py-0.5">
          <span className="flex items-center gap-1.5 text-slate-300">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: entry.color || entry.payload?.fill }}
            />
            {entry.name}
          </span>
          <span className="font-semibold tabular-nums">
            {typeof entry.value === 'number'
              ? entry.value.toLocaleString(undefined, { maximumFractionDigits: 2 })
              : entry.value}
          </span>
        </div>
      ))}
    </div>
  )
}

export default function OverviewPage() {
  const [routes, setRoutes] = useState([])
  const [filters, setFilters] = useState({
    start_date: '',
    end_date: '',
    route_id: 'ALL',
    granularity: 'daily',
  })
  const [stats, setStats] = useState(null)
  const [trends, setTrends] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getRoutes()
      .then((res) => setRoutes(res.items || []))
      .catch(() => {})
  }, [])

  const fetchData = useCallback(
    async (isManual = false) => {
      if (isManual) setRefreshing(true)
      else setLoading(true)
      setError(null)
      try {
        const baseParams = cleanParams({
          start_date: filters.start_date,
          end_date: filters.end_date,
          route_id: filters.route_id,
        })
        const [statsRes, trendsRes] = await Promise.all([
          getDashboardStats(baseParams),
          getRidershipTrends({ ...baseParams, granularity: filters.granularity }),
        ])
        setStats(statsRes)
        setTrends(trendsRes)
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
        setRefreshing(false)
      }
    },
    [filters]
  )

  useEffect(() => {
    fetchData()
  }, [fetchData])

  const resetFilters = () => {
    setFilters({ start_date: '', end_date: '', route_id: 'ALL', granularity: 'daily' })
  }

  const hasActiveFilters =
    filters.start_date || filters.end_date || filters.route_id !== 'ALL'

  if (loading && !stats) return <LoadingState label="Loading dashboard metrics..." />

  return (
    <div className="space-y-6">
      {/* Synthetic Demo Notice Banner */}
      {stats?.is_demo_data && (
        <div className="rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-2 w-2 rounded-full bg-amber-500" />
            <span>
              <strong>Synthetic Demo Dataset Active:</strong> Metrics currently reflect
              generated sample records ({stats.date_range?.min_date} to{' '}
              {stats.date_range?.max_date}). Upload your own CSV in{' '}
              <strong>Data Pipeline</strong> to analyze real transit agency data.
            </span>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-end gap-3 flex-1">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mr-1 pb-2.5">
              <Filter className="h-3.5 w-3.5" />
              Filters
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Start Date
              </label>
              <div className="relative">
                <Calendar className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5 pointer-events-none" />
                <input
                  type="date"
                  value={filters.start_date}
                  min={stats?.date_range?.min_date || undefined}
                  max={filters.end_date || stats?.date_range?.max_date || undefined}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, start_date: e.target.value }))
                  }
                  className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 outline-none"
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                End Date
              </label>
              <div className="relative">
                <Calendar className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5 pointer-events-none" />
                <input
                  type="date"
                  value={filters.end_date}
                  min={filters.start_date || stats?.date_range?.min_date || undefined}
                  max={stats?.date_range?.max_date || undefined}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, end_date: e.target.value }))
                  }
                  className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 outline-none"
                />
              </div>
            </div>
            <div className="min-w-[200px]">
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Route
              </label>
              <select
                value={filters.route_id}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, route_id: e.target.value }))
                }
                className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 outline-none"
              >
                <option value="ALL">All Routes ({routes.length})</option>
                {routes.map((r) => (
                  <option key={r.route_id} value={r.route_id}>
                    {r.route_id} — {r.route_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
              {['daily', 'monthly'].map((g) => (
                <button
                  key={g}
                  onClick={() => setFilters((f) => ({ ...f, granularity: g }))}
                  className={`px-3 py-1 text-xs font-medium rounded-md capitalize transition-colors ${
                    filters.granularity === g
                      ? 'bg-white text-slate-900 shadow-sm'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
            {hasActiveFilters && (
              <button
                onClick={resetFilters}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-100"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            )}
            <button
              onClick={() => fetchData(true)}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 disabled:opacity-60 transition-colors"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => fetchData(true)} />}

      {/* KPI Cards */}
      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6 gap-4">
          <KpiCard
            title="Total Passengers"
            value={formatNumber(stats.total_passengers)}
            subtitle={
              stats.busiest_route
                ? `Top: ${stats.busiest_route.route_id} (${formatNumber(stats.busiest_route.total_passengers)})`
                : 'No active trips'
            }
            icon={Users}
            accent="blue"
          />
          <KpiCard
            title="Total Trips"
            value={formatNumber(stats.total_trips)}
            subtitle={`${formatNumber(stats.on_time_trips)} on time · ${formatNumber(stats.delayed_trips)} delayed`}
            icon={Activity}
            accent="sky"
          />
          <KpiCard
            title="Total Routes"
            value={formatNumber(stats.total_routes)}
            subtitle={`Avg fleet load: ${formatPct(stats.avg_utilization_pct)}`}
            icon={RouteIcon}
            accent="teal"
          />
          <KpiCard
            title="Average Delay"
            value={`${formatDecimal(stats.avg_delay_min, 1)} min`}
            subtitle={
              stats.most_delayed_route
                ? `Highest: ${stats.most_delayed_route.route_id} (${stats.most_delayed_route.avg_delay_min}m)`
                : 'No delay data'
            }
            icon={Clock}
            accent={stats.avg_delay_min > 6 ? 'rose' : 'amber'}
          />
          <KpiCard
            title="On-Time Perf."
            value={formatPct(stats.on_time_performance_pct)}
            subtitle="Arrivals within 5 min threshold"
            icon={CheckCircle2}
            accent={stats.on_time_performance_pct >= 70 ? 'emerald' : 'amber'}
          />
          <KpiCard
            title="Avg Pax / Trip"
            value={formatDecimal(stats.avg_passengers_per_trip, 1)}
            subtitle={stats.peak_hour ? `Peak hour: ${stats.peak_hour}` : 'No peak data'}
            icon={Gauge}
            accent="slate"
          />
        </div>
      )}

      {stats && stats.total_trips === 0 ? (
        <EmptyState
          title="No trips match the selected filters"
          description="Try widening the date range or selecting All Routes."
        />
      ) : (
        trends && (
          <>
            {/* Row 1: Ridership Trend & Passenger Distribution */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <ChartCard
                title={`${filters.granularity === 'monthly' ? 'Monthly' : 'Daily'} Ridership Trend`}
                subtitle="Total passenger boardings over time"
                className="lg:col-span-2"
              >
                <div className="h-[300px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={trends.ridership_trend}
                      margin={{ top: 8, right: 12, left: 0, bottom: 4 }}
                    >
                      <defs>
                        <linearGradient id="paxGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#0284C7" stopOpacity={0.22} />
                          <stop offset="95%" stopColor="#0284C7" stopOpacity={0.01} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="period"
                        tickFormatter={formatDateShort}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={{ stroke: '#E2E8F0' }}
                        minTickGap={22}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<CustomTooltip labelFormatter={formatDateShort} />} />
                      <Area
                        type="monotone"
                        dataKey="passengers"
                        name="Passengers"
                        stroke="#0284C7"
                        strokeWidth={2.2}
                        fillOpacity={1}
                        fill="url(#paxGrad)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Passenger Distribution"
                subtitle="Share of total ridership by transit mode"
              >
                <div className="h-[300px] w-full flex flex-col">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={trends.passenger_distribution}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="46%"
                        innerRadius={62}
                        outerRadius={94}
                        paddingAngle={3}
                      >
                        {trends.passenger_distribution.map((_entry, idx) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip content={<CustomTooltip />} />
                      <Legend
                        verticalAlign="bottom"
                        iconType="circle"
                        iconSize={8}
                        wrapperStyle={{ fontSize: 12, color: '#475569' }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            {/* Row 2: Route-wise Passengers & Peak Travel Hours */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <ChartCard
                title="Route-Wise Passenger Volume"
                subtitle="Total ridership across active routes"
              >
                <div className="h-[300px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={trends.route_passengers}
                      margin={{ top: 8, right: 12, left: 0, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="route_id"
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={{ stroke: '#E2E8F0' }}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<CustomTooltip />} />
                      <Bar
                        dataKey="total_passengers"
                        name="Passengers"
                        fill="#2563EB"
                        radius={[6, 6, 0, 0]}
                        maxBarSize={42}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Peak Travel Hours"
                subtitle="Hourly boarding demand across departure windows"
              >
                <div className="h-[300px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={trends.peak_hours}
                      margin={{ top: 8, right: 12, left: 0, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="label"
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={{ stroke: '#E2E8F0' }}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<CustomTooltip />} />
                      <Bar
                        dataKey="passengers"
                        name="Passengers"
                        fill="#0D9488"
                        radius={[6, 6, 0, 0]}
                        maxBarSize={36}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>

            {/* Row 3: Delay Trends & Vehicle Utilization */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <ChartCard
                title="Delay Trends"
                subtitle={`Average delay (min) & on-time performance (${filters.granularity})`}
              >
                <div className="h-[290px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={trends.delay_trends}
                      margin={{ top: 8, right: 12, left: 0, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis
                        dataKey="period"
                        tickFormatter={formatDateShort}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={{ stroke: '#E2E8F0' }}
                        minTickGap={22}
                      />
                      <YAxis
                        yAxisId="left"
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={false}
                        unit="m"
                      />
                      <YAxis
                        yAxisId="right"
                        orientation="right"
                        domain={[0, 100]}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        tickLine={false}
                        axisLine={false}
                        unit="%"
                      />
                      <Tooltip content={<CustomTooltip labelFormatter={formatDateShort} />} />
                      <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                      <Line
                        yAxisId="left"
                        type="monotone"
                        dataKey="avg_delay_min"
                        name="Avg Delay (min)"
                        stroke="#E11D48"
                        strokeWidth={2}
                        dot={false}
                      />
                      <Line
                        yAxisId="right"
                        type="monotone"
                        dataKey="on_time_pct"
                        name="On-Time %"
                        stroke="#0D9488"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <ChartCard
                title="Vehicle Capacity Utilization"
                subtitle="Average passenger load factor (%) per route"
                action={
                  <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                    <BarChart3 className="h-3.5 w-3.5" /> % of seats
                  </span>
                }
              >
                <div className="h-[290px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={trends.vehicle_utilization}
                      layout="vertical"
                      margin={{ top: 4, right: 16, left: 6, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tick={{ fontSize: 11, fill: '#64748B' }}
                        unit="%"
                        tickLine={false}
                        axisLine={{ stroke: '#E2E8F0' }}
                      />
                      <YAxis
                        type="category"
                        dataKey="route_id"
                        width={56}
                        tick={{ fontSize: 11, fill: '#334155', fontWeight: 500 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<CustomTooltip />} />
                      <Bar
                        dataKey="utilization_pct"
                        name="Utilization %"
                        fill="#0284C7"
                        radius={[0, 5, 5, 0]}
                        barSize={16}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>
          </>
        )
      )}
    </div>
  )
}
