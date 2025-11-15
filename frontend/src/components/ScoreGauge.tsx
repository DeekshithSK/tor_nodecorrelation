import { useMemo } from 'react';
import { motion } from 'framer-motion';
import Card from './ui/Card';

interface ScoreGaugeProps {
  score: number;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
}

export default function ScoreGauge({ score, label = 'Confidence', size = 'md' }: ScoreGaugeProps) {
  const percentage = Math.min(100, Math.max(0, score * 100));
  const color = useMemo(() => {
    if (score >= 0.7) return '#10b981'; // green
    if (score >= 0.4) return '#f59e0b'; // yellow
    return '#ef4444'; // red
  }, [score]);

  const sizeClasses = {
    sm: 'w-24 h-24',
    md: 'w-32 h-32',
    lg: 'w-48 h-48',
  };

  return (
    <Card className="flex flex-col items-center justify-center p-6">
      <div className={sizeClasses[size]} style={{ position: 'relative' }}>
        <svg className="transform -rotate-90" viewBox="0 0 100 100">
          <circle
            cx="50"
            cy="50"
            r="45"
            stroke="currentColor"
            strokeWidth="8"
            fill="none"
            className="text-secondary"
          />
          <motion.circle
            cx="50"
            cy="50"
            r="45"
            stroke={color}
            strokeWidth="8"
            fill="none"
            strokeDasharray={`${2 * Math.PI * 45}`}
            strokeDashoffset={`${2 * Math.PI * 45 * (1 - percentage / 100)}`}
            strokeLinecap="round"
            initial={{ strokeDashoffset: 2 * Math.PI * 45 }}
            animate={{ strokeDashoffset: 2 * Math.PI * 45 * (1 - percentage / 100) }}
            transition={{ duration: 1, ease: 'easeOut' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold" style={{ color }}>
            {percentage.toFixed(0)}%
          </span>
          <span className="text-xs text-muted-foreground">{label}</span>
        </div>
      </div>
      <p className="mt-4 text-sm text-muted-foreground">Score: {score.toFixed(3)}</p>
    </Card>
  );
}

