"""Tor-aware PCAP feature extraction utilities."""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

try:
    from scapy.all import rdpcap, IP, TCP  # type: ignore

    SCAPY_AVAILABLE = True
except ImportError:  # pragma: no cover - scapy is required at runtime
    rdpcap = None
    IP = None
    TCP = None
    SCAPY_AVAILABLE = False

TOR_PORTS = {9001, 443, 80}
MAX_SEQUENCE_LEN = 1500

logger = logging.getLogger(__name__)


@dataclass
class FlowPacket:
    """Lightweight container for per-packet metadata."""

    timestamp: float
    direction: int  # +1 outgoing, -1 incoming
    size: int


def _is_ack_only(tcp_layer) -> bool:
    """Return True when the TCP packet is an ACK with no payload."""
    if tcp_layer is None:
        return False
    flags = int(tcp_layer.flags)
    payload_len = len(tcp_layer.payload) if tcp_layer.payload else 0
    return flags == 0x10 and payload_len == 0


def is_tor_packet(packet) -> bool:
    """
    Heuristically classify whether a packet looks like Tor/TLS traffic.

    Accept when:
        - Either TCP port matches TOR_PORTS
        - Packet length exceeds 60 bytes (TLS records)
        - PSH flag is present (data-bearing)
        - Any other TCP packet that is not pure ACK-only
    """
    if TCP not in packet:
        return False

    tcp_layer = packet[TCP]
    if _is_ack_only(tcp_layer):
        return False

    ports = {int(tcp_layer.sport), int(tcp_layer.dport)}
    if ports & TOR_PORTS:
        return True

    if len(packet) > 60:
        return True

    flags = int(tcp_layer.flags)
    if flags & 0x08:  # PSH
        return True

    # Accept all other TCP packets (non-ACK) as Tor-like
    return True


def _canonical_flow_key(
    src_ip: str,
    src_port: int,
    dst_ip: str,
    dst_port: int,
) -> Tuple[Tuple[str, int], Tuple[str, int]]:
    """
    Generate a deterministic key for a bidirectional flow.

    The "client" endpoint is defined as the endpoint that appears first in
    lexical order (IP, port). This is good enough for guard/client flows and
    lets us consistently mark packet directions.
    """
    forward = (src_ip, src_port)
    reverse = (dst_ip, dst_port)
    if forward <= reverse:
        return forward, reverse
    return reverse, forward


def _build_directional_sequences(
    packets: List[FlowPacket],
    max_len: int,
) -> Dict[str, Dict[str, List[float]]]:
    """
    Build direction-aware timestamp and size lists without normalization.
    """
    packets = sorted(packets, key=lambda pkt: pkt.timestamp)
    sequences = {
        "timestamps": {"<-": [], "->": []},
        "sizes": {"<-": [], "->": []},
    }
    if not packets:
        return sequences

    appended = 0
    for pkt in packets:
        if appended >= max_len:
            break
        direction_key = "->" if pkt.direction == 1 else "<-"
        sequences["timestamps"][direction_key].append(float(pkt.timestamp))
        sequences["sizes"][direction_key].append(float(pkt.size))
        appended += 1

    return sequences


