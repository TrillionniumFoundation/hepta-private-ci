"""One role and one outstanding message per local reader process."""
from contextlib import closing
import json
import sys

from host import LEARN
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    Consumer, DENY, OK, current, get, put)
from ..allocation.policy import RULES, values
from ..frames.codec import take
from ..insertion.model import decode, rows
from .codec import CONTROL, FAIL, ROUTES, STEP, receipt, state_for, unpack_packet
from .engine import Choice


EXTRA = "private-ordered-ack-v1"


class Reader(Consumer):
    def __init__(self):
        super().__init__()
        self.pending = self.last = self.mask = self.learning = None
        self.prefix = []

    def settle(self):
        if self.pending is not None:
            _, seq, actual, status = self.pending
            self.choice.accept(seq, actual, status)
            self.last = bytes(y for _, y in rows(actual))
            self.pending, self.mask = None, None
            self.prefix.clear()

    def valid(self):
        owner, shadow = self.owners["L"]
        with owner.host._transaction():
            current(owner, shadow)
            if self.choice.history is not None:
                require(self.learning is not None, "missing grant")
                owner._authorize(self.learning, LEARN)

    def control(self, packet):
        code, body = packet[:1], packet[1:]
        if code == b"I":
            self.k = ROUTES[body[0]]
            self.choice = Choice(self.k)
            return self.attach(json.loads(body[1:]))
        owner, shadow = self.owners["L"]
        if code == b"G":
            purpose, consent, grant = json.loads(body)
            require(self.k not in RULES and consent is True and purpose == EXTRA, "no consent")
            with owner.host._transaction():
                current(owner, shadow)
                owner._authorize(grant, LEARN)
            self.learning = grant
            return OK
        if code == b"W":
            require(not self.prefix and self.pending is None, "unresolved delivery")
            with owner.host._transaction():
                current(owner, shadow)
                try:
                    owner._authorize(self.learning, LEARN)
                except PermissionError:
                    pass
                else:
                    raise ValueError("active grant")
            self.choice.retire()
            self.learning = None
            return OK
        if code == b"Z":
            require(not self.pending and not self.prefix and not owner.work, "unfinished or retrained")
            return OK
        self.valid()
        if code == b"Q":
            return bytes([self.choice.n, self.choice.learned])
        if code == b"T":
            require(self.last is not None, "nothing received")
            return OK+self.last
        require(packet == b"E" and self.pending, "no prior packet")
        self.settle()
        return bytes([self.choice.n, self.choice.learned])

    def prepare(self, code):
        start, state = divmod(code-STEP, 5)
        self.valid()
        if start:
            require(state == 0 and (not self.prefix or self.pending is not None), "incomplete trial")
            self.settle()
            self.mask = self.choice.mask()
        require(self.mask is not None and not self.pending and len(self.prefix) < 64, "no activation")
        self.prefix.append(state)
        return bytes([self.mask])

    def consume(self, raw, seq, status):
        self.valid()
        require(self.mask is not None and seq == self.choice.n+1, "order")
        require(status == state_for(self.k, seq, self.choice.retired), "incorrect feedback request")
        repeat = self.pending is not None
        if repeat:
            require(raw == self.pending[0], "distinct call")
            actual = self.pending[2]
        else:
            actual = decode(self.prefix.count(0), raw[2:], values(self.mask))
            require([s for s, _ in rows(actual)] == self.prefix, "different prefixes")
        answer = receipt(self.k, seq, self.mask, status, repeat, [y for _, y in rows(actual)])
        self.valid()
        if not repeat:
            self.pending = raw, seq, actual, status
        return answer


def run():
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    with closing(Reader()) as reader:
        while True:
            tag = take(inp, 1)
            if tag == CONTROL:
                msg = get(inp)
                try:
                    answer = reader.control(msg)
                except (PermissionError, ValueError, KeyError):
                    answer = DENY
                put(out, answer)
                if msg == b"Z":
                    return
                continue
            if STEP <= tag[0] < STEP+10:
                try:
                    answer = reader.prepare(tag[0])
                except (PermissionError, ValueError, KeyError):
                    answer = FAIL
            else:
                head = tag+take(inp, 1)
                seq, n, status = unpack_packet(reader.k, head)
                payload = take(inp, n)
                try:
                    answer = reader.consume(head+payload, seq, status)
                except (ValueError, PermissionError, KeyError):
                    answer = FAIL
            out.write(answer)
            out.flush()


if __name__ == "__main__":
    run()
