"""WebSocket routes for real-time updates."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from typing import Dict, Set
import json
from datetime import datetime

from app.core.config import get_settings


router = APIRouter()
settings = get_settings()


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        """Add a WebSocket connection (connection should already be accepted)."""
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        self.active_connections.discard(websocket)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send message to a specific connection."""
        await websocket.send_json(message)

    async def broadcast(self, message: dict):
        """Broadcast message to all connections."""
        disconnected = set()
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                disconnected.add(connection)

        # Clean up disconnected connections
        for conn in disconnected:
            self.active_connections.discard(conn)


manager = ConnectionManager()


@router.websocket("/ws/correlation")
async def websocket_correlation(websocket: WebSocket):
    """WebSocket endpoint for correlation status updates."""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        # Check origin for CORS
        origin = websocket.headers.get("origin")
        allowed_origins = settings.cors_origins_list
        if not allowed_origins:
            allowed_origins = ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173", "http://127.0.0.1:3000"]
        
        logger.info(f"WebSocket connection attempt from origin: {origin}")
        
        # Accept connection (FastAPI handles CORS for WebSockets)
        await websocket.accept()
        logger.info("WebSocket connection accepted")
        
        await manager.connect(websocket)

        # Send initial connection event
        try:
            await manager.send_personal_message(
                {
                    "event": "CONNECTED",
                    "timestamp": datetime.utcnow().isoformat(),
                    "message": "Connected to correlation service",
                },
                websocket,
            )
            logger.info("Sent CONNECTED message to client")
        except Exception as e:
            logger.error(f"Error sending initial message: {e}")

        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Use receive() to handle both text and binary, with timeout
                message = await websocket.receive()
                
                if "text" in message:
                    data = message["text"]
                    # Echo back or handle client messages if needed
                    await manager.send_personal_message(
                        {
                            "event": "MESSAGE_RECEIVED",
                            "timestamp": datetime.utcnow().isoformat(),
                            "data": data,
                        },
                        websocket,
                    )
                elif "bytes" in message:
                    # Handle binary messages if needed
                    pass
                    
            except WebSocketDisconnect:
                logger.info("WebSocket client disconnected normally")
                break
            except Exception as e:
                logger.error(f"Error receiving WebSocket message: {e}")
                break

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        manager.disconnect(websocket)
        logger.info("WebSocket connection closed")


async def emit_correlation_event(event_type: str, data: dict = None):
    """Emit a correlation event to all connected clients."""
    message = {
        "event": event_type,
        "timestamp": datetime.utcnow().isoformat(),
        "data": data or {},
    }
    await manager.broadcast(message)

