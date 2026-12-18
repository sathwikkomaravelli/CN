"""Shared UDP datagram protocol helpers for Session 3 real-time chat and 2D game."""

from __future__ import annotations

import json
import time
from typing import Any

DIRECTIONS: dict[str, tuple[int, int]] = {
    "up": (0, 1),
    "down": (0, -1),
    "left": (-1, 0),
    "right": (1, 0),
}


def encode_packet(msg_type: str, **fields: Any) -> bytes:
    """Serialize a UDP protocol packet as UTF-8 JSON bytes."""
    packet: dict[str, Any] = {"type": msg_type.upper(), "ts": time.time(), **fields}
    return json.dumps(packet).encode("utf-8")


def decode_packet(raw: bytes) -> dict[str, Any]:
    """Decode JSON or plain-text UDP payload into a normalized message dict."""
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return {"type": "INVALID", "error": "Empty datagram"}

    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict) and "type" in data:
                data["type"] = str(data["type"]).upper()
                return data
        except json.JSONDecodeError:
            return {"type": "INVALID", "error": "Malformed JSON"}

    parts = text.split(maxsplit=1)
    head = parts[0].upper()
    rest = parts[1].strip() if len(parts) > 1 else ""

    if head in ("JOIN", "LEAVE", "PING", "STATE"):
        return {"type": head, "name": rest or "client1"}
    if head == "MOVE":
        dx, dy = parse_move(rest)
        return {"type": "MOVE", "dx": dx, "dy": dy}
    if head == "CHAT":
        return {"type": "CHAT", "message": rest}
    return {"type": "CHAT", "message": text}


def parse_move(arg: str) -> tuple[int, int]:
    """Parse a direction name (`up`, `down`, `left`, `right`) or `dx,dy` / `dx dy`."""
    cleaned = arg.strip().lower()
    if cleaned in DIRECTIONS:
        return DIRECTIONS[cleaned]
    tokens = cleaned.replace(",", " ").split()
    if len(tokens) == 2:
        try:
            return int(tokens[0]), int(tokens[1])
        except ValueError:
            pass
    return 0, 0
