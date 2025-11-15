#!/bin/bash

echo "Checking backend status..."
echo ""

# Check if backend is running on port 8000
if lsof -ti:8000 > /dev/null 2>&1; then
    echo "✅ Backend is running on port 8000"
    PID=$(lsof -ti:8000)
    echo "   Process ID: $PID"
    
    # Try to check if it's responding
    if curl -s --max-time 2 http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Backend is responding to requests"
    else
        echo "⚠️  Backend is running but not responding (may be starting up)"
    fi
else
    echo "❌ Backend is NOT running on port 8000"
    echo ""
    echo "To start the backend, run:"
    echo "  cd backend && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
    echo ""
    echo "Or use the run script:"
    echo "  python run.py"
fi

echo ""
echo "Checking WebSocket endpoint..."
if curl -s --max-time 2 http://localhost:8000/ws/correlation > /dev/null 2>&1; then
    echo "✅ WebSocket endpoint is accessible"
else
    echo "⚠️  WebSocket endpoint check failed (this is normal - WebSocket requires ws:// protocol)"
fi

