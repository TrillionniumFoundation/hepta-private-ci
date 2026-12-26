"""Local observations only. A separate execution marker at the committed reader cut."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sqlite3
from unittest.mock import patch
import zlib

from ...durable import Refused, open_db
from ..host.storage import host_db
from ..delta import transport
from ..startup import workers
from ..deadline.custody import CTX, owner
from ..deadline.timed import Attempt

ARMS = ("warm", "cold", "reader_exit")
TARGET = 32
NAMES = ("host_request", "sender_answer", "sender_request", "reader_answer")
CASE = "once_parallel"


class MeasuredPipe:
    def __init__(self, pipe, monitor, field):
        self.pipe, self.monitor, self.field = pipe, monitor, field
        self.skip = field == 1

    def send_bytes(self, data):
        if self.field == 3 and self.monitor[4] and data == b"NK":
            self.monitor[5] += 1
            if self.monitor[5] == 8:
                self.monitor[6] = 1
                os._exit(92)
        self.pipe.send_bytes(data)
        if not self.skip:
            self.monitor[self.field] += len(data)
        self.skip = False

    def close(self):
        self.pipe.close()


class Traced:
    def __init__(self, role, monitor):
        self.__name__, self.monitor = role, monitor

    def __call__(self, *args):
        role = self.__name__
        data = list(args)
        for idx, field in {"host": ((-2, 0),), "sender": ((2, 1), (3, 2)), "reader": ((2, 3),)}[role]:
            data[idx] = MeasuredPipe(data[idx], self.monitor, field)
        getattr(workers, role)(*data)


def launch(root, allowance, cut=False):
    shared = CTX.RawArray("Q", 7)
    shared[4] = int(cut)
    with ExitStack() as patches:
        for role in ("host", "sender", "reader"):
            patches.enter_context(patch.object(workers, role, Traced(role, shared)))
        session = Attempt(root, CASE, budget=allowance)
    session.monitor = shared
    return session


def counters(session):
    return dict(zip(NAMES, session.monitor[:4], strict=True))


def submit(session, op, allowance):
    import time
    tick = time.perf_counter_ns()
    try:
        return session.step(TARGET, op, allowance)
    except Refused:
        if not session.channel.failed:
            raise
        session.expired("peer_exit", tick, allowance)
        return None


def read(root):
    with owner(root):
        # SQLite may first need to roll back a hot journal. No application UPDATE is issued.
        for side in ("host", "sender", "reader"):
            db = host_db(root) if side == "host" else open_db(root, side)
            try:
                assert db.execute("SELECT disabled FROM meta").fetchone() == (0,)
            finally:
                db.close()
        with ExitStack() as stack:
            connections = []
            for side in ("host", "sender", "reader"):
                path = (Path(root)/(side+".sqlite")).resolve().as_uri()+"?mode=ro"
                db = sqlite3.connect(path, uri=True)
                stack.callback(db.close)
                connections.append(db)
            host, sender, reader = connections
            h, op = host.execute("SELECT i,op FROM last").fetchone()
            point, seq, trial, blob = sender.execute("SELECT i,seq,trial,body FROM checkpoint").fetchone()
            base = json.loads(zlib.decompress(blob))
            latest, count = sender.execute("SELECT max(i),count(*) FROM intents").fetchone()
            ack, accepted = sender.execute("SELECT max(seq),count(*) FROM accepted").fetchone()
            i, a = latest or point, ack or seq
            r, command, reply, closed, model = transport.load(reader, "delta")
            assert (point, seq, trial) == (base["i"], base["seq"], base["total"]["trials"])
            assert base["op"] == "E" and base["reply"] == "K" and trial in (4, 8)
            assert i == point+count and a == seq+accepted
            assert not closed and h in (TARGET-1, TARGET) and i in (TARGET-1, TARGET)
            assert (i == TARGET) == (trial == 8) and (h != TARGET or op == b"E")
            assert a == (16 if trial == 8 else 15)
            events = model.stats["events"]
            assert r == 8+events and events == model.stats["delivered"] and events in (7, 8)
            assert command[:1] == (b"W" if events == 8 else b"M")
            assert h >= i and 0 <= r-a <= h-i
            position = "done" if i == TARGET else "consumed" if events == 8 else "admitted" if h == TARGET else "unseen"
            return position, (r, command, reply, closed, transport.state.blocks(model))
