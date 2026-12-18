"""Transport-layer Echo Server supporting TCP, UDP, or both concurrently."""

from __future__ import annotations

import argparse
import socket
import threading


def handle_tcp_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    """Echo all received bytes back to a connected TCP client."""
    print(f"[TCP Echo] Client connected: {addr[0]}:{addr[1]}")
    try:
        with conn:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                text = data.decode("utf-8", errors="replace")
                print(f"[TCP Echo] {addr[0]}:{addr[1]} -> {text!r} ({len(data)} bytes)")
                conn.sendall(data)
    except OSError as exc:
        print(f"[TCP Echo] Error ({addr[0]}:{addr[1]}): {exc}")
    finally:
        print(f"[TCP Echo] Client disconnected: {addr[0]}:{addr[1]}")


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
                    target=handle_tcp_client,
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
                text = data.decode("utf-8", errors="replace")
                print(f"[UDP Echo] {addr[0]}:{addr[1]} -> {text!r} ({len(data)} bytes)")
                server.sendto(data, addr)
        except KeyboardInterrupt:
            print("\n[UDP Echo Server] Shutting down.")


def run_both_echo_servers(host: str = "127.0.0.1", port: int = 5000) -> None:
    """Run TCP and UDP echo servers concurrently on the same port."""
    stop_event = threading.Event()
    tcp_thread = threading.Thread(
        target=run_tcp_echo_server,
        args=(host, port, stop_event),
        daemon=True,
    )
    udp_thread = threading.Thread(
        target=run_udp_echo_server,
        args=(host, port, stop_event),
        daemon=True,
    )
    tcp_thread.start()
    udp_thread.start()
    try:
        while tcp_thread.is_alive() and udp_thread.is_alive():
            tcp_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        print("\n[Echo Server] Shutting down TCP and UDP servers.")
        stop_event.set()
        tcp_thread.join(timeout=2)
        udp_thread.join(timeout=2)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transport-layer Echo Server (TCP / UDP)")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Port to bind (default: 5000)")
    parser.add_argument(
        "--protocol",
        choices=("tcp", "udp", "both"),
        default="tcp",
        help="Transport protocol to use (default: tcp)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.protocol == "both":
        run_both_echo_servers(args.host, args.port)
    elif args.protocol == "udp":
        run_udp_echo_server(args.host, args.port)
    else:
        run_tcp_echo_server(args.host, args.port)


if __name__ == "__main__":
    main()
