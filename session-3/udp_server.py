"""Connectionless UDP Real-Time Chat & 2D Game Server."""

from __future__ import annotations

import argparse
import socket
import threading
import time
from typing import Any

from udp_protocol import decode_packet, encode_packet


class UDPGameChatServer:
    """Tracks UDP peer endpoints, broadcasts chat/moves, and enforces arena bounds."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9053, arena_limit: int = 20) -> None:
        self.host = host
        self.port = port
        self.arena_limit = arena_limit
        self._peers: dict[tuple[str, int], dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._sock: socket.socket | None = None
        self._seq = 0

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _clamp(self, val: int) -> int:
        return max(-self.arena_limit, min(self.arena_limit, val))

    def _unique_name(self, requested: str, addr: tuple[str, int]) -> str:
        base = requested.strip() or f"{addr[0]}:{addr[1]}"
        existing = {p["name"] for a, p in self._peers.items() if a != addr}
        if base not in existing:
            return base
        idx = 2
        while f"{base}_{idx}" in existing:
            idx += 1
        return f"{base}_{idx}"

    def _send(self, payload: bytes, addr: tuple[str, int]) -> None:
        if self._sock is not None:
            try:
                self._sock.sendto(payload, addr)
            except OSError:
                pass

    def _broadcast(self, payload: bytes, exclude: tuple[str, int] | None = None) -> int:
        with self._lock:
            targets = [addr for addr in self._peers if addr != exclude]
        for addr in targets:
            self._send(payload, addr)
        return len(targets)

    def _snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {"name": p["name"], "x": p["x"], "y": p["y"]}
                for p in self._peers.values()
            ]

    def _handle_datagram(self, raw: bytes, addr: tuple[str, int]) -> None:
        msg = decode_packet(raw)
        mtype = msg.get("type", "INVALID")
        seq = self._next_seq()

        if mtype == "JOIN":
            with self._lock:
                name = self._unique_name(str(msg.get("name", "")), addr)
                self._peers[addr] = {"name": name, "x": 0, "y": 0, "last_seen": time.time()}
            print(f"[UDP Server] JOIN {name} from {addr[0]}:{addr[1]}")
            self._send(encode_packet("ACK", action="JOIN", name=name, seq=seq, players=self._snapshot()), addr)
            self._broadcast(encode_packet("JOIN", name=name, x=0, y=0, seq=seq), exclude=addr)

        elif mtype == "CHAT":
            with self._lock:
                peer = self._peers.get(addr)
                if peer is None:
                    name = self._unique_name(str(msg.get("name", "client")), addr)
                    peer = {"name": name, "x": 0, "y": 0, "last_seen": time.time()}
                    self._peers[addr] = peer
                peer["last_seen"] = time.time()
                name = peer["name"]
            text = str(msg.get("message", "")).strip()
            if text:
                print(f"[UDP Server] CHAT [{name}] {text}")
                peers_count = self._broadcast(
                    encode_packet("CHAT", name=name, message=text, seq=seq),
                    exclude=addr,
                )
                self._send(encode_packet("ACK", action="CHAT", seq=seq, peers=peers_count, client_ts=msg.get("ts")), addr)

        elif mtype == "MOVE":
            dx = int(msg.get("dx", 0))
            dy = int(msg.get("dy", 0))
            with self._lock:
                peer = self._peers.get(addr)
                if peer is None:
                    name = self._unique_name(str(msg.get("name", "client")), addr)
                    peer = {"name": name, "x": 0, "y": 0, "last_seen": time.time()}
                    self._peers[addr] = peer
                peer["x"] = self._clamp(peer["x"] + dx)
                peer["y"] = self._clamp(peer["y"] + dy)
                peer["last_seen"] = time.time()
                name, x, y = peer["name"], peer["x"], peer["y"]
            print(f"[UDP Server] MOVE {name} by ({dx:+d}, {dy:+d}) -> ({x}, {y})")
            self._send(encode_packet("ACK", action="MOVE", name=name, dx=dx, dy=dy, x=x, y=y, seq=seq, client_ts=msg.get("ts")), addr)
            self._broadcast(encode_packet("MOVE", name=name, dx=dx, dy=dy, x=x, y=y, seq=seq), exclude=addr)

        elif mtype == "PING":
            self._send(encode_packet("PONG", seq=seq, client_ts=msg.get("ts")), addr)

        elif mtype == "STATE":
            self._send(encode_packet("STATE", seq=seq, players=self._snapshot()), addr)

        elif mtype == "LEAVE":
            with self._lock:
                peer = self._peers.pop(addr, None)
            if peer:
                print(f"[UDP Server] LEAVE {peer['name']}")
                self._broadcast(encode_packet("LEAVE", name=peer["name"], seq=seq), exclude=addr)
            self._send(encode_packet("ACK", action="LEAVE", seq=seq), addr)

    def start_background(self) -> None:
        """Bind and start the UDP server loop in a daemon thread."""
        ready = threading.Event()

        def _loop() -> None:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.bind((self.host, self.port))
                sock.settimeout(0.5)
                self._sock = sock
                _, actual_port = sock.getsockname()
                self.port = actual_port
                print(f"[UDP Server] Listening on {self.host}:{actual_port} (arena=+/-{self.arena_limit})")
                ready.set()
                while not self._stop_event.is_set():
                    try:
                        data, addr = sock.recvfrom(4096)
                    except TimeoutError:
                        continue
                    except OSError:
                        break
                    self._handle_datagram(data, addr)

        threading.Thread(target=_loop, daemon=True).start()
        ready.wait(timeout=3.0)

    def run_forever(self) -> None:
        self.start_background()
        try:
            while not self._stop_event.is_set():
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\n[UDP Server] Shutting down.")
            self.stop()

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Connectionless UDP Chat & Game Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9053)
    parser.add_argument("--arena-limit", type=int, default=20)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    UDPGameChatServer(host=args.host, port=args.port, arena_limit=args.arena_limit).run_forever()


if __name__ == "__main__":
    main()
