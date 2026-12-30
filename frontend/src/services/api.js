import axios from 'axios'

const RAW_BASE = import.meta.env.VITE_API_BASE_URL || ''
const API_BASE_URL = RAW_BASE.replace(/\/+$/, '')

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      'An unexpected network error occurred.'
    return Promise.reject(new Error(typeof message === 'string' ? message : JSON.stringify(message)))
  }
)

export const getHealth = () => api.get('/api/health').then((r) => r.data)

export const getDashboardStats = (params = {}) =>
  api.get('/api/dashboard/stats', { params }).then((r) => r.data)

export const getRidershipTrends = (params = {}) =>
  api.get('/api/dashboard/ridership-trends', { params }).then((r) => r.data)

export const getRoutes = (params = {}) =>
  api.get('/api/routes', { params }).then((r) => r.data)

export const getRouteDetail = (routeId) =>
  api.get(`/api/routes/${encodeURIComponent(routeId)}`).then((r) => r.data)

export const getTrips = (params = {}) =>
  api.get('/api/trips', { params }).then((r) => r.data)

export const getDelayAnalytics = (params = {}) =>
  api.get('/api/analytics/delays', { params }).then((r) => r.data)

export const uploadPipelineCsv = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api
    .post('/api/pipeline/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    })
    .then((r) => r.data)
}

export const runPipeline = (payload = { mode: 'replace', engine: 'pandas' }) =>
  api.post('/api/pipeline/run', payload, { timeout: 120000 }).then((r) => r.data)

export const getPipelineStatus = () =>
  api.get('/api/pipeline/status').then((r) => r.data)

export const getPipelineRun = (runId) =>
  api.get(`/api/pipeline/runs/${encodeURIComponent(runId)}`).then((r) => r.data)

export const getSampleCsvUrl = () => `${API_BASE_URL}/api/pipeline/sample-csv`

export const getRidershipReport = (params = {}) =>
  api.get('/api/reports/ridership', { params: { ...params, format: 'json' } }).then((r) => r.data)

export const getDelayReport = (params = {}) =>
  api.get('/api/reports/delays', { params: { ...params, format: 'json' } }).then((r) => r.data)

export const getRoutesReport = () =>
  api.get('/api/reports/routes', { params: { format: 'json' } }).then((r) => r.data)

export const downloadReportCsv = async (endpoint, params = {}, filename = 'report.csv') => {
  const response = await api.get(endpoint, {
    params: { ...params, format: 'csv' },
    responseType: 'blob',
  })
  const url = window.URL.createObjectURL(new Blob([response.data], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}
