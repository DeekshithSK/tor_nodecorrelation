import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { FileText, Download, Calendar } from 'lucide-react';
import { useApi } from '@/hooks/useApi';
import Card from '@/components/ui/Card';
import Button from '@/components/ui/Button';
import ReportCard from '@/components/ReportCard';
import { useSearchParams } from 'react-router-dom';

export default function ForensicReport() {
  const { request } = useApi();
  const [searchParams] = useSearchParams();
  const correlationId = searchParams.get('id');
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (correlationId) {
      fetchReport();
    }
  }, [correlationId]);

  const fetchReport = async () => {
    if (!correlationId) return;
    setLoading(true);
    try {
      const data = await request('get', `/flow/get-results?id=${correlationId}`);
      setReport(data);
    } catch (err) {
      console.error('Error fetching report:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = () => {
    if (correlationId) {
      window.open(`http://localhost:8000/report/generate?id=${correlationId}`, '_blank');
    }
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <h1 className="text-4xl font-bold mb-2">Forensic Report</h1>
        <p className="text-muted-foreground">
          Detailed analysis and correlation results
        </p>
      </motion.div>

      {correlationId && (
        <ReportCard
          correlationId={parseInt(correlationId)}
          status={report?.status || 'pending'}
          createdAt={report?.started_at || new Date().toISOString()}
          onDownload={handleDownload}
        />
      )}

      {report && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-6"
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Card className="p-6">
              <div className="flex items-center gap-3 mb-2">
                <FileText className="w-5 h-5 text-primary" />
                <h3 className="font-semibold">Correlation ID</h3>
              </div>
              <p className="text-2xl font-bold">{report.id}</p>
            </Card>

            <Card className="p-6">
              <div className="flex items-center gap-3 mb-2">
                <Calendar className="w-5 h-5 text-primary" />
                <h3 className="font-semibold">Started</h3>
              </div>
              <p className="text-sm">
                {new Date(report.started_at).toLocaleString()}
              </p>
            </Card>

            <Card className="p-6">
              <div className="flex items-center gap-3 mb-2">
                <Download className="w-5 h-5 text-primary" />
                <h3 className="font-semibold">Actions</h3>
              </div>
              <Button onClick={handleDownload} size="sm" className="w-full">
                Download PDF
              </Button>
            </Card>
          </div>

          {report.results && report.results.length > 0 && (
            <Card className="p-6">
              <h2 className="text-xl font-semibold mb-4">Summary</h2>
              <p className="text-muted-foreground mb-4">
                This correlation analysis identified {report.results.length} potential entry/exit
                node pairs. The top candidate has a confidence score of{' '}
                {(report.results[0].final_score * 100).toFixed(1)}%.
              </p>
              <div className="space-y-2">
                <p className="text-sm">
                  <strong>Scoring Methodology:</strong> The final score combines ML similarity
                  (60%), timing alignment (20%), relay flags (15%), and bandwidth (5%).
                </p>
                <p className="text-sm text-muted-foreground">
                  <strong>Note:</strong> These results are probabilistic and should be used for
                  forensic analysis purposes only.
                </p>
              </div>
            </Card>
          )}
        </motion.div>
      )}

      {loading && (
        <Card className="p-6 text-center">
          <p className="text-muted-foreground">Loading report...</p>
        </Card>
      )}
    </div>
  );
}

