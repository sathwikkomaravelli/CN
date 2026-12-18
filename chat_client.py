"""Interactive TCP Chat Client using transport-layer sockets."""

from __future__ import annotations

import argparse
import socket
import threading


class ChatClient:
    """TCP chat client with concurrent background receiving."""

    def __init__(self, host: str, port: int, name: str) -> None:
        self.host = host
        self.port = port
        self.name = name.strip() or "client1"
        self._sock: socket.socket | None = None
        self._stop_event = threading.Event()

    def connect(self) -> None:
        """Connect over TCP and register this client's name."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((self.host, self.port))
        sock.sendall((self.name + "\n").encode("utf-8"))
        self._sock = sock

    def send_message(self, message: str) -> None:
        """Send a single chat line to the server."""
        if self._sock is None:
            raise RuntimeError("Client is not connected")
        self._sock.sendall((message + "\n").encode("utf-8"))

    def receive_lines(self, on_message) -> None:
        """Listen for incoming server lines until closed."""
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
        """Send `/quit` and close the TCP socket."""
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
        """Run an interactive terminal chat session."""
        self.connect()
        print(f"[TCP Chat Client] Connected to {self.host}:{self.port} as '{self.name}'.")
        threading.Thread(target=self.receive_lines, args=(print,), daemon=True).start()

        try:
            while not self._stop_event.is_set():
                try:
                    text = input(f"chat[{self.name}]> ")
                except (EOFError, KeyboardInterrupt):
                    print()
                    break
                if text.strip() in ("/quit", ":quit"):
                    break
                if text:
                    self.send_message(text)
        finally:
            self.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TCP Chat Client")
    parser.add_argument("--host", default="127.0.0.1", help="Server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5001, help="Server port (default: 5001)")
    parser.add_argument("--name", "--username", dest="name", help="Client name (e.g. client1)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    name = args.name
    if not name:
        name = input("Enter client name [client1]: ").strip() or "client1"
    ChatClient(args.host, args.port, name).run_interactive()


if __name__ == "__main__":
    main()
