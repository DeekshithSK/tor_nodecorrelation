import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';

interface TimelineChartProps {
  entryData: Array<{ time: number; value: number }>;
  exitData: Array<{ time: number; value: number }>;
}

export default function TimelineChart({ entryData, exitData }: TimelineChartProps) {
  // Merge data for comparison
  const chartData = entryData.map((entry, idx) => ({
    time: entry.time,
    entry: entry.value,
    exit: exitData[idx]?.value || 0,
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={chartData}>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--muted))" />
        <XAxis dataKey="time" stroke="hsl(var(--muted-foreground))" />
        <YAxis stroke="hsl(var(--muted-foreground))" />
        <Tooltip
          contentStyle={{
            backgroundColor: 'hsl(var(--card))',
            border: '1px solid hsl(var(--border))',
          }}
        />
        <Legend />
        <Line
          type="monotone"
          dataKey="entry"
          stroke="#3b82f6"
          strokeWidth={2}
          name="Entry Flow"
        />
        <Line
          type="monotone"
          dataKey="exit"
          stroke="#10b981"
          strokeWidth={2}
          name="Exit Flow"
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

