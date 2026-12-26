"""Framed local IPC over socketpair. Byte counts include both lengths and both directions."""
from collections import Counter
import json
import multiprocessing as mp
import socket
import struct

from prefix import encoded, root
from student.retail import check

from .blocks import HERE
from .register import profile

PIN = "0698e233c82f30b560c831e7f8c88e0b0c6b49e58724cf4d670001cab6527024"
FRAME = struct.Struct("!II")
CAP = 128 * 1024


def registration():
    ref = json.loads((HERE / "registration.json").read_bytes())
    check(root(ref) == PIN and ref["profile"] == profile(), "stale profile")
    return ref


class Wire:
    def __init__(self, conn):
        self.conn = conn
        self.traffic = Counter()
        self.conn.settimeout(120)

    def send(self, meta, body=b""):
        header = encoded(meta)
        check(type(body) is bytes and len(header) + len(body) <= CAP, "oversize")
        self.conn.sendall(FRAME.pack(len(header), len(body)) + header + body)
        self.traffic.update(tx_frames=1, tx_header=len(header), tx_body=len(body))

    def _read(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self.conn.recv(size - len(data))
            if not chunk:
                raise EOFError("disconnected")
            data.extend(chunk)
        return bytes(data)

    def receive(self):
        n, k = FRAME.unpack(self._read(FRAME.size))
        check(0 < n and n + k <= CAP, "invalid length")
        header = self._read(n)
        meta = json.loads(header)
        check(type(meta) is dict and encoded(meta) == header, "noncanonical metadata")
        body = self._read(k)
        self.traffic.update(rx_frames=1, rx_header=n, rx_body=k)
        return meta, body


def traffic(counter):
    costs = dict(counter)
    costs["framing"] = FRAME.size * (counter["tx_frames"] + counter["rx_frames"])
    costs["bytes"] = costs["framing"] + sum(counter[k] for k in
                                           ("tx_header", "rx_header", "tx_body", "rx_body"))
    return costs


def run_child(conn, target, args):
    with conn:
        target(Wire(conn), registration(), *args)


class Peer(Wire):
    """Spawn transfers only code/configuration and a local file descriptor."""

    def __init__(self, target, *args):
        parent, worker = socket.socketpair()
        super().__init__(parent)
        self.process = mp.get_context("spawn").Process(target=run_child, args=(worker, target, args))
        self.process.start()
        worker.close()

    def close(self):
        self.conn.close()
        self.process.join(10)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(5)
        check(self.process.exitcode == 0, "worker exited abnormally")
