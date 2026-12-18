# Computer Networks (CN)

Coursework, lab documentation, and Python socket programming labs for Computer Networks, organized by session folders (`session-1` through `session-5`).

## Sessions

| Session | Topic | Folder |
| --- | --- | --- |
| **Session 5** | Transport Layer Echo Server/Client & TCP Chat App | [session-5/](session-5/) |

*(Sessions 1–4 will be added to `session-1/`, `session-2/`, `session-3/`, and `session-4/`.)*

## Quick Run — Session 5 (Transport Layer Echo & TCP Chat)

Echo server & client (2 Command Prompt tabs):

```bat
cd session-5
python echo_server.py
python echo_client.py
```

TCP chat server & clients (3 Command Prompt tabs):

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
