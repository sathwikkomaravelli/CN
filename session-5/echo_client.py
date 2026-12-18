"""Transport-layer Echo Client supporting TCP (default) and UDP."""

from __future__ import annotations

import argparse
import socket
import time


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


def tcp_echo_once(host: str, port: int, message: str, timeout: float = 5.0) -> tuple[str, float]:
    """Send one message over TCP and return `(echoed_text, rtt_ms)`."""
    payload = message.encode("utf-8")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect((host, port))
        start = time.perf_counter()
        client.sendall(payload)
        echoed = recv_exact(client, len(payload))
        rtt_ms = (time.perf_counter() - start) * 1000
    return echoed.decode("utf-8"), rtt_ms


def udp_echo_once(host: str, port: int, message: str, timeout: float = 5.0) -> tuple[str, float]:
    """Send one datagram over UDP and return `(echoed_text, rtt_ms)`."""
    payload = message.encode("utf-8")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.settimeout(timeout)
        start = time.perf_counter()
        client.sendto(payload, (host, port))
        echoed, _ = client.recvfrom(4096)
        rtt_ms = (time.perf_counter() - start) * 1000
    return echoed.decode("utf-8"), rtt_ms


def run_interactive_tcp(host: str, port: int) -> None:
    """Run an interactive TCP echo session."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.connect((host, port))
        print(f"[TCP Echo Client] Connected to {host}:{port}. Type '/quit' to exit.")
        while True:
            try:
                text = input("echo[tcp]> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.strip() in ("/quit", ":quit"):
                break
            if not text:
                continue
            payload = text.encode("utf-8")
            start = time.perf_counter()
            client.sendall(payload)
            echoed = recv_exact(client, len(payload))
            rtt_ms = (time.perf_counter() - start) * 1000
            print(f"Echo> {echoed.decode('utf-8')} ({len(payload)} bytes, {rtt_ms:.2f} ms)")


def run_interactive_udp(host: str, port: int) -> None:
    """Run an interactive UDP echo session."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.settimeout(5.0)
        print(f"[UDP Echo Client] Target {host}:{port}. Type '/quit' to exit.")
        while True:
            try:
                text = input("echo[udp]> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.strip() in ("/quit", ":quit"):
                break
            if not text:
                continue
            payload = text.encode("utf-8")
            start = time.perf_counter()
            client.sendto(payload, (host, port))
            echoed, _ = client.recvfrom(4096)
            rtt_ms = (time.perf_counter() - start) * 1000
            print(f"Echo> {echoed.decode('utf-8')} ({len(payload)} bytes, {rtt_ms:.2f} ms)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transport-layer Echo Client (TCP / UDP)")
    parser.add_argument("--host", default="127.0.0.1", help="Server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Server port (default: 5000)")
    parser.add_argument(
        "--protocol",
        choices=("tcp", "udp"),
        default="tcp",
        help="Transport protocol to use (default: tcp)",
    )
    parser.add_argument("--message", help="Send a single message and exit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.message is not None:
        if args.protocol == "udp":
            reply, rtt_ms = udp_echo_once(args.host, args.port, args.message)
        else:
            reply, rtt_ms = tcp_echo_once(args.host, args.port, args.message)
        size = len(args.message.encode("utf-8"))
        print(f"Echo> {reply} ({size} bytes, {rtt_ms:.2f} ms)")
        return

    if args.protocol == "udp":
        run_interactive_udp(args.host, args.port)
    else:
        run_interactive_tcp(args.host, args.port)


if __name__ == "__main__":
    main()
