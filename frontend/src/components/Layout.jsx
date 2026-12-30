import React, { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  Activity,
  ClockAlert,
  Database,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  ListOrdered,
  Menu,
  Route as RouteIcon,
  TrainFront,
  X,
} from 'lucide-react'
import { getHealth } from '../services/api'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/routes', label: 'Route Analytics', icon: RouteIcon },
  { to: '/trips', label: 'Trip Management', icon: ListOrdered },
  { to: '/delays', label: 'Delay Analytics', icon: ClockAlert },
  { to: '/pipeline', label: 'Data Pipeline', icon: GitBranch },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
]

const PAGE_META = {
  '/': {
    title: 'Overview Dashboard',
    subtitle: 'System-wide ridership, route performance, delay KPIs, and peak-hour trends',
  },
  '/routes': {
    title: 'Route Analytics',
    subtitle: 'Compare corridor ridership, on-time reliability, capacity utilization, and trip profiles',
  },
  '/trips': {
    title: 'Trip Management',
    subtitle: 'Search, filter, sort, and inspect validated public transport trip records',
  },
  '/delays': {
    title: 'Delay Analytics',
    subtitle: 'Identify bottlenecks, delay distributions, daily trends, and routes needing action',
  },
  '/pipeline': {
    title: 'Data Pipeline (Medallion ETL)',
    subtitle: 'Upload CSV datasets, validate quality, and execute Bronze → Silver → Gold processing',
  },
  '/reports': {
    title: 'Reports & Exports',
    subtitle: 'Generate route performance, ridership, and delay reports with CSV export',
  },
}

export default function Layout({ children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [health, setHealth] = useState({ status: 'checking', dialect: '...', trips: 0 })
  const location = useLocation()

  useEffect(() => {
    let mounted = true
    getHealth()
      .then((res) => {
        if (mounted) {
          setHealth({
            status: res.status,
            dialect: res.database_dialect === 'postgresql' ? 'PostgreSQL' : 'SQLite (Local)',
            trips: res.counts?.trips ?? 0,
          })
        }
      })
      .catch(() => {
        if (mounted) setHealth({ status: 'offline', dialect: 'Disconnected', trips: 0 })
      })
    return () => {
      mounted = false
    }
  }, [location.pathname])

  const meta = PAGE_META[location.pathname] || PAGE_META['/']

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-navy-900 text-slate-300">
      {/* Brand */}
      <div className="flex items-center justify-between px-5 h-16 border-b border-slate-800/80">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-sky-500 to-teal-500 flex items-center justify-center shadow-sm">
            <TrainFront className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-base font-bold text-white tracking-tight leading-none">
              TransitFlow
            </div>
            <div className="text-[10px] font-medium text-teal-400 uppercase tracking-widest mt-1">
              Transit Analytics
            </div>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden text-slate-400 hover:text-white p-1"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
        <div className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Analytics Platform
        </div>
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all border ${
                isActive
                  ? 'bg-sky-500/15 text-sky-300 border-sky-500/30 shadow-sm'
                  : 'text-slate-300 border-transparent hover:bg-slate-800/70 hover:text-white'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Bottom System Status Card */}
      <div className="p-4 border-t border-slate-800/80">
        <div className="rounded-xl bg-slate-800/60 border border-slate-700/60 p-3.5 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              System Status
            </span>
            <span
              className={`inline-flex items-center gap-1.5 text-[11px] font-medium ${
                health.status === 'healthy'
                  ? 'text-emerald-400'
                  : health.status === 'offline'
                  ? 'text-rose-400'
                  : 'text-amber-400'
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health.status === 'healthy'
                    ? 'bg-emerald-400'
                    : health.status === 'offline'
                    ? 'bg-rose-400'
                    : 'bg-amber-400 animate-pulse'
                }`}
              />
              {health.status === 'healthy'
                ? 'API Online'
                : health.status === 'offline'
                ? 'API Offline'
                : 'Checking'}
            </span>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span className="flex items-center gap-1.5 text-slate-400">
              <Database className="h-3.5 w-3.5" /> Engine
            </span>
            <span className="font-medium">{health.dialect}</span>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span className="flex items-center gap-1.5 text-slate-400">
              <Activity className="h-3.5 w-3.5" /> Gold Trips
            </span>
            <span className="font-medium tabular-nums">
              {health.trips.toLocaleString()}
            </span>
          </div>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 z-30 shadow-xl">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative w-64 max-w-[80vw] h-full shadow-2xl z-50">
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-20 bg-white/95 backdrop-blur border-b border-slate-200/80 h-16 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-base sm:text-lg font-bold text-slate-900 truncate leading-tight">
                {meta.title}
              </h1>
              <p className="text-xs text-slate-500 truncate hidden sm:block">
                {meta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-sky-50 text-sky-700 border border-sky-200/80">
              <span className="h-1.5 w-1.5 rounded-full bg-sky-500" />
              Medallion Architecture
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1600px] w-full mx-auto animate-fade-in">
          {children}
        </main>
      </div>
    </div>
  )
}
