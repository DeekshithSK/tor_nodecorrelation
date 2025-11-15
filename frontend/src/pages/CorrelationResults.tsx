import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Play } from 'lucide-react';
import { useCorrelation } from '@/hooks/useCorrelation';
import { useWebSocketContext } from '@/contexts/WebSocketContext';
import { useApi } from '@/hooks/useApi';
import UploadBox from '@/components/UploadBox';
import Button from '@/components/ui/Button';
import Card from '@/components/ui/Card';
import ScoreGauge from '@/components/ScoreGauge';
import StatusBadge from '@/components/StatusBadge';
import HeatmapChart from '@/components/charts/HeatmapChart';
import TimelineChart from '@/components/charts/TimelineChart';
import NetworkPath from '@/components/charts/NetworkPath';
import { Download } from 'lucide-react';

export default function CorrelationResults() {
  const {
    uploadEntryFlow,
    uploadExitFlow,
    runCorrelation,
    getResults,
    correlationId,
    loading,
  } = useCorrelation();
  const { request } = useApi();
  const { lastMessage, isConnected } = useWebSocketContext();

  const [entryFlowId, setEntryFlowId] = useState<number | null>(null);
  const [exitFlowId, setExitFlowId] = useState<number | null>(null);
  const [results, setResults] = useState<any>(null);
  const [status, setStatus] = useState<string>('idle');
  const [nodeDetails, setNodeDetails] = useState<Record<number, any>>({});
  const similarityHeatmapData =
    results?.ml_similarity_matrix?.flatMap((row: number[], rowIdx: number) =>
      row.map((value: number, colIdx: number) => ({
        entry: rowIdx,
        exit: colIdx,
        value,
      })),
    ) || [];

  // Load correlation ID from localStorage on mount
  useEffect(() => {
    const savedCorrelationId = localStorage.getItem('lastCorrelationId');
    if (savedCorrelationId && !correlationId) {
      const id = parseInt(savedCorrelationId);
      if (id) {
        fetchResultsById(id);
      }
    }
  }, []);

  // Save correlation ID when it changes
  useEffect(() => {
    if (correlationId) {
      localStorage.setItem('lastCorrelationId', correlationId.toString());
      fetchResults();
      // Poll for results every 2 seconds if status is running
      if (status === 'running') {
        const pollInterval = setInterval(() => {
          fetchResults();
        }, 2000);
        return () => clearInterval(pollInterval);
      }
    }
  }, [correlationId, status]);

  useEffect(() => {
    if (lastMessage) {
      setStatus(lastMessage.event);
      if (lastMessage.event === 'REPORT_READY' && correlationId) {
        // Wait a bit for database to be ready
        setTimeout(() => {
          fetchResults();
        }, 1000);
      } else if (lastMessage.event === 'SCORING_DONE' && correlationId) {
        // Also fetch when scoring is done
        setTimeout(() => {
          fetchResults();
        }, 500);
      }
    }
  }, [lastMessage, correlationId]);

  const fetchResultsById = async (id: number) => {
    try {
      const data = await getResults(id);
      setResults(data);
      
      // Fetch node details for top results
      if (data?.results && data.results.length > 0) {
        const nodeIds = new Set<number>();
        data.results.forEach((r: any) => {
          if (r.entry_node_id) nodeIds.add(r.entry_node_id);
          if (r.exit_node_id) nodeIds.add(r.exit_node_id);
        });
        
        const details: Record<number, any> = {};
        // Fetch all unique nodes (up to 20 to cover all top results)
        for (const nodeId of Array.from(nodeIds).slice(0, 20)) {
          try {
            const node = await request('get', `/tor/node/${nodeId}`);
            details[nodeId] = node;
          } catch (err) {
            // Silently handle errors - node might not exist
            if (import.meta.env.DEV) {
              console.error(`Error fetching node ${nodeId}:`, err);
            }
          }
        }
        setNodeDetails(details);
      }
    } catch (err) {
      console.error('Error fetching results:', err);
    }
  };

  const fetchResults = async () => {
    if (!correlationId) return;
    await fetchResultsById(correlationId);
  };

  const handleEntryUpload = async (file: File) => {
    const response = await uploadEntryFlow(file);
    setEntryFlowId(response.id);
  };

  const handleExitUpload = async (file: File) => {
    const response = await uploadExitFlow(file);
    setExitFlowId(response.id);
  };

  const handleRunCorrelation = async () => {
    if (!entryFlowId || !exitFlowId) return;
    setStatus('running');
    setResults(null); // Clear previous results
    try {
      const response = await runCorrelation(entryFlowId, exitFlowId);
      // Poll for results if correlation completes
      if (response?.correlation_id) {
        // Start polling for results
        let pollCount = 0;
        const maxPolls = 30; // Poll for up to 60 seconds (30 * 2s)
        const pollInterval = setInterval(async () => {
          pollCount++;
          try {
            const data = await getResults(response.correlation_id);
            if (data?.status === 'completed' && data?.results && data.results.length > 0) {
              clearInterval(pollInterval);
              setStatus('completed');
              await fetchResultsById(response.correlation_id);
            } else if (data?.status === 'failed') {
              clearInterval(pollInterval);
              setStatus('failed');
            } else if (pollCount >= maxPolls) {
              clearInterval(pollInterval);
              // Try one last time
              await fetchResultsById(response.correlation_id);
            }
          } catch (err) {
            console.error('Error polling for results:', err);
            if (pollCount >= maxPolls) {
              clearInterval(pollInterval);
            }
          }
        }, 2000);
      }
    } catch (err) {
      console.error('Correlation error:', err);
      setStatus('failed');
    }
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <h1 className="text-4xl font-bold mb-2">Correlation Analysis</h1>
        <p className="text-muted-foreground">
          Upload entry and exit flows to run correlation analysis
        </p>
      </motion.div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <UploadBox
          title="Entry Flow"
          description="Upload entry flow file (CSV, JSON, PCAP)"
          onUpload={handleEntryUpload}
          acceptedTypes=".csv,.json,.pcap,.pcapng,text/csv,application/json"
          disabled={loading}
        />
        <UploadBox
          title="Exit Flow"
          description="Upload exit flow file (CSV, JSON, PCAP)"
          onUpload={handleExitUpload}
          acceptedTypes=".csv,.json,.pcap,.pcapng,text/csv,application/json"
          disabled={loading}
        />
      </div>

      {entryFlowId && exitFlowId && (
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-xl font-semibold">Ready to Run</h2>
              <p className="text-sm text-muted-foreground">
                Entry Flow ID: {entryFlowId} | Exit Flow ID: {exitFlowId}
              </p>
            </div>
            <Button
              onClick={handleRunCorrelation}
              disabled={loading || status === 'running'}
            >
              <Play className="w-4 h-4 mr-2" />
              Run Correlation
            </Button>
          </div>

          {status !== 'idle' && (
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <StatusBadge status={status} />
                {isConnected && (
                  <span className="text-xs text-muted-foreground">WebSocket connected</span>
                )}
              </div>
              {correlationId && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => fetchResults()}
                  disabled={loading}
                >
                  Refresh Results
                </Button>
              )}
            </div>
          )}
        </Card>
      )}

      {correlationId && !results && status !== 'idle' && status !== 'running' && (
        <Card className="p-6">
          <div className="text-center space-y-4">
            <p className="text-muted-foreground">
              {status === 'completed' 
                ? 'Results are being processed. Click "Refresh Results" to load them.'
                : 'No results available yet. The correlation may still be processing.'}
            </p>
            <Button onClick={() => fetchResults()} disabled={loading}>
              Load Results
            </Button>
          </div>
        </Card>
      )}

      {results && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-6"
        >
          <Card className="p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-semibold">Results</h2>
              {correlationId && (
                <Button
                  onClick={() => {
                    window.open(`http://localhost:8000/report/generate?id=${correlationId}`, '_blank');
                  }}
                  variant="outline"
                >
                  <Download className="w-4 h-4 mr-2" />
                  Download Forensic Report
                </Button>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
              {results.results?.[0] && (
                <>
                  <ScoreGauge
                    score={results.results[0].final_score || 0}
                    label="Top Confidence"
                    size="lg"
                  />
                  <ScoreGauge
                    score={results.results[0].ml_similarity || 0}
                    label="ML Similarity"
                    size="lg"
                  />
                  <ScoreGauge
                    score={results.results[0].timing_score || 0}
                    label="Timing Alignment"
                    size="lg"
                  />
                </>
              )}
            </div>

            {/* Network Path Visualization for Top Result */}
            {results.results?.[0] && (
              <Card className="p-4 mb-6">
                <h3 className="font-semibold mb-4">Most Probable Network Path (Guard → Middle → Exit)</h3>
                <div className="flex items-center justify-center bg-secondary/20 rounded-lg p-4">
                  <NetworkPath
                    guard={{
                      id: `guard-${results.results[0].entry_node_id}`,
                      label: nodeDetails[results.results[0].entry_node_id]?.nickname || 
                             nodeDetails[results.results[0].entry_node_id]?.fingerprint?.slice(0, 8) || 
                             `Guard ${results.results[0].entry_node_id || 'N/A'}`,
                      type: 'guard',
                      ip: nodeDetails[results.results[0].entry_node_id]?.ip_address,
                      country: nodeDetails[results.results[0].entry_node_id]?.country,
                    }}
                    middle={{
                      id: 'middle-1',
                      label: 'Middle Node',
                      type: 'middle',
                    }}
                    exit={{
                      id: `exit-${results.results[0].exit_node_id || 'N/A'}`,
                      label: results.results[0].exit_node_id 
                        ? (nodeDetails[results.results[0].exit_node_id]?.nickname || 
                           nodeDetails[results.results[0].exit_node_id]?.fingerprint?.slice(0, 8) || 
                           `Exit ${results.results[0].exit_node_id}`)
                        : 'Exit Node',
                      type: 'exit',
                      ip: results.results[0].exit_node_id ? nodeDetails[results.results[0].exit_node_id]?.ip_address : undefined,
                      country: results.results[0].exit_node_id ? nodeDetails[results.results[0].exit_node_id]?.country : undefined,
                    }}
                    confidence={results.results[0].final_score || 0}
                    width={600}
                    height={200}
                  />
                </div>
                <p className="text-xs text-muted-foreground text-center mt-2">
                  This path represents the most likely route through the Tor network based on correlation analysis.
                  {results.results[0].path_candidates && results.results[0].path_candidates.length > 0 && (
                    <span> Path confidence: {(results.results[0].path_candidates[0]?.confidence * 100 || 0).toFixed(1)}%</span>
                  )}
                </p>
              </Card>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
              <Card className="p-4">
                <h3 className="font-semibold mb-4">Similarity Heatmap</h3>
                <HeatmapChart
                  data={similarityHeatmapData}
                />
              </Card>

              <Card className="p-4">
                <h3 className="font-semibold mb-4">Timeline Alignment & Confidence Scores</h3>
                {results.results && results.results.length > 0 ? (
                  <TimelineChart
                    entryData={results.results.map((r: any, idx: number) => ({
                      time: idx,
                      value: (r.timing_score || 0) * 100,
                    }))}
                    exitData={results.results.map((r: any, idx: number) => ({
                      time: idx,
                      value: (r.final_score || 0) * 100,
                    }))}
                  />
                ) : (
                  <div className="flex items-center justify-center h-[300px] text-muted-foreground">
                    No timeline data available
                  </div>
                )}
                <p className="text-xs text-muted-foreground mt-2">
                  Entry line shows timing alignment scores, Exit line shows final confidence scores
                </p>
              </Card>
            </div>

            <div>
              <h3 className="text-xl font-semibold mb-4">Top {Math.min(5, results.results?.length || 0)} Probable Entry Nodes (Origin Identification)</h3>
              <p className="text-sm text-muted-foreground mb-4">
                These are the most likely entry/guard nodes based on correlation analysis. 
                Confidence scores are computed using weighted scoring: ML similarity (60% weight), 
                timing alignment (20% weight), relay flags (15% weight), and bandwidth (5% weight).
                Each correlation run is stored in the database and can be reused or compared with new runs to improve accuracy.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {results.results?.slice(0, 5).map((result: any, idx: number) => (
                  <Card key={idx} className="p-4 hover:border-primary transition-colors">
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium">Rank #{idx + 1}</span>
                        <ScoreGauge
                          score={result.final_score || 0}
                          label=""
                          size="sm"
                        />
                      </div>
                      <div className="space-y-1">
                        <p className="text-xs font-medium text-primary">
                          Confidence: {(result.final_score * 100).toFixed(1)}%
                        </p>
                        {result.entry_node_id && (
                          <div className="text-xs text-muted-foreground space-y-0.5">
                            <p>Entry Node ID: {result.entry_node_id}</p>
                            {nodeDetails[result.entry_node_id] && (
                              <>
                                <p>Fingerprint: {nodeDetails[result.entry_node_id].fingerprint?.slice(0, 16)}...</p>
                                {nodeDetails[result.entry_node_id].ip_address && (
                                  <p>IP: {nodeDetails[result.entry_node_id].ip_address}</p>
                                )}
                                {nodeDetails[result.entry_node_id].country && (
                                  <p>Country: {nodeDetails[result.entry_node_id].country}</p>
                                )}
                              </>
                            )}
                          </div>
                        )}
                      </div>
                      <div className="pt-2 border-t border-border">
                        <p className="text-xs font-medium mb-1">Scoring Breakdown:</p>
                        <div className="text-xs text-muted-foreground space-y-0.5">
                          <p>• ML Similarity: {((result.ml_similarity || 0) * 100).toFixed(1)}%</p>
                          <p>• Timing Score: {((result.timing_score || 0) * 100).toFixed(1)}%</p>
                          <p>• Flag Weight: {((result.relay_flag_weight || 0) * 100).toFixed(1)}%</p>
                          <p>• Bandwidth: {((result.guard_bandwidth_weight || 0) * 100).toFixed(1)}%</p>
                        </div>
                      </div>
                      {result.confidence_explanation && (
                        <p className="text-xs text-muted-foreground italic mt-2">
                          {result.confidence_explanation}
                        </p>
                      )}
                    </div>
                  </Card>
                ))}
              </div>
            </div>
          </Card>
        </motion.div>
      )}
    </div>
  );
}

