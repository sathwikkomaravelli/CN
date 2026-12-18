"""Unit and integration tests for Session 2 DNS Server and Client."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dns_client import query_dns
from dns_server import DNSServer


class TestDNSApp(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.zone_path = Path(self._tmp.name) / "zone.json"
        self.zone_path.write_text(
            json.dumps(
                {
                    "web.local": {"A": ["192.168.1.20"], "AAAA": ["fd00::20"], "ttl": 60},
                    "cdn.local": {"CNAME": "web.local", "ttl": 60},
                    "loop1.local": {"CNAME": "loop2.local", "ttl": 60},
                    "loop2.local": {"CNAME": "loop1.local", "ttl": 60},
                }
            ),
            encoding="utf-8",
        )
        self.server = DNSServer("127.0.0.1", 0, protocol="both", records_path=self.zone_path, allow_upstream=False)
        self.server.start_background()

    def tearDown(self) -> None:
        self.server.stop()
        self._tmp.cleanup()

    def test_udp_local_a_and_cache(self) -> None:
        r1 = query_dns("web.local", "A", port=self.server.udp_port, protocol="udp")
        self.assertEqual(r1["status"], "NOERROR")
        self.assertEqual(r1["source"], "LOCAL")
        self.assertEqual(r1["records"], ["192.168.1.20"])

        r2 = query_dns("web.local", "A", port=self.server.udp_port, protocol="udp")
        self.assertEqual(r2["source"], "CACHE")
        self.assertEqual(r2["records"], ["192.168.1.20"])

    def test_tcp_cname_any_and_errors(self) -> None:
        cname_res = query_dns("cdn.local", "ANY", port=self.server.tcp_port, protocol="tcp")
        self.assertEqual(cname_res["status"], "NOERROR")
        self.assertEqual(cname_res["cname_chain"], ["web.local"])
        self.assertEqual(cname_res["records"], ["192.168.1.20", "fd00::20"])

        nx = query_dns("missing.local", "A", port=self.server.tcp_port, protocol="tcp")
        self.assertEqual(nx["status"], "NXDOMAIN")

        notimp = query_dns("web.local", "MX", port=self.server.tcp_port, protocol="tcp")
        self.assertEqual(notimp["status"], "NOTIMP")

        loop = query_dns("loop1.local", "A", port=self.server.tcp_port, protocol="tcp")
        self.assertEqual(loop["status"], "SERVFAIL")


if __name__ == "__main__":
    unittest.main()
