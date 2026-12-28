"""Authorized delivery only. No training packages or participant/model database access."""
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import socket
import sqlite3
from struct import Struct
import sys
from time import perf_counter_ns

from ..hidden_hot import wire

MAGIC = b"ROWREAD1"
HEADER = Struct("!8sQ32s32s32sI")
NAME = "live.bin"
MAX = 1024*1024


def check(value):
    if not value:
        raise PermissionError("unavailable")


def witness(folder):
    db = sqlite3.connect((folder/"gate.db").resolve().as_uri()+"?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        row = db.execute("SELECT value FROM meta WHERE id=1").fetchone()
        check(row is not None)
        return json.loads(row[0])
    finally:
        db.close()


def inspect(folder, state, request):
    check(isinstance(request, dict) and set(request) == {"operation", "basis", "version"}
          and request["operation"] == "read" and type(request["version"]) is int)
    check(state["pending"] is None and request["version"] == state["version"]
          and request["basis"] == state["basis"])
    delivery = state["delivery"]
    check(delivery["version"] == state["version"])
    with (folder/NAME).open("rb") as handle:
        payload = handle.read(MAX+1)
    check(HEADER.size <= len(payload) <= MAX and sha256(payload).hexdigest() == delivery["hash"])
    magic, version, identity, seal, digest, length = HEADER.unpack_from(payload)
    check(magic == MAGIC and version == state["version"] and identity.hex() == state["basis"]
          and seal.hex() == state["digests"]["model"] and len(payload) == HEADER.size+length
          and length > 0 and length % 80 == 0)
    return dict(status="ready", version=version, digest=digest.hex()), payload[HEADER.size:]


def answer(channel, lock_dir, delivery, event, body, barrier=None):
    start = perf_counter_ns()
    try:
        with (lock_dir/"writer.lock").open("rb") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_SH)
            check(not body)
            result, raw = inspect(delivery, witness(lock_dir), event)
            if barrier is not None:
                # Optional test-only signal inherited from the trusted harness.
                barrier.sendall(b"H")
                check(wire.read(barrier, 1) == b"R")
            result["ms"] = (perf_counter_ns()-start)/1e6
            wire.send(channel, result, raw)
    except (OSError, ValueError, sqlite3.DatabaseError, KeyError, TypeError):
        wire.send(channel, dict(status="blocked"))


def run(fd, gate, folder, *barriers):
    if any(k in sys.modules for k in ("numpy", "sklearn", "scipy")):
        raise RuntimeError("unexpected training dependency")
    barrier = socket.socket(fileno=int(barriers[0])) if barriers else None
    if barrier is not None:
        barrier.settimeout(90.)
    try:
        with socket.socket(fileno=fd) as channel:
            while True:
                channel.settimeout(None)
                try:
                    event, body, _ = wire.receive(channel)
                except EOFError:
                    return
                channel.settimeout(5.)
                answer(channel, gate, folder, event, body, barrier)
                if barrier is not None:
                    barrier.close()
                    barrier = None
    finally:
        if barrier is not None:
            barrier.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
