"""A separate reader with an extra, explicit grant for two sufficient-statistic messages."""
from contextlib import closing, contextmanager
from struct import error as StructError
import sys

from prefix import encoded
from stream_owner import opaque, require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put)
from ..insertion.model import decode, rows
from ..insertion.reader import DISPATCH, HEADER, MASK
from .policy import ARMS, BILLS, METHODS, MULTI, choose, values


PURPOSE = "public-per-trial-allocation-v1"


def permit_extra(owner, shadow, approved=False):
    require(approved is True, "additional statistics consent")
    with owner.host._transaction():
        current(owner, shadow)
        owner.db.execute("CREATE TABLE allocation(reader TEXT PRIMARY KEY, purpose TEXT)")
        owner.db.execute("INSERT INTO allocation VALUES (?,?)", (opaque(shadow[2]), PURPOSE))


def revoke_extra(owner, shadow):
    with owner.host._transaction():
        current(owner, shadow)
        require(owner.db.execute("DELETE FROM allocation WHERE reader=?",
                                 (opaque(shadow[2]),)).rowcount == 1, "extra grant gone")


@contextmanager
def approved(owner, shadow, version):
    with owner.host._transaction():
        require(current(owner, shadow) == version, "stale version")
        scope = owner.db.execute("SELECT purpose FROM allocation WHERE reader=?",
                                 (opaque(shadow[2]),)).fetchone()
        require(scope == (PURPOSE,), "additional consent")
        yield


def choice(masks, state):
    require(0 <= state < 5, "state")
    return sum(((masks[k] >> state) & 1) << i for i, k in enumerate(METHODS))


class Reader(Consumer):
    def __init__(self):
        super().__init__()
        self.seq = 0
        self.multi = None
        self.masks = None
        self.pending = []
        self.confirmed = {}

    def event(self, op, body, native, counts):
        if op == b"M":
            require(self.multi is None, "second multi record")
            self.multi = MULTI.unpack(body)
            return OK
        if op == b"T":
            require(self.multi is not None and self.masks is None, "not ready")
            self.masks = choose(native, counts, self.multi, BILLS.unpack(body))
            return OK+bytes(self.masks[k] for k in METHODS)
        require(self.masks is not None, "missing policy")
        if op == b"A":
            seq, state = DISPATCH.unpack(body)
            if seq == self.seq+1:
                require(self.seq == 0 or len(self.confirmed) == len(ARMS), "unfinished trial")
                self.seq = seq
                self.confirmed.clear()
                self.pending.clear()
            require(seq == self.seq > 0 and not self.confirmed, "order")
            self.pending.append(state)
            return MASK.pack(choice(self.masks, state))
        if op == b"V":
            seq, i = DISPATCH.unpack(body)
            require(seq == self.seq, "audit sequence")
            return OK+self.confirmed[i][1]
        require(op == b"P", "event")
        seq, i, n = HEADER.unpack(body[:HEADER.size])
        require(seq == self.seq > 0 and i < len(ARMS), "delivery sequence")
        if i in self.confirmed:
            require(self.confirmed[i][0] == body, "conflicting repeat")
            return b"D"+DISPATCH.pack(seq, i)
        windows = decode(n, body[HEADER.size:], values(self.masks[ARMS[i]]))
        actual = list(rows(windows))
        require(self.pending == [s for s, _ in actual], "different prefix")
        return i, body, bytes(y for _, y in actual)

    def accept(self, data):
        if data[:1] in (b"I", b"B"):
            return super().accept(data)
        owner, grant = self.owners["L"]
        if data == b"Z":
            require(len(self.confirmed) == len(ARMS), "missing result")
            return encoded(dict(deliveries=self.stats["deliveries"], work=owner.work))
        if data[:1] == b"K":
            _, version, _, _ = self.models[int(data[1:])]
            with owner.host._transaction():
                require(current(owner, grant) == version, "stale")
            return OK
        _, version, native, counts = self.models[1]
        with approved(owner, grant, version):
            action = self.event(data[:1], data[1:], native, counts)
        if isinstance(action, tuple):
            i, body, symbols = action
            self.confirmed[i] = body, symbols
            self.stats.update(deliveries=1)
            return OK+DISPATCH.pack(self.seq, i)
        return action


def main():
    with closing(Reader()) as process:
        while True:
            request = get(sys.stdin.buffer)
            try:
                result = process.accept(request)
            except (ValueError, KeyError, PermissionError, StructError):
                result = DENY
            put(sys.stdout.buffer, result)
            if request == b"Z":
                return


if __name__ == "__main__":
    main()
