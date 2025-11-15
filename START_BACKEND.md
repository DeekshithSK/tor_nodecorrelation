# How to Start the Backend

The backend server is not currently running. Here's how to start it:

## Option 1: Use the Run Script (Recommended)

This starts all services (Backend, Frontend, ML Service) together:

```bash
python3 run.py
```

Or with auto-kill flag to automatically free ports:
```bash
python3 run.py --auto-kill
```

## Option 2: Start Backend Only

If you only want to start the backend:

```bash
cd backend

# Activate virtual environment
source venv/bin/activate  # On Mac/Linux
# OR
venv\Scripts\activate  # On Windows

# Install dependencies (if not already installed)
pip install -r requirements.txt

# Start the server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Option 3: Quick Start (One Command)

From the project root:

```bash
cd backend && source venv/bin/activate && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Verify Backend is Running

Once started, you should see:
- Backend running on: http://localhost:8000
- API docs available at: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Troubleshooting

### Port 8000 Already in Use
```bash
# Kill process on port 8000
lsof -ti:8000 | xargs kill -9  # Mac/Linux
```

### Virtual Environment Not Found
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Dependencies Not Installed
```bash
cd backend
source venv/bin/activate
pip install -r requirements.txt
```

## Expected Output

When the backend starts successfully, you should see:
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

Once the backend is running, the frontend WebSocket and API calls will work automatically.









