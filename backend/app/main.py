"""FastAPI application factory."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.core.config import get_settings
from app.core.cors import setup_cors
from app.db.base import init_db
from app.tor_scraper.scheduler import start_scheduler, trigger_initial_ingestion
from app.routes import tor, flow, report, websocket


settings = get_settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Initializing database...")
    init_db()

    logger.info("Starting scheduler...")
    start_scheduler()

    logger.info("Triggering initial Tor data ingestion (non-blocking)...")
    # Run ingestion in background to avoid blocking server startup
    import asyncio
    asyncio.create_task(trigger_initial_ingestion())

    yield

    # Shutdown
    logger.info("Shutting down...")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title="Tor Traffic Correlation System",
        description="Forensic analysis platform for correlating Tor network traffic",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Middleware
    setup_cors(app)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    def get_cors_headers(request: Request) -> dict:
        """Get CORS headers for a request."""
        origin = request.headers.get("origin")
        allowed_origins = settings.cors_origins_list
        if not allowed_origins:
            allowed_origins = ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173", "http://127.0.0.1:3000"]
        
        headers = {}
        if origin in allowed_origins:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
        return headers
    
    # Exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """Handle HTTP exceptions with CORS headers."""
        headers = get_cors_headers(request)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=headers,
        )
    
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle validation errors with CORS headers."""
        headers = get_cors_headers(request)
        return JSONResponse(
            status_code=422,
            content={"detail": exc.errors()},
            headers=headers,
        )
    
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """Handle all other exceptions with CORS headers."""
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        headers = get_cors_headers(request)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
            headers=headers,
        )

    # Routes
    app.include_router(tor.router)
    app.include_router(flow.router)
    app.include_router(report.router)
    app.include_router(websocket.router)

    @app.get("/")
    async def root():
        return {
            "message": "Tor Traffic Correlation System API",
            "version": "1.0.0",
            "docs": "/docs",
        }

    @app.get("/health")
    async def health():
        return {"status": "healthy"}
    
    @app.get("/cors-test")
    async def cors_test():
        """Test endpoint to verify CORS is working."""
        return {
            "message": "CORS is working",
            "cors_origins": settings.cors_origins_list
        }

    return app


app = create_app()

