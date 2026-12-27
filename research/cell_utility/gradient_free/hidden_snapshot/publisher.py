"""Trusted service. Only an active, verified coordinator image may be projected."""
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import socket
import sqlite3
import sys
from time import perf_counter_ns

from ..hidden_durable import durable as d
from ..hidden_hot import service, wire
from . import reader


def image(cached, state):
    return reader.HEADER.pack(reader.MAGIC, state["version"], bytes.fromhex(state["basis"]),
                              bytes.fromhex(cached.seal), bytes.fromhex(cached.digest),
                              len(cached.head))+cached.head


def write_file(directory, data, fault):
    temporary = directory.parent/"coordinator"/"staging.tmp"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as sink:
        sink.write(data)
        sink.flush()
        os.fsync(sink.fileno())
    d.crash(9, fault)
    os.replace(temporary, directory/reader.NAME)
    fd = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    d.crash(10, fault)


class Publisher(service.Service):
    def __init__(self, path):
        super().__init__(path/"coordinator", path/"witness", path/"participants")
        self.delivery = path/"delivery"

    def handle(self, call):
        op = call["operation"]
        if op == "probe":
            with (self.witness/"writer.lock").open("rb") as lock:
                try:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return dict(status="free"), b""
                except BlockingIOError:
                    return dict(status="contended"), b""
        if op != "materialize":
            return super().handle(call)
        fault = call.get("fault", 0)
        with (self.witness/"writer.lock").open("rb") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            with d.connect(self.witness, "gate") as gate, d.connect(self.root, "model") as db:
                self.info = d.admin(gate)
                d.require(self.info["pending"] is None and self.info["version"] == call["version"]
                          and self.info["basis"] == call["basis"], "inactive source")
                d.require(self.load(db) == "old" and self.cached.meta["version"] == self.info["version"],
                          "unconfirmed coordinator")
                frame = image(self.cached, self.info)
                d.require(len(frame) <= reader.MAX, "over budget")
                entry = dict(hash=sha256(frame).hexdigest(), version=self.info["version"])
                path = self.delivery/reader.NAME
                if (self.info.get("delivery") == entry and path.is_file() and path.stat().st_size == len(frame)
                        and path.read_bytes() == frame):
                    return dict(status="unchanged"), b""
                write_file(self.delivery, frame, fault)
                with d.transaction(gate):
                    self.info["delivery"] = entry
                    d.put(gate, self.info)
                    d.crash(11, fault)
                d.crash(12, fault)
                return dict(status="released", size=len(frame)), b""


def run(fd, root):
    app = Publisher(root)
    try:
        with socket.socket(fileno=fd) as channel:
            while True:
                try:
                    command, raw, _ = wire.receive(channel)
                except EOFError:
                    return
                app.stats = dict(scanned=0, decoded=0, calls=0, started=0, internal_bytes=0, decoded_packets=0)
                mark = perf_counter_ns()
                try:
                    d.require(not raw, "unexpected data")
                    result, payload = app.handle(command)
                except (OSError, sqlite3.DatabaseError, ValueError, KeyError, TypeError):
                    result, payload = dict(status="blocked"), b""
                result.update(app.stats, ms=(perf_counter_ns()-mark)/1e6)
                wire.send(channel, result, payload)
    finally:
        app.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]))
