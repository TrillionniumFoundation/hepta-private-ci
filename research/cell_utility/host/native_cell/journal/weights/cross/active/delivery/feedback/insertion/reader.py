"""Independent consumer. A pipe and the explicit local host grants are its only inputs."""
from collections import Counter
from contextlib import ExitStack, closing, contextmanager
import json
from struct import Struct, error as StructError
import sys

from prefix import encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put)
from .model import ARMS, NEEDS, bitmask, decode, plans, rows


HEADER = Struct(">HBH")
DISPATCH = Struct(">HB")
MASK = Struct(">H")


class Reader(Consumer):
    def __init__(self):
        super().__init__()
        self.keys = {}
        self.sequence = 0
        self.fixed = None
        self.confirmed = {}
        self.ready = []

    @contextmanager
    def valid(self, keys):
        partitions = set()
        with ExitStack() as stack:
            for key in keys:
                name, version, _, _ = self.models[key]
                require(name not in partitions, "repeated partition")
                partitions.add(name)
                owner, grant = self.owners[name]
                stack.enter_context(owner.host._transaction())
                require(current(owner, grant) == version, "stale binding")
            yield

    def begin(self, seq, keys):
        require(type(seq) is int and seq == self.sequence+1 and not self.keys and set(keys) == set("LCFJ"),
                "trial order")
        with self.valid(keys.values()):
            require(all(self.models[k][0] == part for part, k in keys.items()), "incorrect mapping")
            fixed, _ = plans({p: self.models[k][2:] for p, k in keys.items()})
        self.keys, self.fixed, self.sequence = keys, fixed, seq
        return OK

    def check_arm(self, seq, i):
        require(self.keys and seq == self.sequence and i in range(len(ARMS)), "unknown trial")
        return self.valid(self.keys[p] for p in NEEDS[i])

    def commit(self, body):
        seq, i, n = HEADER.unpack(body[:HEADER.size])
        with self.check_arm(seq, i):
            if i in self.confirmed:
                require(self.confirmed[i][0] == body, "different repeat")
                return b"D"+DISPATCH.pack(seq, i)
            windows = decode(n, body[HEADER.size:], self.fixed[ARMS[i]])
            events = list(rows(windows))
            require([s for s, _ in events] == self.ready, "different prefix sequence")
            symbols = bytes(y for _, y in events)
        self.confirmed[i] = body, symbols
        self.stats.update(deliveries=1, symbols=len(symbols))
        return OK+DISPATCH.pack(seq, i)

    def accept(self, data):
        op, body = data[:1], data[1:]
        if op in (b"I", b"B"):
            return super().accept(data)
        if op == b"K":
            with self.valid([int(body)]):
                return OK
        if op == b"R":
            return self.begin(*json.loads(body))
        if op == b"A":
            seq, state = DISPATCH.unpack(body)
            require(self.keys and seq == self.sequence and not self.confirmed, "late prediction")
            with self.valid(self.keys.values()):
                choice = bitmask(self.fixed, state)
            self.ready.append(state)
            return MASK.pack(choice)
        if op == b"P":
            return self.commit(body)
        if op == b"V":
            seq, i = DISPATCH.unpack(body)
            with self.check_arm(seq, i):
                return OK+self.confirmed[i][1]
        if data == b"E":
            require(len(self.confirmed) == len(ARMS), "unfinished service")
            self.fixed = None
            self.keys.clear()
            self.confirmed.clear()
            self.ready.clear()
            return OK
        if data == b"Z":
            require(not self.keys, "shutdown mid-stream")
            return encoded(dict(stats=self.stats, readers={p: obj.work for p, (obj, _) in self.owners.items()}))
        raise ValueError("unknown action")


def main():
    with closing(Reader()) as process:
        while True:
            request = get(sys.stdin.buffer)
            try:
                answer = process.accept(request)
            except (ValueError, KeyError, PermissionError, StructError):
                answer = DENY
            put(sys.stdout.buffer, answer)
            if request == b"Z":
                return


if __name__ == "__main__":
    main()
