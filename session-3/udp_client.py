"""Interactive and CLI Connectionless UDP Chat & 2D Game Client."""

from __future__ import annotations

import argparse
import json
import socket
import threading
import time
from typing import Any

from udp_protocol import decode_packet, encode_packet, parse_move


class UDPGameChatClient:
    """Connectionless UDP client with asynchronous server event listener."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9053, name: str = "client1") -> None:
        self.host = host
        self.port = port
        self.name = name.strip() or "client1"
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(0.5)
        self._stop_event = threading.Event()

    def _send(self, msg_type: str, **fields: Any) -> None:
        self._sock.sendto(encode_packet(msg_type, **fields), (self.host, self.port))

    def request_once(self, msg_type: str, timeout: float = 3.0, **fields: Any) -> dict[str, Any]:
        """Send one datagram and wait for the matching server reply."""
        self._sock.settimeout(timeout)
        self._send(msg_type, **fields)
        raw, _ = self._sock.recvfrom(4096)
        return decode_packet(raw)

    def join(self) -> dict[str, Any]:
        return self.request_once("JOIN", name=self.name)

    def leave(self) -> None:
        try:
            self._send("LEAVE", name=self.name)
        except OSError:
            pass

    def close(self) -> None:
        self._stop_event.set()
        self.leave()
        try:
            self._sock.close()
        except OSError:
            pass

    def _format_event(self, pkt: dict[str, Any]) -> str | None:
        ptype = pkt.get("type")
        if ptype == "CHAT":
            return f"[CHAT] {pkt.get('name')}: {pkt.get('message')}"
        if ptype == "MOVE":
            return f"[GAME] {pkt.get('name')} moved by ({pkt.get('dx'):+d}, {pkt.get('dy'):+d}) -> ({pkt.get('x')}, {pkt.get('y')})"
        if ptype == "JOIN":
            return f"[SERVER] {pkt.get('name')} joined at (0, 0)"
        if ptype == "LEAVE":
            return f"[SERVER] {pkt.get('name')} left"
        if ptype == "PONG":
            rtt = (time.time() - float(pkt.get("client_ts", time.time()))) * 1000
            return f"PONG seq={pkt.get('seq')} rtt={rtt:.2f} ms"
        if ptype == "STATE":
            players = ", ".join(f"{p['name']}({p['x']},{p['y']})" for p in pkt.get("players", [])) or "(none)"
            return f"[PLAYERS] {players}"
        if ptype == "ACK":
            action = pkt.get("action")
            rtt = (time.time() - float(pkt.get("client_ts", time.time()))) * 1000 if pkt.get("client_ts") else 0.0
            if action == "CHAT":
                return f"  [sent seq={pkt.get('seq')}, peers={pkt.get('peers')}, rtt={rtt:.2f} ms]"
            if action == "MOVE":
                return f"[OK] {pkt.get('name')} moved by ({pkt.get('dx'):+d}, {pkt.get('dy'):+d}) -> ({pkt.get('x')}, {pkt.get('y')}) ({rtt:.2f} ms)"
        return None

    def listen_loop(self, on_event) -> None:
        self._sock.settimeout(0.5)
        while not self._stop_event.is_set():
            try:
                raw, _ = self._sock.recvfrom(4096)
            except TimeoutError:
                continue
            except OSError:
                break
            pkt = decode_packet(raw)
            on_event(pkt)

    def run_interactive(self) -> None:
        ack = self.join()
        self.name = str(ack.get("name", self.name))
        print(f"[UDP Client] Joined {self.host}:{self.port} as '{self.name}'.")
        print("Commands: text to chat | :move up/down/left/right | :players | :ping | :burst N | :quit")

        def _printer(pkt: dict[str, Any]) -> None:
            line = self._format_event(pkt)
            if line:
                print(line)

        threading.Thread(target=self.listen_loop, args=(_printer,), daemon=True).start()
        try:
            while not self._stop_event.is_set():
                try:
                    line = input(f"udp[{self.name}]> ").strip()
                except (EOFError, KeyboardInterrupt):
                    print()
                    break
                if not line:
                    continue
                if line in (":quit", "/quit"):
                    break
                if line.startswith(":move"):
                    arg = line[5:].strip()
                    dx, dy = parse_move(arg)
                    self._send("MOVE", dx=dx, dy=dy, name=self.name)
                elif line == ":players":
                    self._send("STATE")
                elif line == ":ping":
                    self._send("PING")
                elif line.startswith(":burst"):
                    count = 5
                    parts = line.split()
                    if len(parts) == 2 and parts[1].isdigit():
                        count = max(1, min(20, int(parts[1])))
                    for _ in range(count):
                        self._send("PING")
                else:
                    self._send("CHAT", message=line, name=self.name)
        finally:
            self.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Connectionless UDP Chat & Game Client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9053)
    parser.add_argument("--name", "--username", dest="name", default="client1")
    parser.add_argument("--message", help="Send a single chat datagram and exit")
    parser.add_argument("--move", help="Send a single move (up/down/left/right or dx,dy)")
    parser.add_argument("--state", action="store_true", help="Fetch server arena state")
    parser.add_argument("--ping-count", type=int, default=0, help="Send N UDP PINGs and print RTT")
    parser.add_argument("--json", action="store_true", help="Print JSON output for single-shot queries")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.message or args.move or args.state or args.ping_count > 0:
        client = UDPGameChatClient(args.host, args.port, args.name)
        try:
            if args.message:
                client.join()
                reply = client.request_once("CHAT", message=args.message, name=args.name)
                print(json.dumps(reply, indent=2) if args.json else client._format_event(reply))
            elif args.move:
                client.join()
                dx, dy = parse_move(args.move)
                reply = client.request_once("MOVE", dx=dx, dy=dy, name=args.name)
                print(json.dumps(reply, indent=2) if args.json else client._format_event(reply))
            elif args.state:
                reply = client.request_once("STATE")
                print(json.dumps(reply, indent=2) if args.json else client._format_event(reply))
            elif args.ping_count > 0:
                for _ in range(args.ping_count):
                    reply = client.request_once("PING")
                    print(json.dumps(reply) if args.json else client._format_event(reply))
        finally:
            client.close()
        return

    UDPGameChatClient(args.host, args.port, args.name).run_interactive()


if __name__ == "__main__":
    main()
