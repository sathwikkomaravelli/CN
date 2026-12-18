"""Multi-client TCP Chat Server using transport-layer sockets."""

from __future__ import annotations

import argparse
import socket
import threading


class ChatServer:
    """Broadcast-based multi-client TCP chat server."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5001) -> None:
        self.host = host
        self.port = port
        self._clients: dict[socket.socket, str] = {}
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

    def _unique_username(self, requested: str, fallback: str) -> str:
        base = requested.strip() or fallback
        with self._lock:
            existing = set(self._clients.values())
            if base not in existing:
                return base
            suffix = 2
            while f"{base}_{suffix}" in existing:
                suffix += 1
            return f"{base}_{suffix}"

    def _send_line(self, conn: socket.socket, message: str) -> bool:
        try:
            conn.sendall((message + "\n").encode("utf-8"))
            return True
        except OSError:
            return False

    def broadcast(self, message: str, exclude: socket.socket | None = None) -> None:
        """Send a line to all connected clients except `exclude`."""
        with self._lock:
            targets = [conn for conn in self._clients if conn is not exclude]

        dead: list[socket.socket] = []
        for conn in targets:
            if not self._send_line(conn, message):
                dead.append(conn)

        for conn in dead:
            self._remove_client(conn)

    def _remove_client(self, conn: socket.socket) -> str | None:
        with self._lock:
            username = self._clients.pop(conn, None)
        try:
            conn.close()
        except OSError:
            pass
        return username

    def _online_users(self) -> str:
        with self._lock:
            names = list(self._clients.values())
        return ", ".join(names) if names else "(none)"

    def _handle_client(self, conn: socket.socket, addr: tuple[str, int]) -> None:
        conn.settimeout(None)
        fallback_name = f"{addr[0]}:{addr[1]}"

        try:
            reader = conn.makefile("r", encoding="utf-8", errors="replace", newline="\n")
            first_line = reader.readline()
            if not first_line:
                return

            username = self._unique_username(first_line.rstrip("\r\n"), fallback_name)
            with self._lock:
                self._clients[conn] = username

            print(f"[Chat Server] JOIN {username} ({addr[0]}:{addr[1]})")
            self._send_line(
                conn,
                f"[Server] Welcome, {username}! Commands: :users, /quit",
            )
            self.broadcast(f"[Server] {username} joined the chat.", exclude=conn)

            for raw_line in reader:
                if self._stop_event.is_set():
                    break
                text = raw_line.rstrip("\r\n")
                cmd = text.strip()
                if cmd in ("/quit", ":quit"):
                    break
                if cmd == ":users":
                    self._send_line(conn, f"[Server] Online: {self._online_users()}")
                    continue
                if text:
                    print(f"[Chat Server] [{username}] {text}")
                    self.broadcast(f"[{username}] {text}", exclude=conn)
        except OSError:
            pass
        finally:
            removed = self._remove_client(conn)
            if removed:
                print(f"[Chat Server] LEAVE {removed}")
                self.broadcast(f"[Server] {removed} left the chat.")

    def start(self, ready_callback=None) -> None:
        """Bind, listen, and serve chat clients until stopped."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((self.host, self.port))
            server.listen()
            server.settimeout(0.5)

            actual_host, actual_port = server.getsockname()
            self.port = actual_port
            print(f"[TCP Chat Server] Listening on {actual_host}:{actual_port}")
            if ready_callback:
                ready_callback((actual_host, actual_port))

            try:
                while not self._stop_event.is_set():
                    try:
                        conn, addr = server.accept()
                    except TimeoutError:
                        continue
                    threading.Thread(
                        target=self._handle_client,
                        args=(conn, addr),
                        daemon=True,
                    ).start()
            except KeyboardInterrupt:
                print("\n[TCP Chat Server] Shutting down.")
            finally:
                self.stop()

    def stop(self) -> None:
        """Stop accepting connections and close all client sockets."""
        self._stop_event.set()
        with self._lock:
            conns = list(self._clients.keys())
            self._clients.clear()
        for conn in conns:
            try:
                conn.close()
            except OSError:
                pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-client TCP Chat Server")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5001, help="Port to bind (default: 5001)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    ChatServer(args.host, args.port).start()


if __name__ == "__main__":
    main()
