# Tor Traffic Correlation System

A production-ready forensic analysis platform for correlating Tor network traffic flows and identifying probable entry/exit node relationships.

## Architecture

- **Backend**: FastAPI with SQLAlchemy, APScheduler for Tor network data ingestion
- **Frontend**: React + Vite + TypeScript with Tailwind, ShadCN, Recharts, D3
- **ML Service**: Mock service for similarity computation (replace with actual model)
- **Database**: SQLite (production-ready for SQLite, easily upgradeable to PostgreSQL)

## Features

- Real-time Tor relay data ingestion from Onionoo API
- Flow upload and correlation analysis
- ML-based similarity scoring with timing alignment
- Interactive network visualization
- Forensic PDF report generation
- WebSocket-based real-time status updates

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose (optional)

### Quick Start (Recommended)

The easiest way to run the entire system:

```bash
# On Linux/Mac
python3 run.py

# On Windows
python run.py
# or double-click run.bat
```

This script will:
- Check all dependencies
- Set up virtual environments if needed
- Install all dependencies
- Start all three services (Backend, Frontend, ML Service)
- Display service URLs

Press `Ctrl+C` to stop all services.

### Local Development (Manual Setup)

1. **Backend Setup**:
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r ../requirements.txt
cp ../.env.example ../.env
# Edit .env with your settings
uvicorn app.main:app --reload
```

2. **Frontend Setup**:
```bash
cd frontend
npm install
cp ../.env.example .env.local
# Edit .env.local with VITE_API_URL=http://localhost:8000
npm run dev
```

3. **Mock ML Service**:
```bash
cd mock_ml_service
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

### Docker Setup

```bash
docker-compose up --build
```

Backend: http://localhost:8000
Frontend: http://localhost:5173
ML Service: http://localhost:5001

## Environment Variables

See `.env.example` for all configuration options.

## API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Workflow

1. **Tor Network Data**: Automatically fetched every 6 hours via Onionoo API
2. **Upload Flows**: Upload entry and exit flow files via the UI
3. **Run Correlation**: Trigger analysis which:
   - Calls ML service for similarity matrix
   - Aligns timing between entry/exit flows
   - Maps entry flows to guard nodes
   - Computes confidence scores
4. **View Results**: Interactive visualizations and top-5 probable nodes
5. **Generate Report**: Download forensic PDF report

## Project Structure

```
/backend
  /app
    /core - Configuration, settings, CORS
    /db - Database models and session
    /tor_scraper - Onionoo client and ingestion
    /flows - Flow upload, correlation, scoring
    /reports - PDF generation
    /routes - API endpoints
  main.py

/frontend
  /src
    /pages - Main application pages
    /components - Reusable UI components
    /charts - Chart components
    /hooks - Custom React hooks
    /lib - Utilities
    /styles - Global styles
    /ui - ShadCN components

/mock_ml_service - Mock ML similarity service
```

## Notes

- The ML model is trained separately and should be integrated via the mock service
- SQLite is used for simplicity; upgrade to PostgreSQL for production scale
- Tor network data is cached locally and refreshed every 6 hours
- All file uploads are stored in `./uploads` directory
- Reports are generated in `./reports` directory

## License

MIT