def extract_flow_features(
    pcap_path: str,
    max_len: int = MAX_SEQUENCE_LEN,
) -> Dict[str, Dict[str, List[float]]]:
    """
    Parse a PCAP and build direction-aware timestamp/size dictionaries that
    match the DeepCoFFEA training format.

    Steps:
        1. Load packets with scapy.
        2. Keep only TCP packets that are likely Tor traffic.
        3. Group by (src_ip, src_port, dst_ip, dst_port).
        4. Mark outgoing packets as +1 and incoming as -1.
        5. Pick the largest bidirectional (or best available) flow.
        6. Emit truncated lists of raw timestamps and positive sizes
           for both "<-" and "->" directions.
    """
    if not SCAPY_AVAILABLE:
        raise ImportError("scapy is required for PCAP processing. Install with: pip install scapy")

    path = Path(pcap_path)
    if not path.exists():
        raise FileNotFoundError(f"PCAP file not found: {pcap_path}")

    logger.info("Parsing PCAP %s", path)
    packets = rdpcap(str(path))
    total_packets = len(packets)
    tcp_packets = 0
    logger.debug("Read %d packets from %s", total_packets, path)

    flows: Dict[
        Tuple[Tuple[str, int], Tuple[str, int]],
        Dict[str, object],
    ] = defaultdict(
        lambda: {
            "packets": [],
            "dir_counts": {1: 0, -1: 0},
            "total_bytes": 0,
            "tor_packets": 0,
        }
    )

    tor_packets = 0
    ack_only_packets = 0
    for packet in packets:
        if IP not in packet or TCP not in packet:
            continue

        tcp_packets += 1

        tcp_layer = packet[TCP]
        src_port = int(tcp_layer.sport)
        dst_port = int(tcp_layer.dport)

        tor_like = is_tor_packet(packet)
        if tor_like:
            tor_packets += 1
        elif _is_ack_only(tcp_layer):
            ack_only_packets += 1

        ip_layer = packet[IP]
        src_ip = ip_layer.src
        dst_ip = ip_layer.dst
        packet_len = len(packet)
        timestamp = float(packet.time)

        client_ep, server_ep = _canonical_flow_key(src_ip, src_port, dst_ip, dst_port)
        flow = flows[(client_ep, server_ep)]
        if "client" not in flow:
            flow["client"] = client_ep
            flow["server"] = server_ep

        direction = 1 if (src_ip, src_port) == flow["client"] else -1
        flow["packets"].append(FlowPacket(timestamp=timestamp, direction=direction, size=packet_len))
        flow["dir_counts"][direction] += 1
        flow["total_bytes"] += packet_len
        if tor_like:
            flow["tor_packets"] += 1

    logger.info(
        "PCAP %s: total=%d packets, tcp=%d, tor=%d, flows=%d",
        path.name,
        total_packets,
        tcp_packets,
        tor_packets,
        len(flows),
    )

    if not flows:
        raise ValueError("No TCP flows found in capture")

    if tor_packets == 0 and ack_only_packets > 0:
        logger.warning(
            "No Tor-like packets detected; falling back to ACK-only flows (%d packets)",
            ack_only_packets,
        )

    bidirectional_tor: List[Dict[str, object]] = []
    unidirectional_tor: List[Dict[str, object]] = []
    fallback_sequences: List[Dict[str, object]] = []
    for key, metadata in flows.items():
        dir_counts = metadata["dir_counts"]
        sequence = _build_directional_sequences(metadata["packets"], max_len)
        total_length = len(sequence["timestamps"]["<-"]) + len(sequence["timestamps"]["->"])
        if total_length == 0:
            continue

        entry = {
            "key": key,
            "sequence": sequence,
            "total_bytes": metadata["total_bytes"],
            "length": total_length,
            "bidirectional": dir_counts[1] > 0 and dir_counts[-1] > 0,
            "has_tor_packets": metadata["tor_packets"] > 0,
        }

        if entry["has_tor_packets"] and entry["bidirectional"]:
            bidirectional_tor.append(entry)
        elif entry["has_tor_packets"]:
            unidirectional_tor.append(entry)
        else:
            fallback_sequences.append(entry)

    if bidirectional_tor:
        candidate_sequences = bidirectional_tor
    elif unidirectional_tor:
        logger.info("No bidirectional Tor flows detected; using best unidirectional Tor flow")
        candidate_sequences = unidirectional_tor
    elif fallback_sequences:
        logger.warning("Falling back to generic TCP flows (no Tor heuristics matched)")
        candidate_sequences = fallback_sequences
    else:
        raise ValueError("No Tor flows with payload found in capture")

    best_flow = max(candidate_sequences, key=lambda item: item["total_bytes"])
    sequence = best_flow["sequence"]

    logger.info(
        "Selected flow %s with %d packets (total bytes=%s)",
        best_flow["key"],
        best_flow["length"],
        best_flow["total_bytes"],
    )
    logger.debug(
        "Sequence packet counts - <-: %d, ->: %d",
        len(sequence["timestamps"]["<-"]),
        len(sequence["timestamps"]["->"]),
    )

    return sequence