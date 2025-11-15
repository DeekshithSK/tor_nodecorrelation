import { CheckCircle, XCircle, Loader, Clock } from 'lucide-react';
import { cn } from '@/lib/utils';

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export default function StatusBadge({ status, className }: StatusBadgeProps) {
  const getStatusConfig = (status: string) => {
    switch (status.toLowerCase()) {
      case 'completed':
      case 'success':
        return {
          icon: CheckCircle,
          color: 'text-green-400',
          bg: 'bg-green-400/20',
          label: 'Completed',
        };
      case 'failed':
      case 'error':
        return {
          icon: XCircle,
          color: 'text-red-400',
          bg: 'bg-red-400/20',
          label: 'Failed',
        };
      case 'running':
      case 'processing':
        return {
          icon: Loader,
          color: 'text-blue-400',
          bg: 'bg-blue-400/20',
          label: 'Running',
        };
      default:
        return {
          icon: Clock,
          color: 'text-yellow-400',
          bg: 'bg-yellow-400/20',
          label: status,
        };
    }
  };

  const config = getStatusConfig(status);
  const Icon = config.icon;

  return (
    <span
      className={cn(
        'inline-flex items-center gap-2 px-3 py-1 rounded-full text-sm font-medium',
        config.bg,
        config.color,
        className
      )}
    >
      <Icon className="w-4 h-4" />
      {config.label}
    </span>
  );
}

