"""Single trusted ingress. An intent survives a process exit until a verified retry."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from ..hidden_snapshot import reader

NAME = "writer.intent"


def key(obj):
    doc = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(doc.encode()).digest()


def sync(directory):
    descriptor = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def idle(directory):
    try:
        (directory/NAME).lstat()
    except FileNotFoundError:
        return True
    return False


def record(directory, doc, resume):
    # Callers must have already authenticated and checked participant eligibility.
    ticket = doc["request"]
    reader.check(set(doc) == {"operation", "actor", "request"} and doc["operation"] == "submit"
                 and type(doc["actor"]) is int and doc["actor"] == ticket["owner"]
                 and type(ticket["version"]) is int)
    mark = directory/NAME
    if resume:
        reader.check(mark.read_bytes() == key(doc))
        return
    reader.check(idle(directory))
    state = reader.witness(directory)
    reader.check(state["pending"] is None and ticket["version"] == state["version"]
                 and ticket["basis"] == state["basis"] and ticket["bits"] == state["bits"])
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(key(doc))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, mark)
    sync(directory)


@contextmanager
def queued(directory, doc, resume=False):
    fd = os.open(directory/"ingress.lock", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+b") as ingress:
        fcntl.flock(ingress.fileno(), fcntl.LOCK_EX)
        record(directory, doc, resume)
        # Never implicitly undo a registration on exception or normal scope exit.
        yield


def finish(root, doc):
    """Call while holding the single ingress lock. Verify the specific receipt and file."""
    directory = root/"witness"
    ticket = doc["request"]
    version = ticket["version"]+1
    mark = directory/NAME
    with (directory/"writer.lock").open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        reader.check(mark.read_bytes() == key(doc))
        state = reader.witness(directory)
        reader.inspect(root/"delivery", state, dict(operation="read", version=version, basis=ticket["basis"]))
        conn = sqlite3.connect((directory/"gate.db").resolve().as_uri()+"?mode=ro", uri=True)
        try:
            receipt = conn.execute("SELECT digest,version FROM receipt WHERE event=?",
                                   (ticket["id"],)).fetchone()
            reader.check(receipt == (key(ticket).hex(), version))
        finally:
            conn.close()
        mark.unlink()
        sync(directory)


if __name__ == "__main__":
    # Standalone pre-admission crash injection. No ticket is written to a file.
    with queued(Path(sys.argv[1]), json.load(sys.stdin)):
        os._exit(73)
