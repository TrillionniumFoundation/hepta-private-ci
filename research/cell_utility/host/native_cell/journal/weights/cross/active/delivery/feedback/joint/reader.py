"""Ordered single-inflight process. Only the next confirmed boundary can apply staged receipts."""
from contextlib import closing
import json
from struct import error as StructError
import sys

from host import LEARN
from prefix import encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put)
from ..causal.reader import PURPOSE
from ..causal.online import CHANNELS
from ..allocation.policy import values
from ..insertion.model import decode, rows
from ..insertion.reader import DISPATCH
from .codec import ERROR, LABELS, PENDING, consent, read_request, receipt, update
from .engine import History


class Reader(Consumer):
    def __init__(self, joint):
        super().__init__()
        self.joint = joint
        self.h = History()
        self.seq = 0
        self.grants = None
        self.prefix = []
        self.staged = {}
        self.flags = {}
        self.observed = None
        self.masks = None
        self.last = None

    def validate(self, owner, shadow):
        current(owner, shadow)
        for k, grant in self.grants.items():
            if k != "revoke" or not self.h.retired:
                owner._authorize(grant, LEARN)

    def advance(self):
        if not self.staged:
            require(not self.prefix, "no completed trial")
            return
        require(len(self.staged) == len(LABELS) and set(self.flags) == set(range(4, 8)), "unsettled")
        self.h.apply(self.seq, self.observed, self.flags)
        self.last = bytes(y for _, y in rows(self.observed))
        self.observed, self.masks = None, None
        self.staged.clear()
        self.flags.clear()
        self.prefix.clear()

    def command(self, message):
        op, body = message[:1], message[1:]
        if op == b"I":
            return self.attach(json.loads(body))
        owner, shadow = self.owners["L"]
        if op == b"Z":
            require(not self.staged and not self.prefix and not owner.work, "incomplete service")
            return encoded(dict(work=self.h.work, stats=self.stats))
        if op == b"G":
            purpose, consented, grants = json.loads(body)
            require(self.grants is None and consented is True and purpose == PURPOSE
                    and set(grants) == set(CHANNELS) and len({g[2] for g in grants.values()}) == 4,
                    "independent grants")
            with owner.host._transaction():
                current(owner, shadow)
                for g in grants.values():
                    owner._authorize(g, LEARN)
            self.grants = grants
            return OK
        if op == b"W":
            require(not self.staged and not self.prefix, "withdrawal boundary")
            with owner.host._transaction():
                current(owner, shadow)
                try:
                    owner._authorize(self.grants["revoke"], LEARN)
                except PermissionError:
                    pass
                else:
                    raise ValueError("not withdrawn")
            self.h.retire()
            return OK
        with owner.host._transaction():
            self.validate(owner, shadow)
            if op == b"Q":
                return encoded(self.h.work)
            if op == b"T":
                require(self.last is not None, "nothing delivered")
                return OK+self.last
            if op == b"A":
                seq, state = DISPATCH.unpack(body)
                require(state < 5 and seq in (self.seq, self.seq+1) and seq, "order")
                if seq == self.seq:
                    require(not self.staged and self.masks is not None, "prediction closed")
            else:
                require(message == b"E", "segment close")
        if op == b"E":
            require(len(self.staged) == len(LABELS), "empty segment")
            self.advance()
            return encoded(self.h.work)
        if seq == self.seq+1:
            self.advance()
            self.seq, self.masks = seq, self.h.masks()
        self.prefix.append(state)
        return self.h.choice(state)

    def handle(self, item):
        i, seq = item[:2]
        owner, shadow = self.owners["L"]
        with owner.host._transaction():
            self.validate(owner, shadow)
            require(seq == self.seq and self.masks is not None, "expired receipt")
            status = item[-1]
            expected = consent(i, seq, self.h.retired)
            if len(item) == 3:
                require(not self.joint and i in self.staged and status == expected, "invalid learning control")
                duplicate = i in self.flags
                answer = update(i, seq, status, duplicate)
            else:
                require(status == (expected if self.joint else PENDING), "wrong authorization state")
                duplicate = i in self.staged
                if duplicate:
                    require(item == self.staged[i], "conflicting retry")
                    actual = self.observed
                else:
                    actual = decode(item[2], item[3], values(self.masks[i]))
                    require([s for s, _ in rows(actual)] == self.prefix, "prefix disagreement")
                    require(self.observed is None or self.observed == actual, "different delivery")
                ys = [y for _, y in rows(actual)]
                answer = receipt(i, seq, self.masks[i], ys, status, duplicate, self.joint)
        if not duplicate:
            if len(item) == 5:
                self.staged[i], self.observed = item, actual
                self.stats.update(deliveries=1, events=len(ys))
            if i >= 4 and status != PENDING:
                self.flags[i] = status
                self.stats.update(conditions=1)
        return answer


def main(joint):
    with closing(Reader(joint)) as reader:
        while True:
            request = read_request(sys.stdin.buffer, joint)
            if request is None:
                control = get(sys.stdin.buffer)
                try:
                    result = reader.command(control)
                except (ValueError, KeyError, PermissionError, StructError):
                    result = DENY
                put(sys.stdout.buffer, result)
                if control == b"Z":
                    return
            else:
                try:
                    result = reader.handle(request)
                except (ValueError, KeyError, PermissionError, StructError):
                    result = ERROR
                sys.stdout.buffer.write(result)
                sys.stdout.buffer.flush()


if __name__ == "__main__":
    main(sys.argv[1] == "joint")
