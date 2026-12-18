# Session 5 — Transport Layer Echo & Chat Applications

Implements a transport-layer **Echo Server & Client** (`TCP` `SOCK_STREAM` and `UDP` `SOCK_DGRAM`) and a multi-client **TCP Chat Application** (`SOCK_STREAM`) in Python for Command Prompt execution.

## Features

- **Echo Server & Client (`echo_server.py`, `echo_client.py`)**:
  - Supports **TCP** (connection-oriented, default on `127.0.0.1:5000`), **UDP** (connectionless), or **both** concurrently (`--protocol both`).
  - Interactive CMD prompt (`echo[tcp]> ` / `echo[udp]> `) plus single-message `--message` mode with byte count and RTT reporting.
- **TCP Chat Server & Client (`chat_server.py`, `chat_client.py`)**:
  - Multithreaded TCP (`SOCK_STREAM`) server on `127.0.0.1:5001` with newline-delimited UTF-8 framing.
  - Supports real-time group broadcasts between `client1` and `client2`, online user listing (`:users`), join/leave notifications, and `/quit`.
- **Zero External Dependencies**: Built entirely with Python's standard library (`socket`, `threading`, `argparse`, `time`).

## Project Structure

```text
.
├── echo_server.py                                 # Multi-threaded Echo Server (TCP / UDP / both)
├── echo_client.py                                 # Interactive and CLI Echo Client (TCP / UDP)
├── chat_server.py                                 # Multi-client TCP Chat Server
├── chat_client.py                                 # Interactive TCP Chat Client (client1 / client2)
├── test_cn_lab.py                                 # Unit and socket integration test suite
├── Transport_Layer_Echo_and_Chat_Documentation.docx  # Detailed Session 5 documentation & embedded screenshots
├── screenshots/                                   # Multi-client CMD demo screenshots
├── .gitignore
└── README.md
```

## Documentation

- [Transport_Layer_Echo_and_Chat_Documentation.docx](Transport_Layer_Echo_and_Chat_Documentation.docx)

## Part 1: Running the Echo Server & Client (Command Prompt)

**Command Prompt 1 (Echo Server):**

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python echo_server.py
```

Optional flags (`--protocol tcp|udp|both`):

```bat
python echo_server.py --protocol both
```

**Command Prompt 2 (Echo Client):**

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python echo_client.py
```

Single-shot CLI examples:

```bat
python echo_client.py --message "Hello Transport Layer"
python echo_client.py --protocol udp --message "Hello UDP Echo"
```

## Part 2: Running the TCP Chat Application (Command Prompt)

**Command Prompt 1 (Chat Server):**

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python chat_server.py
```

**Command Prompt 2 (Client 1):**

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python chat_client.py --name client1
```

**Command Prompt 3 (Client 2):**

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python chat_client.py --name client2
```

Example chat commands inside `chat[client1]> `:

```text
hi i am client 1
:users
/quit
```

## Demo & Results

### Chat Server Output (Tab 1)

`chat_server.py` (`127.0.0.1:5001`) accepting connections from `client1` and `client2` and relaying messages between them:

![Chat Server Output](screenshots/chat-server-demo.jpg)

### Chat Client 1 Output (Tab 2)

`chat_client.py --name client1` receiving the join notification, sending `hi i am client 1`, and receiving `client2`'s reply:

![Chat Client 1 Output](screenshots/chat-client1-demo.jpg)

### Chat Client 2 Output (Tab 3)

`chat_client.py --name client2` receiving `client1`'s message and replying with `hi client 1 i am client 2`:

![Chat Client 2 Output](screenshots/chat-client2-demo.jpg)

## Running Tests

```bat
cd /d "C:\Users\komar\Documents\CN Lab\session-5"
python -m unittest -v test_cn_lab
```
