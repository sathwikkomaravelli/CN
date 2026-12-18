"""CN Lab: Transport-Layer Echo Server, Echo Client, and Chat Application.

Implements:
1. Echo Server (TCP / UDP)
2. Echo Client (TCP / UDP)
3. Multi-Client Chat Server (TCP)
4. Chat Client (TCP)

Run interactively (for VS Code Run button):
    python cn_lab.py

Or run directly by mode (for Command Prompt / terminal):
    python cn_lab.py echo-server --host 127.0.0.1 --port 5000 --protocol tcp
    python cn_lab.py echo-client --host 127.0.0.1 --port 5000 --protocol tcp
    python cn_lab.py chat-server --host 127.0.0.1 --port 5001
    python cn_lab.py chat-client --host 127.0.0.1 --port 5001 --username Alice
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading


# ---------------------------------------------------------------------------
# Echo Server & Echo Client (TCP / UDP)
# ---------------------------------------------------------------------------

def recv_exact(sock: socket.socket, size: int) -> bytes:
    """Read `size` bytes from a TCP stream unless the peer closes early."""
    chunks: list[bytes] = []
    received = 0
    while received < size:
        chunk = sock.recv(size - received)
        if not chunk:
            break
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks)


def _handle_tcp_echo_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    print(f"[TCP Echo] Connected: {addr[0]}:{addr[1]}")
    try:
        with conn:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(data)
    except OSError as exc:
        print(f"[TCP Echo] Error ({addr[0]}:{addr[1]}): {exc}")
    finally:
        print(f"[TCP Echo] Disconnected: {addr[0]}:{addr[1]}")


def run_tcp_echo_server(
    host: str = "127.0.0.1",
    port: int = 5000,
    stop_event: threading.Event | None = None,
    ready_callback=None,
) -> None:
    """Start a multithreaded TCP echo server."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()
        server.settimeout(0.5)

        actual_host, actual_port = server.getsockname()
        print(f"[TCP Echo Server] Listening on {actual_host}:{actual_port}")
        if ready_callback:
            ready_callback((actual_host, actual_port))

        try:
            while stop_event is None or not stop_event.is_set():
                try:
                    conn, addr = server.accept()
                except TimeoutError:
                    continue
                threading.Thread(
                    target=_handle_tcp_echo_client,
                    args=(conn, addr),
                    daemon=True,
                ).start()
        except KeyboardInterrupt:
            print("\n[TCP Echo Server] Shutting down.")


