"""One independent local process. No episode arguments, source identities or change flags."""
from collections import deque
from contextlib import closing
import json
from struct import Struct, error as StructError
import sys

from host import LEARN
from host.native_cell.owner import expected
from prefix import Q, encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.codec import decode, rows
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put, readout)
from .panel import EMPTY, STUDENTS


ARMS = (*STUDENTS, "fixed", "packed", "all", "four", "blend")
ONLINE = ("all", "four", "blend")
HEADER = Struct(">BHHB")  # model, local delivery number, window count, start new stream
ACK = Struct(">H")


def source(name):
    return "equal" if name == "blend" else name if name in STUDENTS else EMPTY


def combine(a, b):
    return [[x+z, y+t] for (x, y), (z, t) in zip(a, b, strict=True)]


def counts(windows):
    out = [[0, 0] for _ in range(5)]
    for state, symbol in rows(windows):
        out[state][int(symbol > 0)] += 1
    return out


def origin(owner, shadow, name):
    if source(name) != EMPTY:
        version, q, prior = readout(owner, shadow)
        require(q == expected(prior), "count comparator")
        return version, q, prior
    with owner.host._transaction():
        version = current(owner, shadow)
        require(not owner.db.execute("SELECT 1 FROM cell_counts").fetchone(), "nonempty local")
    return version, None, [[0, 0] for _ in range(5)]


class History:
    def __init__(self, name, prior, native):
        self.native = native
        if native is not None:
            require(native == expected(prior), 'native verification')
        self.name, self.prior = name, prior
        self.recent = deque(maxlen=4)
        self.total = self.empty()
        self.n = 0

    @staticmethod
    def empty():
        return [[0, 0] for _ in range(5)]

    def predict(self, restart):
        if self.name == "packed":
            return None
        if self.name == "fixed":
            return [Q//2]*5
        if self.native is not None and (self.name != 'blend' or restart or not self.recent):
            return self.native
        prior = self.prior
        if not restart:
            if self.name == "all":
                prior = combine(prior, self.total)
            elif self.name in ("four", "blend"):
                for past in self.recent:
                    prior = combine(prior, past)
        return expected(prior)

    def add(self, windows, restart):
        if restart:
            self.recent.clear()
            self.total = self.empty()
        if self.name in ONLINE:
            observed = counts(windows)
            self.recent.append(observed)
            self.total = combine(self.total, observed)
        self.n += 1


def validate(owner, shadow, version, feedback):
    require(current(owner, shadow) == version, "stale structural binding")
    if feedback is not None:
        owner._authorize(feedback, LEARN)


class Reader(Consumer):
    def __init__(self):
        super().__init__()
        self.slots = {}
        self.last = {}

    def register(self, body):
        config = json.loads(body)
        index = config["name"]
        require(type(index) is int and index in range(len(ARMS)), "unknown arm")
        name, feedback = ARMS[index], config["feedback"]
        require((feedback is not None) == (name in ONLINE)
                and config["update_approved"] is (name in ONLINE), "wrong update scope")
        self.attach(config)
        owner, shadow = self.owners[index]
        version, q, prior = origin(owner, shadow, name)
        require(config["model"] == [version, q], "wrong native binding")
        with owner.host._transaction():
            validate(owner, shadow, version, feedback)
        self.slots[index] = version, feedback, History(name, prior, q)
        return OK

    def authorized(self, i):
        version, feedback, history = self.slots[i]
        owner, shadow = self.owners[i]
        with owner.host._transaction():
            validate(owner, shadow, version, feedback)
        return history

    def deliver(self, body):
        i, seq, n, restart = HEADER.unpack(body[:HEADER.size])
        require(restart in (0, 1), "restart")
        history = self.authorized(i)
        if seq == history.n:
            require(seq and self.last[i][0] == body, "conflicting duplicate")
            return b"D"+ACK.pack(seq)
        require(seq == history.n+1 and (restart or history.n), "out of order")
        q = history.predict(restart)
        restored = decode(n, body[HEADER.size:], q)
        symbols = bytes(v for _, v in rows(restored))
        self.authorized(i)
        history.add(restored, restart)
        self.last[i] = body, symbols, q
        return OK+ACK.pack(seq)

    def handle(self, cmd):
        action, body = cmd[:1], cmd[1:]
        if action == b"I":
            return self.register(body)
        if action == b"P":
            return self.deliver(body)
        if action == b"V":
            i, = body
            self.authorized(i)
            _, symbols, q = self.last[i]
            return encoded([self.slots[i][2].n, q, list(symbols)])
        if cmd == b"Z":
            return encoded([dict(self.owners[i][0].work) for i in range(len(ARMS))])
        raise ValueError("unknown request")


def main():
    with closing(Reader()) as server:
        while True:
            cmd = get(sys.stdin.buffer)
            try:
                response = server.handle(cmd)
            except (ValueError, PermissionError, KeyError, StructError):
                response = DENY
            put(sys.stdout.buffer, response)
            if cmd == b"Z":
                break


if __name__ == "__main__":
    main()
