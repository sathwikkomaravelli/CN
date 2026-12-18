"""Shared DNS protocol helpers, query/response parsing, and TCP framing."""

from __future__ import annotations

import json
import re
import socket
import struct
from typing import Any

VALID_RECORD_TYPES = ("A", "AAAA", "CNAME", "ANY")
STATUS_CODES = ("NOERROR", "NXDOMAIN", "FORMERR", "NOTIMP", "SERVFAIL")
_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$"
)


def normalize_domain(domain: str) -> str:
    """Normalize a domain name by stripping whitespace and trailing dots."""
    return domain.strip().rstrip(".").lower()


def is_valid_domain(domain: str) -> bool:
    """Return True when `domain` is syntactically valid."""
    cleaned = normalize_domain(domain)
    return bool(cleaned and _DOMAIN_RE.match(cleaned))


def parse_query(raw: bytes) -> tuple[str, str, str | None]:
    """Parse JSON or plain-text query bytes into `(domain, rtype, error_status)`."""
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return "", "A", "FORMERR"

    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            return "", "A", "FORMERR"
        if not isinstance(obj, dict):
            return "", "A", "FORMERR"
        domain = normalize_domain(str(obj.get("domain", "")))
        rtype = str(obj.get("type", "A")).strip().upper() or "A"
    else:
        parts = text.split()
        if len(parts) > 2:
            return "", "A", "FORMERR"
        domain = normalize_domain(parts[0])
        rtype = parts[1].strip().upper() if len(parts) == 2 else "A"

    if not is_valid_domain(domain):
        return domain, rtype, "FORMERR"
    if rtype not in VALID_RECORD_TYPES:
        return domain, rtype, "NOTIMP"
    return domain, rtype, None


def encode_json(payload: dict[str, Any]) -> bytes:
    """Serialize a dictionary as UTF-8 JSON bytes."""
    return json.dumps(payload).encode("utf-8")


def send_tcp_frame(sock: socket.socket, payload: bytes) -> None:
    """Send a length-prefixed frame (4-byte big-endian length + payload)."""
    sock.sendall(struct.pack("!I", len(payload)) + payload)


def recv_exact(sock: socket.socket, size: int) -> bytes:
    """Read exactly `size` bytes from a TCP socket, raising EOFError on short read."""
    chunks: list[bytes] = []
    received = 0
    while received < size:
        chunk = sock.recv(size - received)
        if not chunk:
            raise EOFError("Connection closed before full frame arrived")
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks)


def recv_tcp_frame(sock: socket.socket) -> bytes:
    """Receive one length-prefixed TCP frame."""
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)
    if length > 1_048_576:
        raise ValueError(f"Frame too large: {length}")
    return recv_exact(sock, length)
