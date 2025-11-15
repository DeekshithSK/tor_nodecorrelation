import { useEffect, useState, useRef } from 'react';
import { motion } from 'framer-motion';
import { Activity, Upload, Database, AlertCircle, Wifi, WifiOff, CheckCircle2, XCircle } from 'lucide-react';
import { useApi } from '@/hooks/useApi';
import { useWebSocketContext } from '@/contexts/WebSocketContext';
import { useHealthCheck } from '@/hooks/useHealthCheck';
import { useToast } from '@/contexts/ToastContext';
import Card from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import { useNavigate } from 'react-router-dom';

export default function DashboardHome() {
  const { request } = useApi();
  const { isConnected } = useWebSocketContext();
  const { isHealthy, isChecking } = useHealthCheck();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    nodeCount: 0,
    lastUpdate: null as string | null,
    flowsUploaded: 0,
    activeCorrelations: 0,
  });
  const [apiStatus, setApiStatus] = useState<'online' | 'offline' | 'checking'>('checking');
  const prevApiStatusRef = useRef<'online' | 'offline' | 'checking'>('checking');

  // Update API status based on health check
  useEffect(() => {
    if (isChecking) {
      setApiStatus('checking');
    } else if (isHealthy === true) {
      const prevStatus = prevApiStatusRef.current;
      setApiStatus('online');
      if (prevStatus === 'offline' || prevStatus === 'checking') {
        showToast('success', 'Backend API is now online');
      }
      prevApiStatusRef.current = 'online';
    } else {
      const prevStatus = prevApiStatusRef.current;
      setApiStatus('offline');
      if (prevStatus === 'online' || (prevStatus === 'checking' && !isChecking)) {
        showToast('error', 'Backend API is offline. Please check if the backend is running.');
      }
      prevApiStatusRef.current = 'offline';
    }
  }, [isHealthy, isChecking, showToast]);

  useEffect(() => {
    const fetchStats = async () => {
      // Only fetch if API is healthy
      if (isHealthy === false) {
        return;
      }

        try {
          // Try to fetch from stats endpoint first
          try {
            const statsData = await request('get', '/flow/stats');
            const newStats = {
              nodeCount: statsData.node_count || 0,
              lastUpdate: null as string | null,
              flowsUploaded: statsData.flows_uploaded || 0,
              activeCorrelations: statsData.active_correlations || 0,
            };
            
            // Also fetch nodes to get last update time
            try {
              const nodes = await request('get', '/tor/nodes?limit=100');
              if (nodes && nodes.length > 0) {
                const sortedNodes = nodes.sort((a: any, b: any) => {
                  const aTime = a.last_seen ? new Date(a.last_seen).getTime() : 0;
                  const bTime = b.last_seen ? new Date(b.last_seen).getTime() : 0;
                  return bTime - aTime;
                });
                if (sortedNodes[0]?.last_seen) {
                  newStats.lastUpdate = sortedNodes[0].last_seen;
                }
              }
            } catch (err) {
              // Silently handle - last update is optional
            }
            
            setStats(newStats);
          } catch (err) {
            // Fallback to individual endpoints
            try {
              const nodes = await request('get', '/tor/nodes?limit=1000');
              const nodeCount = nodes?.length || 0;
              
              // Get last update time from nodes
              let lastUpdate: string | null = null;
              if (nodes && nodes.length > 0) {
                const sortedNodes = nodes.sort((a: any, b: any) => {
                  const aTime = a.last_seen ? new Date(a.last_seen).getTime() : 0;
                  const bTime = b.last_seen ? new Date(b.last_seen).getTime() : 0;
                  return bTime - aTime;
                });
                if (sortedNodes[0]?.last_seen) {
                  lastUpdate = sortedNodes[0].last_seen;
                }
              }
              
              let flowsUploaded = 0;
              try {
                const entryFlows = await request('get', '/flow/entry-flows?limit=1000');
                const exitFlows = await request('get', '/flow/exit-flows?limit=1000');
                flowsUploaded = (entryFlows?.length || 0) + (exitFlows?.length || 0);
              } catch (err) {
                // Silently handle
              }
              
              setStats({
                nodeCount,
                lastUpdate,
                flowsUploaded,
                activeCorrelations: 0,
              });
            } catch (err) {
              // Backend may be down - keep previous stats
            }
          }
        } catch (err: any) {
          // Backend may not be running - keep previous stats
        }
    };

    fetchStats();
    // Refresh stats every 30 seconds
    const interval = setInterval(fetchStats, 30000);
    return () => clearInterval(interval);
  }, [request, isHealthy]);

  return (
    <div className="container mx-auto p-6 space-y-6">
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <h1 className="text-4xl font-bold mb-2">Tor Correlation Dashboard</h1>
        <p className="text-muted-foreground">
          Forensic analysis platform for correlating Tor network traffic
        </p>
      </motion.div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-muted-foreground mb-1">Tor Nodes</p>
              <p className="text-2xl font-bold">{stats.nodeCount}</p>
            </div>
            <Database className="w-8 h-8 text-primary" />
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-muted-foreground mb-1">Last Update</p>
              <p className="text-sm font-medium">
                {stats.lastUpdate
                  ? new Date(stats.lastUpdate).toLocaleString()
                  : 'Never'}
              </p>
            </div>
            <Activity className="w-8 h-8 text-green-400" />
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-muted-foreground mb-1">Flows Uploaded</p>
              <p className="text-2xl font-bold">{stats.flowsUploaded}</p>
            </div>
            <Upload className="w-8 h-8 text-blue-400" />
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-muted-foreground mb-1">Active Correlations</p>
              <p className="text-2xl font-bold">{stats.activeCorrelations}</p>
            </div>
            <AlertCircle className="w-8 h-8 text-yellow-400" />
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-8">
        <Card className="p-6">
          <h2 className="text-xl font-semibold mb-4">Quick Actions</h2>
          <div className="space-y-3">
            <Button
              className="w-full"
              onClick={() => navigate('/correlation')}
            >
              Upload & Run Correlation
            </Button>
            <Button
              variant="outline"
              className="w-full"
              onClick={() => navigate('/network')}
            >
              View Network Map
            </Button>
            <Button
              variant="outline"
              className="w-full"
              onClick={() => navigate('/reports')}
            >
              View Reports
            </Button>
          </div>
        </Card>

        <Card className="p-6">
          <h2 className="text-xl font-semibold mb-4">System Status</h2>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm">API Status</span>
              <div className="flex items-center gap-2">
                {apiStatus === 'online' ? (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-green-400" />
                    <span className="text-sm text-green-400">Online</span>
                  </>
                ) : apiStatus === 'offline' ? (
                  <>
                    <XCircle className="w-4 h-4 text-red-400" />
                    <span className="text-sm text-red-400">Offline</span>
                    {import.meta.env.DEV && (
                      <span className="text-xs text-gray-500 ml-1">
                        ({import.meta.env.VITE_API_URL || 'http://localhost:8000'})
                      </span>
                    )}
                  </>
                ) : (
                  <>
                    <Activity className="w-4 h-4 text-yellow-400 animate-pulse" />
                    <span className="text-sm text-yellow-400">Checking...</span>
                  </>
                )}
              </div>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm">Database</span>
              <span className={`text-sm ${isHealthy ? 'text-green-400' : 'text-gray-400'}`}>
                {isHealthy ? 'Connected' : 'Unknown'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm">ML Service</span>
              <span className="text-sm text-yellow-400">Mock</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm">WebSocket</span>
              <div className="flex items-center gap-2">
                {isConnected ? (
                  <>
                    <Wifi className="w-4 h-4 text-green-400" />
                    <span className="text-sm text-green-400">Connected</span>
                  </>
                ) : (
                  <>
                    <WifiOff className="w-4 h-4 text-red-400" />
                    <span className="text-sm text-red-400">Disconnected</span>
                  </>
                )}
              </div>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

