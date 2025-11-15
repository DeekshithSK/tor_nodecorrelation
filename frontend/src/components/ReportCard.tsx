import { FileText, Download } from 'lucide-react';
import { motion } from 'framer-motion';
import Card from './ui/Card';
import Button from './ui/Button';
import { formatDate } from '@/lib/utils';

interface ReportCardProps {
  correlationId: number;
  status: string;
  createdAt: string;
  onDownload?: () => void;
}

export default function ReportCard({
  correlationId,
  status,
  createdAt,
  onDownload,
}: ReportCardProps) {
  const handleDownload = () => {
    if (onDownload) {
      onDownload();
    } else {
      window.open(`/api/report/generate?id=${correlationId}`, '_blank');
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
    >
      <Card className="p-6">
        <div className="flex items-start justify-between">
          <div className="flex items-start gap-4">
            <div className="p-3 bg-primary/20 rounded-lg">
              <FileText className="w-6 h-6 text-primary" />
            </div>
            <div>
              <h3 className="font-semibold text-lg mb-1">
                Correlation Report #{correlationId}
              </h3>
              <p className="text-sm text-muted-foreground mb-2">
                Generated: {formatDate(createdAt)}
              </p>
              <span
                className={`inline-block px-2 py-1 rounded text-xs ${
                  status === 'completed'
                    ? 'bg-green-400/20 text-green-400'
                    : 'bg-yellow-400/20 text-yellow-400'
                }`}
              >
                {status}
              </span>
            </div>
          </div>
          {status === 'completed' && (
            <Button onClick={handleDownload} variant="outline" size="sm">
              <Download className="w-4 h-4 mr-2" />
              Download PDF
            </Button>
          )}
        </div>
      </Card>
    </motion.div>
  );
}

