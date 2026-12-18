"""Unit and socket integration tests for Echo and Multi-Client Chat."""

from __future__ import annotations

import queue
import threading
import unittest

from chat_client import ChatClient
from chat_server import ChatServer
from echo_client import tcp_echo_once, udp_echo_once
from echo_server import run_tcp_echo_server, run_udp_echo_server


class TestEchoApplications(unittest.TestCase):
    def test_tcp_echo_server_and_client(self) -> None:
        stop_event = threading.Event()
        ready: queue.Queue[tuple[str, int]] = queue.Queue()
        server_thread = threading.Thread(
            target=run_tcp_echo_server,
            kwargs={
                "host": "127.0.0.1",
                "port": 0,
                "stop_event": stop_event,
                "ready_callback": ready.put,
            },
            daemon=True,
        )
        server_thread.start()
        host, port = ready.get(timeout=3)
        try:
            reply, rtt_ms = tcp_echo_once(host, port, "hello server")
            self.assertEqual(reply, "hello server")
            self.assertGreaterEqual(rtt_ms, 0.0)
        finally:
            stop_event.set()
            server_thread.join(timeout=3)

    def test_udp_echo_server_and_client(self) -> None:
        stop_event = threading.Event()
        ready: queue.Queue[tuple[str, int]] = queue.Queue()
        server_thread = threading.Thread(
            target=run_udp_echo_server,
            kwargs={
                "host": "127.0.0.1",
                "port": 0,
                "stop_event": stop_event,
                "ready_callback": ready.put,
            },
            daemon=True,
        )
        server_thread.start()
        host, port = ready.get(timeout=3)
        try:
            reply, rtt_ms = udp_echo_once(host, port, "hello udp")
            self.assertEqual(reply, "hello udp")
            self.assertGreaterEqual(rtt_ms, 0.0)
        finally:
            stop_event.set()
            server_thread.join(timeout=3)


class TestChatApplication(unittest.TestCase):
    def test_multi_client_chat_client1_and_client2(self) -> None:
        server = ChatServer("127.0.0.1", 0)
        ready: queue.Queue[tuple[str, int]] = queue.Queue()
        server_thread = threading.Thread(
            target=server.start,
            kwargs={"ready_callback": ready.put},
            daemon=True,
        )
        server_thread.start()
        host, port = ready.get(timeout=3)

        c1_msgs: queue.Queue[str] = queue.Queue()
        c2_msgs: queue.Queue[str] = queue.Queue()
        client1 = ChatClient(host, port, "client1")
        client2 = ChatClient(host, port, "client2")

        try:
            client1.connect()
            threading.Thread(
                target=client1.receive_lines,
                args=(c1_msgs.put,),
                daemon=True,
            ).start()
            self.assertIn("Welcome, client1!", c1_msgs.get(timeout=3))

            client2.connect()
            threading.Thread(
                target=client2.receive_lines,
                args=(c2_msgs.put,),
                daemon=True,
            ).start()
            self.assertIn("Welcome, client2!", c2_msgs.get(timeout=3))
            self.assertEqual(c1_msgs.get(timeout=3), "[Server] client2 joined the chat.")

            client1.send_message("hello client2")
            self.assertEqual(c2_msgs.get(timeout=3), "[client1] hello client2")

            client2.send_message("hi client1")
            self.assertEqual(c1_msgs.get(timeout=3), "[client2] hi client1")

            client1.send_message(":users")
            self.assertEqual(c1_msgs.get(timeout=3), "[Server] Online: client1, client2")

            client2.close()
            self.assertEqual(c1_msgs.get(timeout=3), "[Server] client2 left the chat.")
        finally:
            client1.close()
            client2.close()
            server.stop()
            server_thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
