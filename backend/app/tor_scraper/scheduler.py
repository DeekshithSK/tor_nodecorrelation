"""Scheduler for periodic Tor data ingestion."""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.tor_scraper.ingest import ingest_relays


scheduler = AsyncIOScheduler()


async def fetch_and_ingest_tor_data():
    """Job function to fetch and ingest Tor relay data."""
    db = SessionLocal()
    try:
        print("Starting Tor relay data ingestion...")
        count = await ingest_relays(db)
        print(f"Ingested {count} Tor relays")
    except Exception as e:
        print(f"Error in scheduled Tor data ingestion: {e}")
    finally:
        db.close()


def start_scheduler():
    """Start the scheduler with periodic jobs."""
    # Run every 6 hours
    scheduler.add_job(
        fetch_and_ingest_tor_data,
        trigger=IntervalTrigger(hours=6),
        id="tor_data_ingestion",
        replace_existing=True,
    )
    scheduler.start()
    print("Scheduler started: Tor data ingestion every 6 hours")


async def trigger_initial_ingestion():
    """Trigger initial ingestion on startup."""
    await fetch_and_ingest_tor_data()

