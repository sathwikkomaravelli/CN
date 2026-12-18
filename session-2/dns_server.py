"""Multi-threaded UDP/TCP DNS Server with local zone file, TTL cache, and upstream fallback."""

from __future__ import annotations

import argparse
import json
import socket
import threading
import time
from pathlib import Path
from typing import Any

from dns_protocol import encode_json, normalize_domain, parse_query, recv_tcp_frame, send_tcp_frame

DEFAULT_RECORDS_PATH = Path(__file__).resolve().parent / "dns_records.json"


class DNSResolver:
    """Resolves DNS queries using local zone records, a TTL cache, and optional OS DNS."""

    def __init__(self, records_path: Path = DEFAULT_RECORDS_PATH, allow_upstream: bool = True) -> None:
        self.records_path = Path(records_path)
        self.allow_upstream = allow_upstream
        self._records = self._load_records()
        self._cache: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def _load_records(self) -> dict[str, dict[str, Any]]:
        if not self.records_path.exists():
            return {}
        raw = json.loads(self.records_path.read_text(encoding="utf-8"))
        return {normalize_domain(k): v for k, v in raw.items()}

    def _cache_get(self, domain: str, rtype: str) -> dict[str, Any] | None:
        key = (domain, rtype)
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            expires_at, payload = entry
            if time.monotonic() >= expires_at:
                del self._cache[key]
                return None
            cached = dict(payload)
            cached["ttl"] = max(1, int(expires_at - time.monotonic()))
            cached["source"] = "CACHE"
            return cached

    def _cache_set(self, domain: str, rtype: str, payload: dict[str, Any]) -> None:
        ttl = int(payload.get("ttl", 0))
        if ttl <= 0 or payload.get("status") != "NOERROR":
            return
        with self._lock:
            self._cache[(domain, rtype)] = (time.monotonic() + ttl, dict(payload))

    def _resolve_local(self, domain: str, rtype: str) -> dict[str, Any] | None:
        current = domain
        cname_chain: list[str] = []
        visited: set[str] = set()

        while True:
            if current in visited:
                return {
                    "domain": domain,
                    "type": rtype,
                    "status": "SERVFAIL",
                    "source": "LOCAL",
                    "ttl": 0,
                    "cname_chain": cname_chain,
                    "records": [],
                    "error": "CNAME loop detected",
                }
            visited.add(current)

            entry = self._records.get(current)
            if entry is None:
                if cname_chain:
                    return None
                return None

            ttl = int(entry.get("ttl", 60))
            if "CNAME" in entry:
                target = normalize_domain(str(entry["CNAME"]))
                if rtype == "CNAME":
                    return {
                        "domain": domain,
                        "type": rtype,
                        "status": "NOERROR",
                        "source": "LOCAL",
                        "ttl": ttl,
                        "cname_chain": cname_chain,
                        "records": [target],
                    }
                cname_chain.append(target)
                current = target
                continue

            if rtype == "ANY":
                ips = list(entry.get("A", [])) + list(entry.get("AAAA", []))
            else:
                ips = list(entry.get(rtype, []))

            return {
                "domain": domain,
                "type": rtype,
                "status": "NOERROR",
                "source": "LOCAL",
                "ttl": ttl,
                "cname_chain": cname_chain,
                "records": ips,
            }

    def _resolve_upstream(self, domain: str, rtype: str) -> dict[str, Any]:
        family = {
            "A": socket.AF_INET,
            "AAAA": socket.AF_INET6,
            "ANY": socket.AF_UNSPEC,
        }.get(rtype, socket.AF_INET)

        if rtype == "CNAME":
            return {
                "domain": domain,
                "type": rtype,
                "status": "NOERROR",
                "source": "UPSTREAM",
                "ttl": 60,
                "cname_chain": [],
                "records": [],
            }

        try:
            infos = socket.getaddrinfo(domain, None, family, socket.SOCK_STREAM)
            ips = list(dict.fromkeys(info[4][0] for info in infos))
            return {
                "domain": domain,
                "type": rtype,
                "status": "NOERROR" if ips else "NXDOMAIN",
                "source": "UPSTREAM",
                "ttl": 60,
                "cname_chain": [],
                "records": ips,
            }
        except socket.gaierror:
            return {
                "domain": domain,
                "type": rtype,
                "status": "NXDOMAIN",
                "source": "UPSTREAM",
                "ttl": 0,
                "cname_chain": [],
                "records": [],
            }

    def resolve(self, raw_query: bytes) -> dict[str, Any]:
        start = time.perf_counter()
        domain, rtype, error_status = parse_query(raw_query)
        if error_status is not None:
            return {
                "domain": domain,
                "type": rtype,
                "status": error_status,
                "source": "LOCAL",
                "ttl": 0,
                "cname_chain": [],
                "records": [],
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            }

        cached = self._cache_get(domain, rtype)
        if cached is not None:
            cached["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
            return cached

        result = self._resolve_local(domain, rtype)
        if result is None:
            if self.allow_upstream:
                result = self._resolve_upstream(domain, rtype)
            else:
                result = {
                    "domain": domain,
                    "type": rtype,
                    "status": "NXDOMAIN",
                    "source": "LOCAL",
                    "ttl": 0,
                    "cname_chain": [],
                    "records": [],
                }

        self._cache_set(domain, rtype, result)
        result["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
        return result


class DNSServer:
    """Concurrent UDP and/or TCP DNS socket server."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8053,
        protocol: str = "both",
        records_path: Path = DEFAULT_RECORDS_PATH,
        allow_upstream: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.protocol = protocol
        self.resolver = DNSResolver(records_path=records_path, allow_upstream=allow_upstream)
        self._stop_event = threading.Event()
        self.udp_port: int | None = None
        self.tcp_port: int | None = None

    def _log(self, proto: str, addr: tuple[str, int], resp: dict[str, Any]) -> None:
        ips = ", ".join(resp.get("records", [])) or "-"
        print(
            f"[{proto}] {addr[0]}:{addr[1]} | {resp.get('domain')} {resp.get('type')} -> "
            f"{resp.get('status')} ({resp.get('source')}, {resp.get('latency_ms')} ms) [{ips}]"
        )

    def _serve_udp(self, ready_event: threading.Event | None = None) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((self.host, self.port))
            sock.settimeout(0.5)
            _, actual_port = sock.getsockname()
            self.udp_port = actual_port
            print(f"[DNS Server] UDP listening on {self.host}:{actual_port}")
            if ready_event:
                ready_event.set()
            while not self._stop_event.is_set():
                try:
                    data, addr = sock.recvfrom(4096)
                except TimeoutError:
                    continue
                resp = self.resolver.resolve(data)
                self._log("UDP", addr, resp)
                sock.sendto(encode_json(resp), addr)

    def _handle_tcp_conn(self, conn: socket.socket, addr: tuple[str, int]) -> None:
        try:
            with conn:
                conn.settimeout(5.0)
                data = recv_tcp_frame(conn)
                resp = self.resolver.resolve(data)
                self._log("TCP", addr, resp)
                send_tcp_frame(conn, encode_json(resp))
        except (EOFError, TimeoutError, OSError, ValueError):
            pass

    def _serve_tcp(self, ready_event: threading.Event | None = None) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self.host, self.port))
            sock.listen()
            sock.settimeout(0.5)
            _, actual_port = sock.getsockname()
            self.tcp_port = actual_port
            print(f"[DNS Server] TCP listening on {self.host}:{actual_port}")
            if ready_event:
                ready_event.set()
            while not self._stop_event.is_set():
                try:
                    conn, addr = sock.accept()
                except TimeoutError:
                    continue
                threading.Thread(target=self._handle_tcp_conn, args=(conn, addr), daemon=True).start()

    def start_background(self) -> None:
        """Start enabled protocol servers in daemon threads and wait until bound."""
        events: list[threading.Event] = []
        if self.protocol in ("udp", "both"):
            ev = threading.Event()
            events.append(ev)
            threading.Thread(target=self._serve_udp, args=(ev,), daemon=True).start()
        if self.protocol in ("tcp", "both"):
            ev = threading.Event()
            events.append(ev)
            threading.Thread(target=self._serve_tcp, args=(ev,), daemon=True).start()
        for ev in events:
            ev.wait(timeout=3.0)

    def run_forever(self) -> None:
        self.start_background()
        try:
            while not self._stop_event.is_set():
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\n[DNS Server] Shutting down.")
            self.stop()

    def stop(self) -> None:
        self._stop_event.set()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-threaded UDP/TCP DNS Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8053)
    parser.add_argument("--protocol", choices=("udp", "tcp", "both"), default="both")
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS_PATH)
    parser.add_argument("--no-upstream", action="store_true", help="Disable OS upstream DNS fallback")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    DNSServer(
        host=args.host,
        port=args.port,
        protocol=args.protocol,
        records_path=args.records,
        allow_upstream=not args.no_upstream,
    ).run_forever()


if __name__ == "__main__":
    main()
