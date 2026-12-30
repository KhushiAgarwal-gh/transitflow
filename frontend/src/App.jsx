import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { ToastProvider } from './components/Toast'
import OverviewPage from './pages/OverviewPage'
import RoutesPage from './pages/RoutesPage'
import TripsPage from './pages/TripsPage'
import DelaysPage from './pages/DelaysPage'
import PipelinePage from './pages/PipelinePage'
import ReportsPage from './pages/ReportsPage'

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/routes" element={<RoutesPage />} />
            <Route path="/trips" element={<TripsPage />} />
            <Route path="/delays" element={<DelaysPage />} />
            <Route path="/pipeline" element={<PipelinePage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ToastProvider>
  )
}
