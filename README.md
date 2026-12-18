# Computer Networks (CN)

Coursework, lab documentation, and Python socket programming labs for Computer Networks, organized by session folders (`session-1`, `session-2`, `session-3`, `session-5`).

## Sessions

| Session | Topic | Folder |
| --- | --- | --- |
| **Session 1** | Network Hardware & Connectivity Troubleshooting (`.docx` notes) | [session-1/](session-1/) |
| **Session 2** | UDP/TCP DNS Client-Server Socket Application | [session-2/](session-2/) |
| **Session 3** | Connectionless UDP Real-Time Chat & Game Server | [session-3/](session-3/) |
| **Session 5** | Transport Layer Echo Server/Client & TCP Chat App | [session-5/](session-5/) |

## Quick Run — Session 2 (DNS Client-Server)

```bat
cd session-2
python dns_server.py
```

In a second Command Prompt:

```bat
cd session-2
python dns_client.py
```

Run tests:

```bat
cd session-2
python -m unittest -v test_dns_app
```

## Quick Run — Session 3 (Connectionless UDP Chat & Game)

```bat
cd session-3
python udp_server.py
```

In two additional Command Prompts:

```bat
cd session-3
python udp_client.py --name client1
python udp_client.py --name client2
```

Run tests:

```bat
cd session-3
python -m unittest -v test_udp_app
```

## Quick Run — Session 5 (Transport Layer Echo & TCP Chat)

Echo server & client:

```bat
cd session-5
python echo_server.py
python echo_client.py
```

TCP chat server & clients:

```bat
cd session-5
python chat_server.py
python chat_client.py --name client1
python chat_client.py --name client2
```

Run tests:

```bat
cd session-5
python -m unittest -v test_cn_lab
```
