# Session 3 — Connectionless UDP Real-Time Chat & Game Server

A multi-client **connectionless UDP (`SOCK_DGRAM`)** client-server application built in Python simulating real-time chat broadcasts, 2D player movement, RTT latency measurement (`PING`/`PONG`), and packet burst testing.

## Features

- **Connectionless UDP Sockets**: Uses raw `SOCK_DGRAM` datagrams on `127.0.0.1:9053`.
- **Multi-Client Real-Time Broadcasts**: Tracks `(ip, port)` endpoints and broadcasts `JOIN`, `CHAT`, `MOVE`, and `LEAVE` updates across `client1` and `client2`.
- **2D Game Arena Simulation**: Supports `:move up|down|left|right` within bounded grid coordinates (`[-20, +20]`).
- **Diagnostics & CLI**: `:ping`, `:players`, `:burst N`, plus single-shot `--message`, `--move`, `--state`, and `--ping-count`.

## Project Structure

```text
.
├── udp_protocol.py                                 # UDP datagram encoding, parsing, and direction helpers
├── udp_server.py                                   # Connectionless UDP server, arena state, and broadcaster
├── udp_client.py                                   # Interactive CMD client (client1 / client2) and CLI tool
├── test_udp_app.py                                 # Unit and UDP socket integration test suite
├── UDP_Connectionless_Client_Server_Documentation.docx  # Detailed Session 3 documentation & embedded screenshots
├── screenshots/                                    # Server and multi-client CMD demo screenshots
├── .gitignore
└── README.md
```

## Running in Command Prompt (3 Tabs)

**Tab 1 (UDP Server):**
```bat
python udp_server.py
```

**Tab 2 (`client1`):**
```bat
python udp_client.py --name client1
```

**Tab 3 (`client2`):**
```bat
python udp_client.py --name client2
```

## Demo & Results

### UDP Server Output (Tab 1)

![UDP Server Output](screenshots/server-demo.jpg)

### Client 1 Output (Tab 2)

![UDP Client 1 Output](screenshots/client1-demo.jpg)

### Client 2 Output (Tab 3)

![UDP Client 2 Output](screenshots/client2-demo.jpg)

## Running Tests

```bat
python -m unittest -v test_udp_app
```
