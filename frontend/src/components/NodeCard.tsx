import { Shield, Globe, Server } from 'lucide-react';
import Card from './ui/Card';
import { cn } from '@/lib/utils';

interface TorNode {
  id: number;
  fingerprint: string;
  nickname?: string;
  ip_address?: string;
  country?: string;
  flags?: string;
  is_guard: boolean;
  is_exit: boolean;
  is_middle: boolean;
  bandwidth?: number;
  uptime?: number;
}

interface NodeCardProps {
  node: TorNode;
  onClick?: () => void;
  className?: string;
}

export default function NodeCard({ node, onClick, className }: NodeCardProps) {
  const formatBytes = (bytes?: number) => {
    if (!bytes) return 'N/A';
    if (bytes < 1024) return `${bytes} B/s`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB/s`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB/s`;
  };

  return (
    <Card
      className={cn('cursor-pointer hover:neon-glow transition-all', className)}
      onClick={onClick}
    >
      <div className="space-y-3">
        <div className="flex items-start justify-between">
          <div>
            <h3 className="font-semibold text-lg">
              {node.nickname || node.fingerprint.slice(0, 8)}
            </h3>
            <p className="text-xs text-muted-foreground font-mono">
              {node.fingerprint.slice(0, 16)}...
            </p>
          </div>
          <div className="flex gap-2">
            {node.is_guard && (
              <div title="Guard">
                <Shield className="w-5 h-5 text-blue-400" />
              </div>
            )}
            {node.is_exit && (
              <div title="Exit">
                <Globe className="w-5 h-5 text-green-400" />
              </div>
            )}
            {node.is_middle && (
              <div title="Middle">
                <Server className="w-5 h-5 text-purple-400" />
              </div>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 text-sm">
          <div>
            <span className="text-muted-foreground">IP:</span>
            <p className="font-mono">{node.ip_address || 'N/A'}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Country:</span>
            <p>{node.country || 'N/A'}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Bandwidth:</span>
            <p>{formatBytes(node.bandwidth)}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Uptime:</span>
            <p>{node.uptime ? `${Math.floor(node.uptime / 3600)}h` : 'N/A'}</p>
          </div>
        </div>
      </div>
    </Card>
  );
}

