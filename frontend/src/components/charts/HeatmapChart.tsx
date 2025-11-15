import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
  ResponsiveContainer,
} from 'recharts';

interface HeatmapChartProps {
  data: Array<{ entry: number; exit: number; value: number }>;
  width?: number;
  height?: number;
}

export default function HeatmapChart({ data, height = 300 }: HeatmapChartProps) {
  // Transform data for scatter plot heatmap
  const chartData = data.map((d) => ({
    x: d.entry,
    y: d.exit,
    value: d.value,
  }));

  // Color scale based on value
  const getColor = (value: number) => {
    if (value >= 0.8) return '#10b981'; // Green - high similarity
    if (value >= 0.6) return '#3b82f6'; // Blue - medium-high
    if (value >= 0.4) return '#f59e0b'; // Orange - medium
    return '#ef4444'; // Red - low
  };

  if (!data || data.length === 0) {
    return (
      <ResponsiveContainer width="100%" height={height}>
        <div className="w-full h-full flex items-center justify-center text-muted-foreground">
          <p>No similarity data available</p>
        </div>
      </ResponsiveContainer>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart
        margin={{ top: 20, right: 20, bottom: 20, left: 20 }}
      >
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--muted))" />
        <XAxis 
          type="number" 
          dataKey="x" 
          name="Entry Flow" 
          stroke="hsl(var(--muted-foreground))"
        />
        <YAxis 
          type="number" 
          dataKey="y" 
          name="Exit Flow" 
          stroke="hsl(var(--muted-foreground))"
        />
        <Tooltip
          cursor={{ strokeDasharray: '3 3' }}
          contentStyle={{
            backgroundColor: 'hsl(var(--card))',
            border: '1px solid hsl(var(--border))',
          }}
          formatter={(value: number) => [`${(value * 100).toFixed(1)}%`, 'Similarity']}
        />
        <Scatter name="Similarity" data={chartData} fill="#8884d8">
          {chartData.map((entry, index) => (
            <Cell key={`cell-${index}`} fill={getColor(entry.value)} />
          ))}
        </Scatter>
      </ScatterChart>
    </ResponsiveContainer>
  );
}

