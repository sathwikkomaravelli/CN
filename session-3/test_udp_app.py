"""Unit and integration tests for Session 3 UDP Chat & 2D Game Server."""

from __future__ import annotations

import queue
import threading
import unittest

from udp_client import UDPGameChatClient
from udp_server import UDPGameChatServer


class TestUDPApp(unittest.TestCase):
    def setUp(self) -> None:
        self.server = UDPGameChatServer("127.0.0.1", 0, arena_limit=20)
        self.server.start_background()

    def tearDown(self) -> None:
        self.server.stop()

    def test_join_chat_move_ping_and_state(self) -> None:
        c1 = UDPGameChatClient("127.0.0.1", self.server.port, "client1")
        c2 = UDPGameChatClient("127.0.0.1", self.server.port, "client2")
        c1_events: queue.Queue[dict] = queue.Queue()
        c2_events: queue.Queue[dict] = queue.Queue()

        try:
            ack1 = c1.join()
            self.assertEqual(ack1["action"], "JOIN")
            self.assertEqual(ack1["name"], "client1")

            threading.Thread(target=c1.listen_loop, args=(c1_events.put,), daemon=True).start()

            ack2 = c2.join()
            self.assertEqual(ack2["name"], "client2")
            threading.Thread(target=c2.listen_loop, args=(c2_events.put,), daemon=True).start()

            joined = c1_events.get(timeout=3)
            self.assertEqual(joined["type"], "JOIN")
            self.assertEqual(joined["name"], "client2")

            c1._send("CHAT", message="hello udp", name="client1")
            chat_evt = c2_events.get(timeout=3)
            self.assertEqual(chat_evt["type"], "CHAT")
            self.assertEqual(chat_evt["message"], "hello udp")

            c2._send("MOVE", dx=0, dy=1, name="client2")
            move_evt = c1_events.get(timeout=3)
            while move_evt["type"] == "ACK":
                move_evt = c1_events.get(timeout=3)
            self.assertEqual(move_evt["type"], "MOVE")
            self.assertEqual((move_evt["x"], move_evt["y"]), (0, 1))

            c1._send("PING")
            pong = c1_events.get(timeout=3)
            while pong["type"] != "PONG":
                pong = c1_events.get(timeout=3)
            self.assertEqual(pong["type"], "PONG")
        finally:
            c1.close()
            c2.close()


if __name__ == "__main__":
    unittest.main()
