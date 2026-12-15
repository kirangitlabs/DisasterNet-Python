# DisasterNet Python

[![CI](https://github.com/kirangitlabs/DisasterNet-Python/actions/workflows/tests.yml/badge.svg)](https://github.com/kirangitlabs/DisasterNet-Python/actions/workflows/tests.yml)

Zero-configuration, peer-to-peer messaging for devices on the same local network, built for the case where the internet is gone and the router still works.

Each node advertises itself with mDNS, finds the other nodes on the LAN, and exchanges structured JSON messages with them directly over TCP. No server, no broker, no cloud dependency.

## Why it exists

After a disaster, phones and laptops on the same Wi-Fi or hotspot can still reach each other, but the apps people rely on all need a working uplink. DisasterNet Python is a small, readable prototype of the messaging layer that still works when the uplink does not: local discovery, direct transport, self-describing messages.

## Features

- Automatic peer discovery on the local network through mDNS/Zeroconf (`_disasternet._tcp.local.`)
- Service advertisement, so nodes appear to each other with no manual IP entry
- Direct TCP peer-to-peer transport, one socket per message exchange
- JSON message protocol with `type`, `message_id`, `sender_node_id`, `sender_username`, `message` and `timestamp`
- Unique node IDs generated per process, unique message IDs per message
- Command-line interface for listing peers, sending messages and quitting
- Unit tests with Pytest covering node construction and lifecycle

## Architecture

```text
                 DisasterNet Python
                         │
                         ▼
                ┌─────────────────┐
                │  DisasterNode   │
                └────────┬────────┘
                         │
              ┌──────────┴──────────┐
              │                     │
              ▼                     ▼
       ┌──────────────┐      ┌──────────────┐
       │ mDNS /       │      │ TCP          │
       │ Zeroconf     │      │ Networking   │
       └──────┬───────┘      └──────┬───────┘
              │                     │
              ▼                     ▼
       Peer Discovery          Message Exchange
```

### Peer discovery

Every node publishes the service type `_disasternet._tcp.local.` on the local network using Zeroconf. Other nodes browse for the same service and keep a live peer list of node ID, IP address and port.

### Message exchange

Once a peer is known, a node opens a TCP connection to it and sends one JSON document per message:

```json
{
  "type": "chat",
  "message_id": "msg-e313229c",
  "sender_node_id": "node-123456",
  "sender_username": "Kiran",
  "message": "Hello Rahul",
  "timestamp": "2026-09-27T10:30:00"
}
```

The receiver prints the message with its sender and timestamp. Message IDs exist so a future store-and-forward layer can deduplicate.

## Technology stack

| Technology | Purpose |
|------------|---------|
| Python 3.11+ | Core language |
| Zeroconf | mDNS service advertisement and browsing |
| TCP sockets | Peer-to-peer transport |
| Typer | Command-line interface |
| Pytest | Unit tests |
| JSON | Message serialization |

## Project structure

```text
DisasterNet-Python/
├── app/
│   ├── __init__.py
│   ├── main.py         # entry point, argument parsing
│   ├── node.py         # DisasterNode: lifecycle, peers, messaging
│   ├── config.py       # NodeConfig dataclass
│   ├── discovery.py    # Zeroconf advertisement and peer browsing
│   └── network.py      # TCP server, sending and receiving JSON
├── tests/
│   ├── test_node.py
│   └── test_network_discovery.py
├── docs/
│   └── demo-terminal.txt
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md
```

`DisasterNode` owns the node ID, the running flag, the peer list and the discovery and network components, and dispatches the `/peers`, `/send` and `/quit` commands.

## Requirements

- Python 3.11 or newer
- All devices on the same local network (LAN, hotspot or switch)

## Installation

```bash
git clone https://github.com/kirangitlabs/DisasterNet-Python.git
cd DisasterNet-Python
python -m venv venv
```

Activate the virtual environment.

Windows (PowerShell):

```powershell
.\venv\Scripts\Activate.ps1
```

macOS and Linux:

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Running the application

Start the first node:

```powershell
python -m app.main Kiran --port 9000
```

Start a second node in another terminal on the same network:

```powershell
python -m app.main Rahul --port 9001
```

Both nodes advertise themselves, discover each other and print the peer they found.

### Commands

| Command | Description |
|---------|-------------|
| `/peers` | List peers discovered on the local network |
| `/send <node_id> <message>` | Send a message to a peer |
| `/quit` | Stop the node and exit |

Example session:

```text
===================================
       DisasterNet Python
===================================

Node ID   : node-6f1bf7
Username  : Kiran
Host      : 0.0.0.0
Port      : 9000

[NETWORK] TCP server listening on port 9000
[DISCOVERY] advertised node-6f1bf7 at 192.168.29.179:9000

[PEER DISCOVERED] node-62988e at 192.168.29.179:9001

/peers
[PEERS]
- node-62988e (192.168.29.179:9001)

/send node-62988e Hello Rahul
```

## Testing

The suite uses Pytest and runs in under two seconds.

```bash
pip install pytest
pytest -v
```

Verified result on a clean clone (Python 3.12, Windows):

```text
collected 3 items

tests/test_node.py::test_node_creation PASSED   [ 33%]
tests/test_node.py::test_node_start    PASSED   [ 66%]
tests/test_node.py::test_node_stop     PASSED   [100%]

3 passed in 1.82s
```

The network and discovery suite in `tests/test_network_discovery.py` adds 9 cases over real localhost TCP sockets and the PeerListener logic with a fake Zeroconf object, so it runs in CI without needing two machines or multicast DNS:

```text
12 passed in 0.59s
```

| Test case | What it guarantees |
|-----------|--------------------|
| `test_node_creation` | A node builds from `NodeConfig`, keeps the username and port, generates a `node-` prefixed ID and starts stopped |
| `test_node_start` | The node reports `running` once started |
| `test_node_stop` | `stop()` clears the running flag |
| `test_tcp_client_message_reaches_server_with_all_fields` | A chat message sent with `TCPClient` arrives at `TCPServer` with type, sender node ID, sender username, text, a `msg-` prefixed message ID and a timestamp |
| `test_tcp_server_ignores_invalid_json_and_stays_up` | Non JSON bytes do not crash the server or reach the callback, and the next valid message still gets through |
| `test_each_message_gets_a_unique_message_id` | Consecutive messages carry different message IDs |
| `test_peer_listener_registers_discovered_peer` | A discovered service is stored with its IP, port and service name |
| `test_peer_listener_ignores_own_service` | A node does not list itself as a peer |
| `test_peer_listener_ignores_missing_service_info` | A service with no resolvable info is skipped, not crashed on |
| `test_peer_listener_removes_peer_when_it_leaves` | A departed peer is removed from the peer list |
| `test_receive_message_rejects_unknown_type` | Non chat messages are rejected with a reported error |
| `test_send_message_to_unknown_peer_reports_error` | Sending to a peer that is not in the discovered list reports an error instead of raising |

Real mDNS advertisement between two machines on one LAN still needs the two node run below. The unit tests cover the listener logic and the TCP transport; they do not replace that check.

## Demonstration

A real captured session from running the TCP server and client on localhost is kept in [docs/demo-terminal.txt](docs/demo-terminal.txt): the server starts, the client sends, the receiver prints the full message block with message ID and timestamp, then both sides shut down. Run it yourself with the two node commands in the install section above.

## Scope

Implemented today: local-network discovery, direct TCP messaging, structured JSON messages, CLI interaction, unit tests.

Not implemented: encryption, persistence, offline queuing, store-and-forward, a GUI, or internet transport. All of these are listed below as intended work, not as existing features.

## Roadmap

- End-to-end message encryption
- Message history and persistence
- Offline queuing and store-and-forward delivery
- Chat rooms and broadcast messages
- Web interface
- Better peer management and network resilience
- File sharing
- Mobile client

## Status

The prototype completes local discovery and direct TCP messaging between nodes on one network, and the unit suite passes on a clean clone.

## License

MIT. See [LICENSE](LICENSE).
