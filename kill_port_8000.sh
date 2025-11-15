#!/bin/bash
# Quick script to kill processes on port 8000

echo "Finding processes on port 8000..."
PIDS=$(lsof -ti:8000)

if [ -z "$PIDS" ]; then
    echo "✅ Port 8000 is already free"
    exit 0
fi

echo "Found processes: $PIDS"
echo "Killing processes..."

for PID in $PIDS; do
    kill -9 $PID 2>/dev/null && echo "  ✓ Killed process $PID" || echo "  ✗ Failed to kill $PID"
done

sleep 1

# Verify
if lsof -ti:8000 > /dev/null 2>&1; then
    echo "⚠️  Some processes may still be running"
    lsof -i:8000
else
    echo "✅ Port 8000 is now free"
fi









