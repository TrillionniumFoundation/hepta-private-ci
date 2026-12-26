"""An independent real pipe. Separate content-use and ordinary feedback scopes."""
from collections import Counter
from contextlib import closing
import json
from struct import Struct, error as StructError
import sys

from host import LEARN
from prefix import encoded
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put)
from ..allocation.policy import values
from ..insertion.model import decode, rows
from ..insertion.reader import DISPATCH, HEADER
from .online import CHANNELS, LABELS, Strategy, action, controls


SEQ = Struct(">H")
SEED = Struct(">Q")
ADMIT = Struct(">H4B")
PURPOSE = "temporary-packet-loss-v1"


def check(owner, shadow, grants, engine):
    current(owner, shadow)
    for k, token in grants.items():
        if engine is None or engine.books[k] is not None:
            owner._authorize(token, LEARN)


class Reader(Consumer):
    def __init__(self):
        super().__init__()
        self.signals = []
        self.sent = {}
        self.latest = None
        self.receipt = None
        self.metrics = Counter()
        self.live = None
        self.visible = None

    def allow(self, owner, shadow, raw):
        purpose, consent, grants = json.loads(raw)
        require(purpose == PURPOSE and consent is True and set(grants) == set(CHANNELS), "added purpose")
        require(len({token[2] for token in grants.values()}) == len(CHANNELS), "separate authorities")
        with owner.host._transaction():
            check(owner, shadow, grants, None)
        self.grants = grants
        return OK

    def accept(self, message):
        op, body = message[:1], message[1:]
        if op == b"I":
            return self.attach(json.loads(body))
        owner, shadow = self.owners["L"]
        if op == b"G":
            return self.allow(owner, shadow, body)
        if op == b"Z":
            require(self.live.pending is None and not owner.work, "missing settlement or extra native work")
            return encoded(self.metrics)
        if op == b"W":
            with owner.host._transaction():
                current(owner, shadow)
                try:
                    owner._authorize(self.grants["revoke"], LEARN)
                except PermissionError:
                    pass
                else:
                    raise ValueError("still authorized")
            self.live.retire()
            self.sent.clear()
            self.receipt = None
            return OK
        with owner.host._transaction():
            check(owner, shadow, self.grants, self.live)
            if op == b"T":
                require(self.visible is not None, "nothing consumed")
                return OK+self.visible
            if op == b"S":
                require(self.live is None, "second session")
                seed, = SEED.unpack(body)
                self.live = Strategy(seed)
                return OK
            if op == b"U":
                seq, *flags = ADMIT.unpack(body)
                if self.receipt is not None:
                    require(body == self.receipt, "another receipt")
                    return b"D"+body
                require(len(self.sent) == len(LABELS) and seq == self.live.seq and self.latest is not None,
                        "incomplete deliveries")
                require(tuple(flags) == controls(seq, self.live.books["revoke"] is None), "feedback flags")
            elif op == b"P":
                seq, i, n = HEADER.unpack(body[:HEADER.size])
                require(seq == self.live.seq and i < len(LABELS), "trial and method")
                if i in self.sent:
                    require(body == self.sent[i], "different repeat")
                    return b"D"+DISPATCH.pack(seq, i)
                k = LABELS[i]
                windows = decode(n, body[HEADER.size:], values(self.live.pending[k]))
                require([s for s, _ in rows(windows)] == self.signals, "different recovered states")
                require(self.latest is None or self.latest == windows, "recovered symbols")
            elif op == b"V":
                seq, i = DISPATCH.unpack(body)
                require(seq == self.live.seq and i in self.sent and self.latest is not None, "spent approval")
                return OK+bytes(y for _, y in rows(self.latest))
            elif op == b"A":
                seq, state = DISPATCH.unpack(body)
                require(seq == self.live.seq and self.live.pending and not self.sent, "late decision")
                choice = action(self.live.pending, state)
            elif op == b"R":
                seq, = SEQ.unpack(body)
                require(seq == self.live.seq+1 and not self.live.pending, "pending feedback")
            else:
                raise ValueError("unknown operation")
        if op == b"U":
            self.live.settle(seq, tuple(flags), self.latest)
            self.metrics.update(settlements=1)
            self.receipt = body
            self.signals.clear()
            self.visible = SEQ.pack(seq)+bytes(y for _, y in rows(self.latest))
            self.latest = None
            self.sent.clear()
            return OK+body
        if op == b"P":
            self.sent[i] = body
            self.latest = windows
            self.metrics.update(trials=1, symbols=len(self.signals))
            return OK+DISPATCH.pack(seq, i)
        if op == b"A":
            self.signals.append(state)
            return choice.to_bytes(3, "big")
        self.receipt = None
        masks, _ = self.live.choose(seq)
        return OK+bytes(masks[k] for k in LABELS)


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
