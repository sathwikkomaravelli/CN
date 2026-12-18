"""Interactive and CLI DNS Client supporting UDP and TCP."""

from __future__ import annotations

import argparse
import json
import socket
import time
from typing import Any

from dns_protocol import encode_json, recv_tcp_frame, send_tcp_frame


def query_dns(
    domain: str,
    rtype: str = "A",
    host: str = "127.0.0.1",
    port: int = 8053,
    protocol: str = "udp",
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Send one DNS query over UDP or TCP and return the decoded response dictionary."""
    payload = encode_json({"domain": domain, "type": rtype.upper()})
    start = time.perf_counter()

    if protocol == "tcp":
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host, port))
            send_tcp_frame(sock, payload)
            raw = recv_tcp_frame(sock)
    else:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.sendto(payload, (host, port))
            raw, _ = sock.recvfrom(4096)

    resp = json.loads(raw.decode("utf-8"))
    resp.setdefault("latency_ms", round((time.perf_counter() - start) * 1000, 2))
    return resp


def format_response(resp: dict[str, Any]) -> str:
    """Format a DNS response dictionary into human-readable lines."""
    ips = ", ".join(resp.get("records", [])) or "(none)"
    lines = [
        f"Domain      : {resp.get('domain')}",
        f"Record Type : {resp.get('type')}",
        f"Status      : {resp.get('status')}",
        f"Source      : {resp.get('source')}",
        f"TTL         : {resp.get('ttl')}s",
        f"Latency     : {resp.get('latency_ms')} ms",
    ]
    chain = resp.get("cname_chain") or []
    if chain:
        lines.append(f"CNAME Chain : {' -> '.join(chain)}")
    lines.append(f"Resolved IP : {ips}")
    return "\n".join(lines)


def run_interactive(host: str, port: int, protocol: str) -> None:
    """Run an interactive DNS lookup shell with `:protocol tcp|udp` and `:quit`."""
    current_proto = protocol
    print(f"[DNS Client] Target {host}:{port}. Commands: '<domain> [TYPE]', ':protocol tcp|udp', ':quit'")
    while True:
        try:
            line = input(f"dns[{current_proto}]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in (":quit", "/quit"):
            break
        if line.startswith(":protocol"):
            parts = line.split()
            if len(parts) == 2 and parts[1].lower() in ("tcp", "udp"):
                current_proto = parts[1].lower()
                print(f"Switched protocol to {current_proto.upper()}")
            else:
                print("Usage: :protocol tcp|udp")
            continue

        parts = line.split()
        domain = parts[0]
        rtype = parts[1].upper() if len(parts) > 1 else "A"
        try:
            resp = query_dns(domain, rtype, host=host, port=port, protocol=current_proto)
            print(format_response(resp))
        except OSError as exc:
            print(f"Error: {exc}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UDP/TCP DNS Client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8053)
    parser.add_argument("--protocol", choices=("udp", "tcp"), default="udp")
    parser.add_argument("--domain", help="Domain name to query non-interactively")
    parser.add_argument("--type", default="A", help="Record type (A, AAAA, CNAME, ANY)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON response")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.domain:
        resp = query_dns(args.domain, args.type, host=args.host, port=args.port, protocol=args.protocol)
        if args.json:
            print(json.dumps(resp, indent=2))
        else:
            print(format_response(resp))
        return
    run_interactive(args.host, args.port, args.protocol)


if __name__ == "__main__":
    main()
