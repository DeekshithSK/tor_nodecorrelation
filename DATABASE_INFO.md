# Database Information

## Database System
Your project uses **SQLite**, which is a lightweight, file-based database system.

## Database Location
- **File Path**: `backend/tor_correlation.db`
- **Full Path**: `/Users/deekshithsk/Desktop/TTN/backend/tor_correlation.db`
- **Size**: ~5.5MB (as of last check)

## Database Configuration
- **Database URL**: `sqlite:///./tor_correlation.db` (configured in `backend/app/core/config.py`)
- **ORM**: SQLAlchemy
- **Tables**: 
  - `tor_nodes` - Stores Tor relay node information
  - `flow_entries` - Stores uploaded entry flow files
  - `flow_exits` - Stores uploaded exit flow files
  - `correlation_runs` - Stores correlation analysis runs
  - `correlation_results` - Stores correlation analysis results

## Why "No nodes to display"?

The database might be empty if:

1. **Backend hasn't ingested data yet**: The backend automatically fetches Tor relay data from the Onionoo API when it starts, but this can take a few minutes.

2. **Ingestion failed**: The initial ingestion might have failed due to network issues or API rate limiting.

3. **Database was reset**: If the database file was deleted or recreated, it will be empty.

## How to Populate the Database

### Option 1: Use the Frontend Button
1. Go to the Network Map page
2. Click "Fetch Tor Network Data Now" button
3. Wait for the ingestion to complete (this can take 1-2 minutes)

### Option 2: Use the API Endpoint
```bash
curl -X POST http://localhost:8000/tor/ingest
```

### Option 3: Check Backend Logs
The backend should automatically trigger ingestion on startup. Check the backend logs to see if:
- Ingestion is running
- Ingestion completed successfully
- Any errors occurred

## Verify Database Contents

You can check if the database has data by:

1. **Using Python**:
```python
from app.db.base import SessionLocal
from app.db.models import TorNode

db = SessionLocal()
count = db.query(TorNode).count()
print(f"Total nodes: {count}")
db.close()
```

2. **Using SQLite CLI**:
```bash
cd backend
sqlite3 tor_correlation.db "SELECT COUNT(*) FROM tor_nodes;"
```

3. **Using the API**:
```bash
curl http://localhost:8000/tor/nodes?limit=1
```

## Database Maintenance

- The database is automatically initialized when the backend starts
- Tables are created automatically if they don't exist
- The scheduler runs ingestion every 6 hours automatically
- You can manually trigger ingestion via the `/tor/ingest` endpoint

## Troubleshooting

If the database appears empty:

1. **Check backend is running**: Ensure the backend server is running on port 8000
2. **Check backend logs**: Look for ingestion errors in the backend console
3. **Manually trigger ingestion**: Use the frontend button or API endpoint
4. **Check network connectivity**: The backend needs internet access to fetch from Onionoo API
5. **Check database file permissions**: Ensure the backend can write to the database file

