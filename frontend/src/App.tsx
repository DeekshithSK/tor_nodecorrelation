import { BrowserRouter, Routes, Route, Navigate, Link } from 'react-router-dom';
import { AnimatePresence } from 'framer-motion';
import { WebSocketProvider } from './contexts/WebSocketContext';
import { ToastProvider } from './contexts/ToastContext';
import DashboardHome from './pages/DashboardHome';
import TorNetworkMap from './pages/TorNetworkMap';
import CorrelationResults from './pages/CorrelationResults';
import ForensicReport from './pages/ForensicReport';
import './styles/globals.css';

function App() {
  return (
    <ToastProvider>
      <WebSocketProvider>
        <BrowserRouter
        future={{
          v7_startTransition: true,
          v7_relativeSplatPath: true,
        }}
      >
        <div className="min-h-screen bg-background">
        <nav className="border-b border-border glass">
          <div className="container mx-auto px-6 py-4">
            <div className="flex items-center justify-between">
              <Link to="/" className="text-xl font-bold hover:text-primary transition-colors">
                Tor Correlation System
              </Link>
              <div className="flex gap-4">
                <Link to="/" className="text-sm hover:text-primary transition-colors">
                  Dashboard
                </Link>
                <Link to="/network" className="text-sm hover:text-primary transition-colors">
                  Network
                </Link>
                <Link to="/correlation" className="text-sm hover:text-primary transition-colors">
                  Correlation
                </Link>
                <Link to="/reports" className="text-sm hover:text-primary transition-colors">
                  Reports
                </Link>
              </div>
            </div>
          </div>
        </nav>

        <AnimatePresence mode="wait">
          <Routes>
            <Route path="/" element={<DashboardHome />} />
            <Route path="/network" element={<TorNetworkMap />} />
            <Route path="/correlation" element={<CorrelationResults />} />
            <Route path="/reports" element={<ForensicReport />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AnimatePresence>
      </div>
      </BrowserRouter>
      </WebSocketProvider>
    </ToastProvider>
  );
}

export default App;