def run_udp_echo_server(
    host: str = "127.0.0.1",
    port: int = 5000,
    stop_event: threading.Event | None = None,
    ready_callback=None,
) -> None:
    """Start a UDP echo server."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind((host, port))
        server.settimeout(0.5)

        actual_host, actual_port = server.getsockname()
        print(f"[UDP Echo Server] Listening on {actual_host}:{actual_port}")
        if ready_callback:
            ready_callback((actual_host, actual_port))

        try:
            while stop_event is None or not stop_event.is_set():
                try:
                    data, addr = server.recvfrom(4096)
                except TimeoutError:
                    continue
                server.sendto(data, addr)
        except KeyboardInterrupt:
            print("\n[UDP Echo Server] Shutting down.")


def tcp_echo_once(host: str, port: int, message: str, timeout: float = 5.0) -> str:
    """Send one message over TCP and return the echoed text."""
    payload = message.encode("utf-8")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect((host, port))
        client.sendall(payload)
        return recv_exact(client, len(payload)).decode("utf-8")


def udp_echo_once(host: str, port: int, message: str, timeout: float = 5.0) -> str:
    """Send one datagram over UDP and return the echoed text."""
    payload = message.encode("utf-8")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.settimeout(timeout)
        client.sendto(payload, (host, port))
        echoed, _ = client.recvfrom(4096)
        return echoed.decode("utf-8")


def run_echo_client(host: str = "127.0.0.1", port: int = 5000, protocol: str = "tcp") -> None:
    """Run an interactive TCP or UDP echo client."""
    if protocol == "udp":
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.settimeout(5.0)
            print(f"[UDP Echo Client] Target {host}:{port}. Type '/quit' to exit.")
            while True:
                try:
                    text = input("You> ")
                except (EOFError, KeyboardInterrupt):
                    print()
                    break
                if text.strip() == "/quit":
                    break
                if not text:
                    continue
                client.sendto(text.encode("utf-8"), (host, port))
                echoed, _ = client.recvfrom(4096)
                print(f"Echo> {echoed.decode('utf-8')}")
        return

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.connect((host, port))
        print(f"[TCP Echo Client] Connected to {host}:{port}. Type '/quit' to exit.")
        while True:
            try:
                text = input("You> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.strip() == "/quit":
                break
            if not text:
                continue
            payload = text.encode("utf-8")
            client.sendall(payload)
            echoed = recv_exact(client, len(payload))
            print(f"Echo> {echoed.decode('utf-8')}")


# ---------------------------------------------------------------------------
# Multi-Client Chat Application (TCP)
# ---------------------------------------------------------------------------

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
        """Send a line to every connected client except `exclude`."""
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

            print(f"[Chat] {username} connected from {addr[0]}:{addr[1]}")
            self._send_line(conn, f"[Server] Welcome, {username}! Type '/quit' to exit.")
            self.broadcast(f"[Server] {username} joined the chat.", exclude=conn)

            for raw_line in reader:
                if self._stop_event.is_set():
                    break
                text = raw_line.rstrip("\r\n")
                if text.strip() == "/quit":
                    break
                if text:
                    self.broadcast(f"[{username}] {text}", exclude=conn)
        except OSError:
            pass
        finally:
            removed = self._remove_client(conn)
            if removed:
                print(f"[Chat] {removed} disconnected")
                self.broadcast(f"[Server] {removed} left the chat.")

    def start(self, ready_callback=None) -> None:
        """Bind, listen, and accept chat clients until stopped."""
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
        """Stop the chat server and close all connected client sockets."""
        self._stop_event.set()
        with self._lock:
            conns = list(self._clients.keys())
            self._clients.clear()
        for conn in conns:
            try:
                conn.close()
            except OSError:
                pass


class ChatClient:
    """Interactive TCP chat client with a background receive thread."""

    def __init__(self, host: str, port: int, username: str) -> None:
        self.host = host
        self.port = port
        self.username = username.strip() or "Anonymous"
        self._sock: socket.socket | None = None
        self._stop_event = threading.Event()

    def connect(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((self.host, self.port))
        sock.sendall((self.username + "\n").encode("utf-8"))
        self._sock = sock

    def send_message(self, message: str) -> None:
        if self._sock is None:
            raise RuntimeError("Client is not connected")
        self._sock.sendall((message + "\n").encode("utf-8"))

    def receive_lines(self, on_message) -> None:
        if self._sock is None:
            return
        try:
            reader = self._sock.makefile("r", encoding="utf-8", errors="replace", newline="\n")
            for raw_line in reader:
                if self._stop_event.is_set():
                    break
                on_message(raw_line.rstrip("\r\n"))
        except OSError:
            pass
        finally:
            self._stop_event.set()

    def close(self) -> None:
        self._stop_event.set()
        if self._sock is not None:
            try:
                self._sock.sendall(b"/quit\n")
            except OSError:
                pass
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def run_interactive(self) -> None:
        self.connect()
        print(f"[TCP Chat Client] Connected to {self.host}:{self.port} as '{self.username}'.")
        threading.Thread(target=self.receive_lines, args=(print,), daemon=True).start()
        try:
            while not self._stop_event.is_set():
                try:
                    text = input()
                except (EOFError, KeyboardInterrupt):
                    break
                if text.strip() == "/quit":
                    break
                if text:
                    self.send_message(text)
        finally:
            self.close()


# ---------------------------------------------------------------------------
# Interactive Menu & CLI Dispatcher
# ---------------------------------------------------------------------------

def _prompt_with_default(prompt: str, default: str) -> str:
    value = input(f"{prompt} [{default}]: ").strip()
    return value or default


def run_menu() -> None:
    """Interactive menu when running `python cn_lab.py` without arguments."""
    print("=== CN Lab: Transport Layer Socket Programs ===")
    print("1. Echo Server (TCP / UDP)")
    print("2. Echo Client (TCP / UDP)")
    print("3. Chat Server (TCP)")
    print("4. Chat Client (TCP)")
    print("5. Exit")

    choice = input("Select an option (1-5): ").strip()
    if choice == "1":
        protocol = _prompt_with_default("Protocol (tcp/udp)", "tcp").lower()
        host = _prompt_with_default("Host", "127.0.0.1")
        port = int(_prompt_with_default("Port", "5000"))
        if protocol == "udp":
            run_udp_echo_server(host, port)
        else:
            run_tcp_echo_server(host, port)
    elif choice == "2":
        protocol = _prompt_with_default("Protocol (tcp/udp)", "tcp").lower()
        host = _prompt_with_default("Server Host", "127.0.0.1")
        port = int(_prompt_with_default("Server Port", "5000"))
        run_echo_client(host, port, protocol)
    elif choice == "3":
        host = _prompt_with_default("Host", "127.0.0.1")
        port = int(_prompt_with_default("Port", "5001"))
        ChatServer(host, port).start()
    elif choice == "4":
        host = _prompt_with_default("Server Host", "127.0.0.1")
        port = int(_prompt_with_default("Server Port", "5001"))
        username = _prompt_with_default("Username", "Alice")
        ChatClient(host, port, username).run_interactive()
    elif choice == "5":
        return
    else:
        print("Invalid selection.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CN Lab: Echo Server, Echo Client, and Chat Application"
    )
    subparsers = parser.add_subparsers(dest="mode")

    p_es = subparsers.add_parser("echo-server", help="Start TCP/UDP Echo Server")
    p_es.add_argument("--host", default="127.0.0.1")
    p_es.add_argument("--port", type=int, default=5000)
    p_es.add_argument("--protocol", choices=("tcp", "udp"), default="tcp")

    p_ec = subparsers.add_parser("echo-client", help="Start TCP/UDP Echo Client")
    p_ec.add_argument("--host", default="127.0.0.1")
    p_ec.add_argument("--port", type=int, default=5000)
    p_ec.add_argument("--protocol", choices=("tcp", "udp"), default="tcp")
    p_ec.add_argument("--message", help="Send a single message and exit")

    p_cs = subparsers.add_parser("chat-server", help="Start Multi-Client TCP Chat Server")
    p_cs.add_argument("--host", default="127.0.0.1")
    p_cs.add_argument("--port", type=int, default=5001)

    p_cc = subparsers.add_parser("chat-client", help="Start TCP Chat Client")
    p_cc.add_argument("--host", default="127.0.0.1")
    p_cc.add_argument("--port", type=int, default=5001)
    p_cc.add_argument("--username", help="Chat username")

    return parser


def main(argv: list[str] | None = None) -> None:
    args_list = sys.argv[1:] if argv is None else argv
    if not args_list:
        run_menu()
        return

    args = build_parser().parse_args(args_list)
    if args.mode == "echo-server":
        if args.protocol == "udp":
            run_udp_echo_server(args.host, args.port)
        else:
            run_tcp_echo_server(args.host, args.port)
    elif args.mode == "echo-client":
        if args.message is not None:
            reply = (
                udp_echo_once(args.host, args.port, args.message)
                if args.protocol == "udp"
                else tcp_echo_once(args.host, args.port, args.message)
            )
            print(f"Echo> {reply}")
        else:
            run_echo_client(args.host, args.port, args.protocol)
    elif args.mode == "chat-server":
        ChatServer(args.host, args.port).start()
    elif args.mode == "chat-client":
        username = args.username or input("Enter username: ").strip() or "Anonymous"
        ChatClient(args.host, args.port, username).run_interactive()


if __name__ == "__main__":
    main()
