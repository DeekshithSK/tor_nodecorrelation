import { useEffect, useRef } from 'react';
import * as d3 from 'd3';

interface PathNode {
  id: string;
  label: string;
  type: 'guard' | 'middle' | 'exit';
  ip?: string;
  country?: string;
}

interface NetworkPathProps {
  guard: PathNode;
  middle?: PathNode;
  exit?: PathNode;
  confidence: number;
  width?: number;
  height?: number;
}

export default function NetworkPath({
  guard,
  middle,
  exit,
  confidence,
  width = 600,
  height = 200,
}: NetworkPathProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    const colorMap = {
      guard: '#3b82f6',
      middle: '#8b5cf6',
      exit: '#10b981',
    };

    const nodes = [guard];
    if (middle) nodes.push(middle);
    if (exit) nodes.push(exit);

    const nodeWidth = width / (nodes.length + 1);
    const nodeRadius = 30;

    // Draw connections
    for (let i = 0; i < nodes.length - 1; i++) {
      const x1 = nodeWidth * (i + 1);
      const x2 = nodeWidth * (i + 2);
      const y = height / 2;

      svg
        .append('line')
        .attr('x1', x1)
        .attr('y1', y)
        .attr('x2', x2)
        .attr('y2', y)
        .attr('stroke', '#666')
        .attr('stroke-width', 3)
        .attr('marker-end', 'url(#arrowhead)');

      // Arrow marker
      svg
        .append('defs')
        .append('marker')
        .attr('id', 'arrowhead')
        .attr('viewBox', '0 0 10 10')
        .attr('refX', 8)
        .attr('refY', 5)
        .attr('markerWidth', 6)
        .attr('markerHeight', 6)
        .attr('orient', 'auto')
        .append('path')
        .attr('d', 'M 0 0 L 10 5 L 0 10 z')
        .attr('fill', '#666');
    }

    // Draw nodes
    nodes.forEach((node, i) => {
      const x = nodeWidth * (i + 1);
      const y = height / 2;

      // Node circle
      svg
        .append('circle')
        .attr('cx', x)
        .attr('cy', y)
        .attr('r', nodeRadius)
        .attr('fill', colorMap[node.type] || '#666')
        .attr('stroke', '#fff')
        .attr('stroke-width', 2);

      // Node label
      svg
        .append('text')
        .attr('x', x)
        .attr('y', y - nodeRadius - 10)
        .attr('text-anchor', 'middle')
        .attr('fill', 'hsl(var(--foreground))')
        .attr('font-size', '12px')
        .attr('font-weight', 'bold')
        .text(node.type.toUpperCase());

      // Node name
      svg
        .append('text')
        .attr('x', x)
        .attr('y', y)
        .attr('text-anchor', 'middle')
        .attr('fill', '#fff')
        .attr('font-size', '10px')
        .text(node.label.slice(0, 8));

      // IP/Country if available
      if (node.ip || node.country) {
        svg
          .append('text')
          .attr('x', x)
          .attr('y', y + nodeRadius + 15)
          .attr('text-anchor', 'middle')
          .attr('fill', 'hsl(var(--muted-foreground))')
          .attr('font-size', '9px')
          .text(node.country || node.ip || '');
      }
    });

    // Confidence indicator
    svg
      .append('text')
      .attr('x', width / 2)
      .attr('y', height - 10)
      .attr('text-anchor', 'middle')
      .attr('fill', 'hsl(var(--muted-foreground))')
      .attr('font-size', '11px')
      .text(`Confidence: ${(confidence * 100).toFixed(1)}%`);
  }, [guard, middle, exit, confidence, width, height]);

  return <svg ref={svgRef} width={width} height={height} />;
}

