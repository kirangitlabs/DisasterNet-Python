import socket
import sys
import time
from pathlib import Path

# Add the project root to Python's import path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import NodeConfig
from app.discovery import SERVICE_TYPE, PeerListener
from app.network import TCPClient, TCPServer
from app.node import DisasterNode


def free_port():
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]
    finally:
        probe.close()


class FakeServiceInfo:
    def __init__(self, node_id="node-peer1", ip="192.168.1.50", port=9001):
        self._node_id = node_id
        self._ip = ip
        self.port = port
        self.properties = {b"node_id": node_id.encode("utf-8")}

    def parsed_addresses(self):
        return [self._ip]


class FakeZeroconf:
    def __init__(self, info):
        self._info = info

    def get_service_info(self, service_type, name):
        return self._info


def start_server(callback):
    server = TCPServer("127.0.0.1", free_port(), message_callback=callback)
    server.start()
    return server


def test_tcp_client_message_reaches_server_with_all_fields():
    received = []
    server = start_server(received.append)
    try:
        TCPClient.send_message(
            "127.0.0.1",
            server.port,
            "node-abc123",
            "Kiran",
            "Hello Rahul",
        )
        deadline = time.time() + 5
        while not received and time.time() < deadline:
            time.sleep(0.05)
    finally:
        server.stop()

    assert len(received) == 1
    message = received[0]
    assert message["type"] == "chat"
    assert message["sender_node_id"] == "node-abc123"
    assert message["sender_username"] == "Kiran"
    assert message["message"] == "Hello Rahul"
    assert message["message_id"].startswith("msg-")
    assert message["timestamp"]


def test_tcp_server_ignores_invalid_json_and_stays_up():
    received = []
    server = start_server(received.append)
    try:
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            raw.connect(("127.0.0.1", server.port))
            raw.sendall(b"this is not json")
        finally:
            raw.close()
        time.sleep(0.3)

        assert received == []
        assert server.running is True

        TCPClient.send_message(
            "127.0.0.1", server.port, "node-abc123", "Kiran", "still alive"
        )
        deadline = time.time() + 5
        while not received and time.time() < deadline:
            time.sleep(0.05)
    finally:
        server.stop()

    assert len(received) == 1
    assert received[0]["message"] == "still alive"


def test_each_message_gets_a_unique_message_id():
    received = []
    server = start_server(received.append)
    try:
        for text in ("first", "second"):
            TCPClient.send_message(
                "127.0.0.1", server.port, "node-abc123", "Kiran", text
            )
        deadline = time.time() + 5
        while len(received) < 2 and time.time() < deadline:
            time.sleep(0.05)
    finally:
        server.stop()

    assert len(received) == 2
    assert received[0]["message_id"] != received[1]["message_id"]


def test_peer_listener_registers_discovered_peer():
    listener = PeerListener("node-self1")
    name = f"node-peer1.{SERVICE_TYPE}"

    listener.add_service(FakeZeroconf(FakeServiceInfo()), SERVICE_TYPE, name)

    assert listener.peers == {
        "node-peer1": {"ip": "192.168.1.50", "port": 9001, "name": name}
    }


def test_peer_listener_ignores_own_service():
    listener = PeerListener("node-self1")
    name = f"node-self1.{SERVICE_TYPE}"

    listener.add_service(FakeZeroconf(FakeServiceInfo("node-self1")), SERVICE_TYPE, name)

    assert listener.peers == {}


def test_peer_listener_ignores_missing_service_info():
    listener = PeerListener("node-self1")
    name = f"node-peer1.{SERVICE_TYPE}"

    listener.add_service(FakeZeroconf(None), SERVICE_TYPE, name)

    assert listener.peers == {}


def test_peer_listener_removes_peer_when_it_leaves():
    listener = PeerListener("node-self1")
    name = f"node-peer1.{SERVICE_TYPE}"
    listener.add_service(FakeZeroconf(FakeServiceInfo()), SERVICE_TYPE, name)

    listener.remove_service(FakeZeroconf(None), SERVICE_TYPE, name)

    assert listener.peers == {}


def test_receive_message_rejects_unknown_type(capsys):
    node = DisasterNode(NodeConfig(username="Kiran", port=9000))

    node.receive_message({"type": "file", "message": "payload"})

    assert "Unknown message type" in capsys.readouterr().out


def test_send_message_to_unknown_peer_reports_error(capsys):
    node = DisasterNode(NodeConfig(username="Kiran", port=9000))

    class EmptyListener:
        peers = {}

    node.peer_listener = EmptyListener()
    node.send_message("node-missing", "hello")

    assert "not found" in capsys.readouterr().out
