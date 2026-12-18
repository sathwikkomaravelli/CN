# Session 2 — CN DNS Client-Server Application

A multi-threaded DNS client-server application built in Python using raw **UDP (`SOCK_DGRAM`)** and **TCP (`SOCK_STREAM`)** sockets. Resolves domain queries through a local zone file (`dns_records.json`), a thread-safe TTL cache, or optional OS upstream DNS fallback.

## Features

- **Dual-Transport Socket Server**: Listens on **UDP**, **TCP**, or **both** concurrently (`127.0.0.1:8053`).
- **Record Types**: Supports `A`, `AAAA`, `CNAME` (with loop detection), and `ANY`.
- **Thread-Safe TTL Cache**: Tracks per-record expiration and marks responses as `LOCAL`, `CACHE`, or `UPSTREAM`.
- **Interactive & CLI Client**: Query from Command Prompt with live `:protocol tcp|udp` switching or `--domain` / `--json` flags.

## Project Structure

```text
.
├── dns_protocol.py   # Query parsing, validation, and TCP length-prefixed framing
├── dns_server.py     # Multi-threaded UDP/TCP DNS server, resolver, and TTL cache
├── dns_client.py     # Interactive and CLI DNS client
├── dns_records.json  # Local DNS zone database (A, AAAA, CNAME records)
├── test_dns_app.py   # Unit and socket integration test suite
├── screenshots/      # Client and server demo screenshots
├── .gitignore
└── README.md
```

## Running the DNS Server & Client (Command Prompt)

**Command Prompt 1 (DNS Server):**
```bat
python dns_server.py
```

**Command Prompt 2 (DNS Client — Interactive):**
```bat
python dns_client.py
```

Single-query examples:
```bat
python dns_client.py --domain web.local --type A --protocol udp
python dns_client.py --domain cdn.local --type ANY --protocol tcp
```

## Demo & Results

### DNS Server Output (Tab 1)

![DNS Server Output](screenshots/server-demo.jpg)

### DNS Client Output (Tab 2)

![DNS Client Output](screenshots/client-demo.jpg)

## Running Tests

```bat
python -m unittest -v test_dns_app
```
