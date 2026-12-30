import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Copy,
  Database,
  Download,
  FileSpreadsheet,
  Layers,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Terminal,
  Trash2,
  UploadCloud,
  XCircle,
} from 'lucide-react'
import {
  getPipelineStatus,
  getSampleCsvUrl,
  runPipeline,
  uploadPipelineCsv,
} from '../services/api'
import { ErrorBanner, LoadingState, StatusBadge } from '../components/UI'
import { useToast } from '../components/Toast'
import {
  formatBytes,
  formatDateTime,
  formatDurationMs,
  formatNumber,
} from '../utils/format'

export default function PipelinePage() {
  const { showToast } = useToast()
  const fileInputRef = useRef(null)

  const [statusData, setStatusData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadedInfo, setUploadedInfo] = useState(null)

  const [mode, setMode] = useState('replace')
  const [running, setRunning] = useState(false)
  const [selectedRun, setSelectedRun] = useState(null)

  const fetchStatus = useCallback(async () => {
    setError(null)
    try {
      const res = await getPipelineStatus()
      setStatusData(res)
      if (!selectedRun && res.latest_run) {
        setSelectedRun(res.latest_run)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [selectedRun])

  useEffect(() => {
    fetchStatus()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleFile = async (file) => {
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.csv')) {
      showToast('Please upload a valid .csv file.', 'error')
      return
    }
    setUploading(true)
    try {
      const res = await uploadPipelineCsv(file)
      setUploadedInfo(res)
      if (res.is_valid_schema) {
        showToast(
          `Uploaded "${res.filename}" (${formatNumber(res.row_count)} rows). Ready to execute ETL!`,
          'success'
        )
      } else {
        showToast(
          `Uploaded "${res.filename}", but required columns are missing.`,
          'error'
        )
      }
      fetchStatus()
    } catch (err) {
      showToast(err.message, 'error')
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files?.[0]
    handleFile(file)
  }

  const handleRunPipeline = async (datasetIdOverride = undefined) => {
    const targetDatasetId =
      datasetIdOverride !== undefined
        ? datasetIdOverride
        : uploadedInfo?.is_valid_schema
        ? uploadedInfo.dataset_id
        : null

    setRunning(true)
    try {
      const result = await runPipeline({
        dataset_id: targetDatasetId,
        mode,
        engine: 'pandas',
      })
      setSelectedRun(result)
      showToast(
        `Pipeline completed! Bronze: ${result.bronze_count} → Silver: ${result.silver_count} → Gold: ${result.gold_count} rows (${formatDurationMs(result.duration_ms)}).`,
        'success',
        6000
      )
      await fetchStatus()
    } catch (err) {
      showToast(err.message, 'error', 6000)
      await fetchStatus()
    } finally {
      setRunning(false)
    }
  }

  if (loading && !statusData) return <LoadingState label="Loading pipeline status..." />

  const latest = selectedRun || statusData?.latest_run
  const layers = statusData?.layer_counts || {
    bronze: 0,
    silver: 0,
    gold: 0,
    gold_daily: 0,
    gold_route: 0,
    gold_hourly: 0,
  }
  const report = latest?.quality_report_json || {}
  const rejectedSamples = report.rejected_samples || []

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onRetry={fetchStatus} />}

      {/* Medallion Architecture Stage Cards */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Layers className="h-4 w-4 text-sky-600" />
              Medallion Data Architecture (Live Layer Counts)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              End-to-end lineage persisted in database tables — click Execute Pipeline to refresh all layers.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge
              label={`Status: ${(statusData?.current_status || 'idle').toUpperCase()}`}
              variant={
                statusData?.current_status === 'completed'
                  ? 'success'
                  : statusData?.current_status === 'failed'
                  ? 'danger'
                  : 'info'
              }
            />
            <button
              onClick={fetchStatus}
              className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100"
              title="Refresh pipeline status"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-11 gap-4 items-stretch">
          {/* BRONZE */}
          <div className="md:col-span-3 rounded-xl border border-amber-300/70 bg-gradient-to-br from-amber-50 to-orange-50/40 p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-widest text-amber-800 bg-amber-200/60 px-2 py-0.5 rounded">
                  Bronze Layer
                </span>
                <Database className="h-4 w-4 text-amber-600" />
              </div>
              <div className="text-3xl font-bold text-slate-900 tabular-nums mt-3">
                {formatNumber(layers.bronze)}
              </div>
              <div className="text-xs font-medium text-amber-900/80 mt-0.5">
                Raw ingested records
              </div>
            </div>
            <p className="text-[11px] text-slate-600 mt-3 leading-relaxed">
              Verbatim CSV payloads stored in <code className="text-[10px] bg-white/80 px-1 rounded">bronze_records</code> for auditability and replay.
            </p>
          </div>

          <div className="hidden md:flex md:col-span-1 items-center justify-center">
            <ArrowRight className="h-6 w-6 text-slate-300" />
          </div>

          {/* SILVER */}
          <div className="md:col-span-3 rounded-xl border border-slate-300 bg-gradient-to-br from-slate-50 to-sky-50/40 p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-widest text-slate-700 bg-slate-200 px-2 py-0.5 rounded">
                  Silver Layer
                </span>
                <ShieldCheck className="h-4 w-4 text-sky-600" />
              </div>
              <div className="text-3xl font-bold text-slate-900 tabular-nums mt-3">
                {formatNumber(layers.silver)}
              </div>
              <div className="text-xs font-medium text-slate-700 mt-0.5">
                Cleaned & validated records
              </div>
            </div>
            <p className="text-[11px] text-slate-600 mt-3 leading-relaxed">
              Deduplicated, type-cast, standardized times/dates, imputed missing values, derived delay & load metrics.
            </p>
          </div>

          <div className="hidden md:flex md:col-span-1 items-center justify-center">
            <ArrowRight className="h-6 w-6 text-slate-300" />
          </div>

          {/* GOLD */}
          <div className="md:col-span-3 rounded-xl border border-teal-300/80 bg-gradient-to-br from-teal-50 to-emerald-50/40 p-4 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-widest text-teal-800 bg-teal-200/60 px-2 py-0.5 rounded">
                  Gold Layer
                </span>
                <Sparkles className="h-4 w-4 text-teal-600" />
              </div>
              <div className="text-3xl font-bold text-slate-900 tabular-nums mt-3">
                {formatNumber(layers.gold)}
              </div>
              <div className="text-xs font-medium text-teal-900/80 mt-0.5">
                Aggregated analytics rows
              </div>
            </div>
            <div className="text-[11px] text-slate-600 mt-3 space-y-0.5">
              <div>Daily: <strong>{layers.gold_daily}</strong> · Routes: <strong>{layers.gold_route}</strong> · Hourly: <strong>{layers.gold_hourly}</strong></div>
              <div>Powers dashboards, route KPIs & CSV reports.</div>
            </div>
          </div>
        </div>
      </div>

      {/* Upload & Execution Section */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Upload CSV Card */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200/80 shadow-card p-5 flex flex-col justify-between space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                1. Upload Transport CSV Dataset
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Required columns: <code className="text-[11px] bg-slate-100 px-1 rounded">trip_id</code>,{' '}
                <code className="text-[11px] bg-slate-100 px-1 rounded">route_id</code>,{' '}
                <code className="text-[11px] bg-slate-100 px-1 rounded">date</code>,{' '}
                <code className="text-[11px] bg-slate-100 px-1 rounded">departure_time</code>,{' '}
                <code className="text-[11px] bg-slate-100 px-1 rounded">passenger_count</code>, and{' '}
                <code className="text-[11px] bg-slate-100 px-1 rounded">arrival_time / delay</code>.
              </p>
            </div>
            <a
              href={getSampleCsvUrl()}
              download="transitflow_sample_demo.csv"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-medium text-slate-700"
            >
              <Download className="h-3.5 w-3.5" />
              Sample CSV
            </a>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`cursor-pointer rounded-xl border-2 border-dashed p-7 text-center transition-colors ${
              dragging
                ? 'border-sky-500 bg-sky-50'
                : 'border-slate-300 bg-slate-50/70 hover:border-sky-400 hover:bg-slate-50'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={(e) => handleFile(e.target.files?.[0])}
              className="hidden"
            />
            <UploadCloud
              className={`h-9 w-9 mx-auto mb-2 ${
                uploading ? 'text-sky-600 animate-bounce' : 'text-slate-400'
              }`}
            />
            <p className="text-sm font-semibold text-slate-800">
              {uploading
                ? 'Uploading & validating schema...'
                : 'Drop your CSV file here, or click to browse'}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Supports files up to 25 MB. Stored securely in PostgreSQL for cloud reliability.
            </p>
          </div>

          {/* Uploaded File Validation Preview */}
          {uploadedInfo && (
            <div
              className={`rounded-xl border p-4 space-y-3 text-xs ${
                uploadedInfo.is_valid_schema
                  ? 'border-emerald-200 bg-emerald-50/50'
                  : 'border-rose-200 bg-rose-50/50'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet
                    className={`h-4 w-4 ${
                      uploadedInfo.is_valid_schema ? 'text-emerald-600' : 'text-rose-600'
                    }`}
                  />
                  <span className="font-semibold text-slate-900">
                    {uploadedInfo.filename}
                  </span>
                  <span className="text-slate-500">
                    ({formatBytes(uploadedInfo.file_size_bytes)} ·{' '}
                    {formatNumber(uploadedInfo.row_count)} rows · {uploadedInfo.column_count} cols)
                  </span>
                </div>
                <StatusBadge
                  label={uploadedInfo.is_valid_schema ? 'Schema Valid' : 'Invalid Schema'}
                  variant={uploadedInfo.is_valid_schema ? 'success' : 'danger'}
                />
              </div>

              {uploadedInfo.missing_required_columns?.length > 0 && (
                <div className="text-rose-700 font-medium">
                  Missing required columns: {uploadedInfo.missing_required_columns.join(', ')}
                </div>
              )}

              <div className="grid grid-cols-3 gap-2.5 pt-1">
                <div className="bg-white rounded-lg border border-slate-200 p-2.5">
                  <div className="text-[10px] uppercase text-slate-500 font-semibold">
                    Missing Values
                  </div>
                  <div className="text-base font-bold text-amber-600 tabular-nums mt-0.5">
                    {formatNumber(uploadedInfo.total_missing_values)}
                  </div>
                </div>
                <div className="bg-white rounded-lg border border-slate-200 p-2.5">
                  <div className="text-[10px] uppercase text-slate-500 font-semibold">
                    Est. Duplicates
                  </div>
                  <div className="text-base font-bold text-sky-600 tabular-nums mt-0.5">
                    {formatNumber(uploadedInfo.estimated_duplicates)}
                  </div>
                </div>
                <div className="bg-white rounded-lg border border-slate-200 p-2.5">
                  <div className="text-[10px] uppercase text-slate-500 font-semibold">
                    Est. Invalid Rows
                  </div>
                  <div className="text-base font-bold text-rose-600 tabular-nums mt-0.5">
                    {formatNumber(uploadedInfo.estimated_invalid_rows)}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Execute Pipeline Panel */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200/80 shadow-card p-5 flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                2. Execute ETL Pipeline
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Runs Extract → Bronze → Clean/Validate/Impute → Silver → Gold Aggregation.
              </p>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Target Dataset
              </label>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs flex items-center justify-between gap-2">
                <span className="font-medium text-slate-800 truncate">
                  {uploadedInfo?.is_valid_schema
                    ? uploadedInfo.filename
                    : 'sample_data.csv (Synthetic Demo Dataset)'}
                </span>
                {uploadedInfo?.is_valid_schema && (
                  <button
                    onClick={() => setUploadedInfo(null)}
                    className="text-slate-400 hover:text-slate-700"
                    title="Switch back to sample dataset"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Write Mode
              </label>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { id: 'replace', label: 'Replace Layers', desc: 'Clean full refresh' },
                  { id: 'append', label: 'Append New', desc: 'Skip existing trip IDs' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setMode(opt.id)}
                    className={`p-2.5 rounded-lg border text-left transition-all ${
                      mode === opt.id
                        ? 'border-sky-500 bg-sky-50 ring-1 ring-sky-500/30'
                        : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="text-xs font-semibold text-slate-900">{opt.label}</div>
                    <div className="text-[11px] text-slate-500">{opt.desc}</div>
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="space-y-2.5 pt-2 border-t border-slate-100">
            <button
              onClick={() => handleRunPipeline()}
              disabled={running}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-sky-600 to-teal-600 hover:from-sky-700 hover:to-teal-700 text-white text-sm font-semibold shadow-sm disabled:opacity-60 transition-all"
            >
              {running ? (
                <>
                  <RefreshCw className="h-4 w-4 animate-spin" />
                  Processing Bronze → Silver → Gold...
                </>
              ) : (
                <>
                  <Play className="h-4 w-4 fill-current" />
                  Execute Pipeline
                </>
              )}
            </button>
            {uploadedInfo && !uploadedInfo.is_valid_schema && (
              <button
                onClick={() => handleRunPipeline(null)}
                disabled={running}
                className="w-full py-2 text-xs font-medium text-slate-600 hover:text-slate-900 underline"
              >
                Or re-run with default sample_data.csv
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Latest Execution Metrics */}
      {latest && (
        <div className="bg-white rounded-xl border border-slate-200/80 shadow-card p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Pipeline Execution Summary — {latest.source_filename}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Last executed: {formatDateTime(latest.completed_at || latest.started_at)} · Engine:{' '}
                <span className="font-medium uppercase">{latest.engine}</span> · Mode:{' '}
                <span className="capitalize">{latest.mode}</span>
              </p>
            </div>
            <StatusBadge
              label={latest.status.toUpperCase()}
              variant={latest.status === 'completed' ? 'success' : 'danger'}
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-slate-500">Ingested</div>
              <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
                {formatNumber(latest.records_ingested)}
              </div>
            </div>
            <div className="rounded-lg bg-emerald-50/60 border border-emerald-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-emerald-700 flex items-center gap-1">
                <CheckCircle2 className="h-3 w-3" /> Cleaned (Silver)
              </div>
              <div className="text-xl font-bold text-emerald-800 tabular-nums mt-1">
                {formatNumber(latest.silver_count)}
              </div>
            </div>
            <div className="rounded-lg bg-rose-50/60 border border-rose-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-rose-700 flex items-center gap-1">
                <XCircle className="h-3 w-3" /> Invalid Rejected
              </div>
              <div className="text-xl font-bold text-rose-800 tabular-nums mt-1">
                {formatNumber(latest.invalid_records)}
              </div>
            </div>
            <div className="rounded-lg bg-sky-50/60 border border-sky-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-sky-700 flex items-center gap-1">
                <Copy className="h-3 w-3" /> Duplicates Removed
              </div>
              <div className="text-xl font-bold text-sky-800 tabular-nums mt-1">
                {formatNumber(latest.duplicate_records)}
              </div>
            </div>
            <div className="rounded-lg bg-amber-50/60 border border-amber-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-amber-700 flex items-center gap-1">
                <AlertCircle className="h-3 w-3" /> Missing Imputed
              </div>
              <div className="text-xl font-bold text-amber-800 tabular-nums mt-1">
                {formatNumber(latest.missing_values_imputed)}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-[10px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                <Clock className="h-3 w-3" /> Duration
              </div>
              <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
                {formatDurationMs(latest.duration_ms)}
              </div>
            </div>
          </div>

          {latest.error_message && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
              <strong>Error:</strong> {latest.error_message}
            </div>
          )}

          {/* Rejected Records Sample */}
          {rejectedSamples.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                Sample Rejected Invalid Records ({rejectedSamples.length} shown)
              </h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden max-h-56 overflow-y-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 text-slate-500 sticky top-0 border-b border-slate-200">
                    <tr>
                      <th className="py-2 px-3">Row #</th>
                      <th className="py-2 px-3">Trip ID</th>
                      <th className="py-2 px-3">Route ID</th>
                      <th className="py-2 px-3">Date</th>
                      <th className="py-2 px-3">Rejection Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {rejectedSamples.map((s, idx) => (
                      <tr key={idx}>
                        <td className="py-2 px-3 tabular-nums text-slate-500">{s.row_number}</td>
                        <td className="py-2 px-3 font-mono text-[11px]">{s.trip_id}</td>
                        <td className="py-2 px-3">{s.route_id}</td>
                        <td className="py-2 px-3">{s.date}</td>
                        <td className="py-2 px-3 text-rose-700 font-medium">{s.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Execution History + PySpark Note */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200/80 shadow-card overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-900">
              Pipeline Execution History
            </h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2.5 px-4">Source File</th>
                  <th className="py-2.5 px-4">Mode</th>
                  <th className="py-2.5 px-4">Status</th>
                  <th className="py-2.5 px-4 text-right">Ingested</th>
                  <th className="py-2.5 px-4 text-right">Silver</th>
                  <th className="py-2.5 px-4 text-right">Dups / Bad</th>
                  <th className="py-2.5 px-4 text-right">Duration</th>
                  <th className="py-2.5 px-4">Executed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(statusData?.recent_runs || []).map((run) => (
                  <tr
                    key={run.id}
                    onClick={() => setSelectedRun(run)}
                    className={`cursor-pointer hover:bg-sky-50/50 ${
                      latest?.id === run.id ? 'bg-sky-50/70' : ''
                    }`}
                  >
                    <td className="py-2.5 px-4 font-medium text-slate-800 truncate max-w-[180px]">
                      {run.source_filename}
                    </td>
                    <td className="py-2.5 px-4 capitalize text-slate-600">{run.mode}</td>
                    <td className="py-2.5 px-4">
                      <StatusBadge
                        label={run.status}
                        variant={run.status === 'completed' ? 'success' : 'danger'}
                      />
                    </td>
                    <td className="py-2.5 px-4 text-right tabular-nums">{run.records_ingested}</td>
                    <td className="py-2.5 px-4 text-right tabular-nums font-medium">
                      {run.silver_count}
                    </td>
                    <td className="py-2.5 px-4 text-right tabular-nums text-slate-500">
                      {run.duplicate_records} / {run.invalid_records}
                    </td>
                    <td className="py-2.5 px-4 text-right tabular-nums">
                      {formatDurationMs(run.duration_ms)}
                    </td>
                    <td className="py-2.5 px-4 whitespace-nowrap text-slate-500">
                      {formatDateTime(run.started_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-4 bg-navy-900 text-slate-200 rounded-xl border border-slate-800 shadow-card p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-teal-400 text-xs font-semibold uppercase tracking-wider">
              <Terminal className="h-4 w-4" /> Distributed Engine (PySpark)
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              In-API uploads execute via the fast <strong>Pandas</strong> ETL engine. For large-scale
              batch processing, TransitFlow includes an equivalent standalone{' '}
              <strong>PySpark</strong> Medallion workflow producing partitioned Parquet layers.
            </p>
            <div className="bg-slate-950 rounded-lg border border-slate-800 p-3 font-mono text-[11px] text-sky-300 overflow-x-auto">
              python -m app.pipeline.pyspark_etl \<br />
              &nbsp;&nbsp;--input ../data/sample_data.csv \<br />
              &nbsp;&nbsp;--output ../data/spark_lake
            </div>
          </div>
          <div className="text-[11px] text-slate-400 border-t border-slate-800 pt-3">
            Runs in local Spark mode (<code className="text-slate-300">local[*]</code>). Azure
            Databricks is <strong>not</strong> connected by default.
          </div>
        </div>
      </div>
    </div>
  )
}
