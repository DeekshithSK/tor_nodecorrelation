"""CORS configuration."""
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI

from app.core.config import get_settings


def setup_cors(app: FastAPI) -> None:
    """Configure CORS middleware."""
    import logging
    logger = logging.getLogger(__name__)
    
    settings = get_settings()
    
    # Get CORS origins, default to allowing localhost:5173 if not configured
    origins = settings.cors_origins_list
    if not origins:
        origins = ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173", "http://127.0.0.1:3000"]
    
    logger.info(f"CORS configured with origins: {origins}")
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

