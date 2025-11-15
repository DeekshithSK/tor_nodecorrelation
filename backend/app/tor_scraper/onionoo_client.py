"""Onionoo API client for fetching Tor relay data."""
import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.core.config import get_settings


settings = get_settings()


class OnionooClient:
    """Client for Onionoo Tor relay API."""

    def __init__(self):
        self.base_url = settings.onionoo_base_url
        self.client = httpx.AsyncClient(timeout=30.0)

    async def fetch_relays(self) -> List[Dict[str, Any]]:
        """
        Fetch all relay data from Onionoo.
        
        Uses the details endpoint to get full relay information including flags,
        country, bandwidth, etc.

        Returns:
            List of relay dictionaries with normalized data
        """
        try:
            # Use details endpoint to get full relay information
            url = f"{self.base_url}/details"
            print(f"Fetching relays from: {url}")
            response = await self.client.get(url, params={"type": "relay", "running": "true"})
            response.raise_for_status()
            data = response.json()

            print(f"Onionoo API returned {len(data.get('relays', []))} relays")
            relays = []
            normalized_count = 0
            skipped_count = 0
            
            for relay in data.get("relays", []):
                normalized = self._normalize_relay(relay)
                if normalized:
                    relays.append(normalized)
                    normalized_count += 1
                else:
                    skipped_count += 1

            print(f"Normalized {normalized_count} relays, skipped {skipped_count}")
            return relays
        except Exception as e:
            import traceback
            print(f"Error fetching relays: {e}")
            print(traceback.format_exc())
            # Fallback to summary endpoint if details fails
            try:
                print("Falling back to summary endpoint...")
                url = f"{self.base_url}/summary"
                response = await self.client.get(url)
                response.raise_for_status()
                data = response.json()
                
                relays = []
                for relay in data.get("relays", []):
                    normalized = self._normalize_relay(relay)
                    if normalized:
                        relays.append(normalized)
                
                print(f"Fallback: Normalized {len(relays)} relays from summary endpoint")
                return relays
            except Exception as fallback_err:
                print(f"Fallback also failed: {fallback_err}")
                return []

    def _normalize_relay(self, relay: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Normalize relay data to our schema.
        
        Handles both summary format (abbreviated fields) and details format (full fields).
        Summary format: {"n": "nickname", "f": "fingerprint", "a": ["ip"], ...}
        Details format: {"nickname": "...", "fingerprint": "...", "a": ["ip"], ...}
        """
        try:
            # Handle both abbreviated (summary) and full (details) formats
            fingerprint = relay.get("fingerprint") or relay.get("f", "")
            if not fingerprint:
                return None

            nickname = relay.get("nickname") or relay.get("n", "")
            
            # Get IP address - handle both formats
            ip_address = None
            if relay.get("a"):
                addr_list = relay.get("a", [])
                if addr_list and len(addr_list) > 0:
                    # Take first IPv4 address (skip IPv6 if present)
                    for addr in addr_list:
                        if addr and not addr.startswith("["):
                            ip_address = addr
                            break
                    # If no IPv4 found, take first address
                    if not ip_address and addr_list[0]:
                        ip_address = addr_list[0].replace("[", "").replace("]", "")

            # Get flags - summary format may not have flags, details format does
            flags = relay.get("flags", [])
            if not flags and relay.get("r"):
                # If running flag is present but no flags array, we'll determine from other fields
                flags = []
            
            # Determine node type from flags
            is_guard = "Guard" in flags or relay.get("Guard", False)
            is_exit = "Exit" in flags or relay.get("Exit", False)
            # If no flags, default to middle
            is_middle = "Middle" in flags or (not is_guard and not is_exit)

            # Parse exit policy
            exit_policy = relay.get("exit_policy", [])
            exit_policy_str = ",".join(exit_policy) if exit_policy else None

            # Get last seen
            last_seen = None
            last_seen_raw = relay.get("last_seen") or relay.get("l")
            if last_seen_raw:
                try:
                    if isinstance(last_seen_raw, str):
                        last_seen = datetime.fromisoformat(last_seen_raw.replace("Z", "+00:00"))
                    elif isinstance(last_seen_raw, (int, float)):
                        # Unix timestamp
                        last_seen = datetime.fromtimestamp(last_seen_raw)
                except:
                    pass

            # Get bandwidth - handle both formats
            bandwidth = relay.get("observed_bandwidth") or relay.get("bw", 0) or 0
            
            # Get uptime
            uptime = relay.get("uptime") or relay.get("u", 0) or 0
            
            # Get country
            country = relay.get("country") or relay.get("c", "")

            return {
                "fingerprint": fingerprint,
                "nickname": nickname,
                "ip_address": ip_address,
                "country": country,
                "flags": ",".join(flags) if flags else "",
                "is_guard": is_guard,
                "is_exit": is_exit,
                "is_middle": is_middle,
                "bandwidth": bandwidth,
                "uptime": uptime,
                "exit_policy": exit_policy_str,
                "last_seen": last_seen,
            }
        except Exception as e:
            import traceback
            print(f"Error normalizing relay: {e}")
            print(f"Relay data: {relay}")
            print(traceback.format_exc())
            return None

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()

