"""Tor relay data ingestion."""
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.db.models import TorNode
from app.tor_scraper.onionoo_client import OnionooClient


async def ingest_relays(db: Session) -> int:
    """
    Fetch and ingest Tor relay data from Onionoo.

    Returns:
        Number of relays ingested
    """
    import logging
    logger = logging.getLogger(__name__)
    
    client = OnionooClient()
    try:
        logger.info("Starting Tor relay ingestion...")
        relays = await client.fetch_relays()
        logger.info(f"Fetched {len(relays)} relays from Onionoo")
        
        if not relays:
            logger.warning("No relays fetched from Onionoo API")
            return 0
        
        count = 0
        updated_count = 0
        created_count = 0

        for relay_data in relays:
            try:
                # Upsert by fingerprint
                existing = db.query(TorNode).filter(
                    TorNode.fingerprint == relay_data["fingerprint"]
                ).first()

                if existing:
                    # Update existing
                    for key, value in relay_data.items():
                        if key != "fingerprint":  # Don't update fingerprint
                            setattr(existing, key, value)
                    updated_count += 1
                    count += 1
                else:
                    # Create new
                    node = TorNode(**relay_data)
                    db.add(node)
                    created_count += 1
                    count += 1
            except Exception as e:
                logger.error(f"Error processing relay {relay_data.get('fingerprint', 'unknown')}: {e}")
                continue

        db.commit()
        logger.info(f"Ingestion complete: {created_count} created, {updated_count} updated, {count} total")
        return count
    except Exception as e:
        db.rollback()
        import traceback
        logger.error(f"Error ingesting relays: {e}")
        logger.error(traceback.format_exc())
        raise
    finally:
        await client.close()

