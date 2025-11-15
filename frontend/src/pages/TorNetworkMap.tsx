import { useEffect, useState, useCallback } from 'react';
import { motion } from 'framer-motion';
import { useApi } from '@/hooks/useApi';
import { useHealthCheck } from '@/hooks/useHealthCheck';
import { useToast } from '@/contexts/ToastContext';
import api from '@/lib/api';
import NodeCard from '@/components/NodeCard';
import Card from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import ForceGraph from '@/components/charts/ForceGraph';

export default function TorNetworkMap() {
  const { request } = useApi();
  const { isHealthy, isChecking } = useHealthCheck();
  const { showToast } = useToast();
  const [nodes, setNodes] = useState<any[]>([]);
  const [filteredNodes, setFilteredNodes] = useState<any[]>([]);
  const [selectedType, setSelectedType] = useState<'all' | 'guard' | 'exit' | 'middle'>('all');
  const [loading, setLoading] = useState(true);
  const [ingesting, setIngesting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchNodes = useCallback(async () => {
    // Don't fetch if API is not healthy
    if (isHealthy === false) {
      setError('Backend API is offline. Please check if the backend is running.');
      setLoading(false);
      return;
    }

    // Wait if still checking
    if (isChecking) {
      return;
    }

    setLoading(true);
    setError(null);
    
    try {
      // Use direct api call for better error handling
      const response = await api.get('/tor/nodes', {
        params: { limit: 100 },
        timeout: 10000,
      });
      
      const data = response.data || [];
      
      setNodes(data);
      setFilteredNodes(data);
      
      if (!data || data.length === 0) {
        setError('No nodes found in database. The database might be empty.');
        showToast('info', 'No Tor nodes found. Click "Fetch Tor Network Data Now" to populate the database.');
      } else {
        // Only show success toast if we loaded a significant number of nodes
        if (data.length > 10) {
          // Don't show toast on every refresh, only on initial load
          if (nodes.length === 0) {
            showToast('success', `Loaded ${data.length} Tor nodes`);
          }
        }
      }
    } catch (err: any) {
      let errorMessage = 'Failed to fetch Tor nodes';
      
      if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        errorMessage = 'Backend connection timeout. Please check if the backend is running.';
      } else if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Cannot connect to backend. Please ensure the backend is running at http://localhost:8000';
      } else if (err.response?.data?.detail) {
        errorMessage = err.response.data.detail;
      } else if (err.message) {
        errorMessage = err.message;
      }
      
      setError(errorMessage);
      setNodes([]);
      setFilteredNodes([]);
      showToast('error', errorMessage);
    } finally {
      setLoading(false);
    }
  }, [isHealthy, isChecking, showToast]);

  useEffect(() => {
    fetchNodes();
    // Refresh nodes every 60 seconds only if API is healthy
    const interval = setInterval(() => {
      if (isHealthy !== false) {
        fetchNodes();
      }
    }, 60000);
    
    return () => clearInterval(interval);
  }, [fetchNodes, isHealthy]);

  const handleIngest = async () => {
    if (isHealthy === false) {
      showToast('error', 'Backend API is offline. Please start the backend first.');
      return;
    }

    setIngesting(true);
    setError(null);
    try {
      showToast('info', 'Fetching Tor network data... This may take a few moments.');
      
      // Use direct api call for better error handling
      const ingestResponse = await api.post('/tor/ingest', {}, { timeout: 60000 });
      const result = ingestResponse.data;
      
      // Wait a moment for database to update
      await new Promise(resolve => setTimeout(resolve, 1000));
      
      // Refresh nodes after ingestion
      const nodesResponse = await api.get('/tor/nodes', {
        params: { limit: 100 },
        timeout: 10000,
      });
      const data = nodesResponse.data || [];
      
      setNodes(data);
      setFilteredNodes(data);
      
      const nodeCount = result?.nodes_ingested || 0;
      if (nodeCount > 0) {
        showToast('success', `Successfully ingested ${nodeCount} Tor nodes!`);
        setError(null);
      } else if (data.length > 0) {
        showToast('warning', 'Ingestion completed. Found existing nodes in database.');
        setError(null);
      } else {
        showToast('warning', 'Ingestion completed but no nodes were found.');
        setError('No nodes found after ingestion. The Tor network data may be unavailable.');
      }
    } catch (err: any) {
      let errorMessage = 'Failed to ingest Tor data';
      
      if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        errorMessage = 'Request timed out. The backend may be slow or unresponsive.';
      } else if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Cannot connect to backend. Please ensure the backend is running.';
      } else if (err.response?.data?.detail) {
        errorMessage = err.response.data.detail;
      } else if (err.message) {
        errorMessage = err.message;
      }
      
      showToast('error', errorMessage);
      setError(errorMessage);
    } finally {
      setIngesting(false);
    }
  };

  useEffect(() => {
    if (selectedType === 'all') {
      setFilteredNodes(nodes);
    } else {
      const filterKey =
        selectedType === 'guard'
          ? 'is_guard'
          : selectedType === 'exit'
          ? 'is_exit'
          : 'is_middle';
      setFilteredNodes(nodes.filter((node) => node[filterKey]));
    }
  }, [selectedType, nodes]);

  // Prepare graph data - create a more realistic network topology
  const graphNodes = filteredNodes.slice(0, 50).map((node): { id: string; label: string; type: 'guard' | 'middle' | 'exit' } => ({
    id: node.fingerprint || `node-${node.id}`,
    label: node.nickname || node.fingerprint?.slice(0, 8) || `Node ${node.id}`,
    type: (node.is_guard ? 'guard' : node.is_exit ? 'exit' : 'middle') as 'guard' | 'middle' | 'exit',
  }));

  // Create links: guards connect to middles, middles connect to exits
  // Also create some interconnections for a more realistic topology
  const graphLinks: Array<{ source: string; target: string }> = [];
  const guards = graphNodes.filter(n => n.type === 'guard');
  const middles = graphNodes.filter(n => n.type === 'middle');
  const exits = graphNodes.filter(n => n.type === 'exit');

  // Connect guards to middles (each guard to 2-3 middles)
  guards.forEach((guard, idx) => {
    const middleCount = Math.min(3, middles.length);
    for (let i = 0; i < middleCount; i++) {
      const middleIdx = (idx * middleCount + i) % middles.length;
      if (middles[middleIdx]) {
        graphLinks.push({ source: guard.id, target: middles[middleIdx].id });
      }
    }
  });

  // Connect middles to exits (each middle to 1-2 exits)
  middles.forEach((middle, idx) => {
    const exitCount = Math.min(2, exits.length);
    for (let i = 0; i < exitCount; i++) {
      const exitIdx = (idx * exitCount + i) % exits.length;
      if (exits[exitIdx]) {
        graphLinks.push({ source: middle.id, target: exits[exitIdx].id });
      }
    }
  });

  // Add some interconnections between nodes of the same type for realism
  if (middles.length > 1) {
    for (let i = 0; i < Math.min(5, middles.length - 1); i++) {
      if (middles[i] && middles[i + 1]) {
        graphLinks.push({ source: middles[i].id, target: middles[i + 1].id });
      }
    }
  }

  return (
    <div className="container mx-auto p-6 space-y-6">
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <h1 className="text-4xl font-bold mb-2">Tor Network Map</h1>
        <p className="text-muted-foreground">
          Interactive visualization of Tor relay nodes
        </p>
      </motion.div>

      <div className="flex gap-2 mb-6 items-center justify-between">
        <div className="flex gap-2">
          {(['all', 'guard', 'middle', 'exit'] as const).map((type) => (
            <Button
              key={type}
              variant={selectedType === type ? 'default' : 'outline'}
              size="sm"
              onClick={() => setSelectedType(type)}
            >
              {type.charAt(0).toUpperCase() + type.slice(1)}
            </Button>
          ))}
        </div>
        {nodes.length > 0 && (
          <Button
            variant="outline"
            size="sm"
            onClick={handleIngest}
            disabled={ingesting}
          >
            {ingesting ? 'Refreshing...' : 'Refresh Data'}
          </Button>
        )}
      </div>

      <Card className="p-6">
        <h2 className="text-xl font-semibold mb-4">
          Network Graph
          {!loading && (
            <span className="ml-2 text-sm text-muted-foreground">
              ({graphNodes.length} nodes, {graphLinks.length} links)
            </span>
          )}
        </h2>
        <div className="w-full h-[600px] bg-secondary/20 rounded-lg overflow-hidden">
          {loading ? (
            <div className="flex flex-col items-center justify-center h-full gap-4">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
              <div className="space-y-2 text-center">
                <p className="text-muted-foreground">Loading network topology...</p>
                <p className="text-xs text-muted-foreground">
                  If this takes too long, check if the backend is running at {import.meta.env.VITE_API_URL || 'http://localhost:8000'}
                </p>
              </div>
            </div>
          ) : nodes.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full gap-4">
              <p className="text-muted-foreground text-center">
                {error || 'No nodes found in database.'}
              </p>
              <p className="text-sm text-muted-foreground text-center max-w-md">
                {error 
                  ? 'Please check if the backend is running and try again.'
                  : 'The Tor network data ingestion may not have run yet. The backend automatically fetches Tor relay data every 6 hours.'}
              </p>
              <Button
                onClick={handleIngest}
                disabled={ingesting}
                className="mt-4"
              >
                {ingesting ? 'Fetching Tor Data...' : 'Fetch Tor Network Data Now'}
              </Button>
            </div>
          ) : graphNodes.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <p className="text-muted-foreground">
                No nodes match the selected filter. Try selecting "All" or a different filter.
              </p>
            </div>
          ) : (
            <ForceGraph nodes={graphNodes} links={graphLinks} />
          )}
        </div>
      </Card>

      <div>
        <h2 className="text-2xl font-semibold mb-4">Node List ({filteredNodes.length})</h2>
        {filteredNodes.length === 0 ? (
          <Card className="p-6">
            <p className="text-muted-foreground text-center">
              No nodes to display. {nodes.length === 0 ? 'The database appears to be empty.' : 'Try selecting a different filter.'}
            </p>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredNodes.slice(0, 12).map((node) => (
              <NodeCard key={node.id} node={node} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

