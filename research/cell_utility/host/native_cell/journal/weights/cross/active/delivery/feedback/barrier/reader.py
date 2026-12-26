"""Single-purpose reader with local activation or a full paid prefix transcript."""
from contextlib import closing
import sys

from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, get, put)
from ..frames.codec import take
from ..insertion.model import rows
from ..solo.codec import CONTROL, FAIL, ROUTES, STEP, receipt, state_for
from ..solo.reader import Reader
from .codec import ARMS, CASES, NO_END, parse, rule


class Consumer(Reader):
    def __init__(self, case):
        super().__init__()
        self.case = case

    def control(self, message):
        if message[:1] == b"I":
            self.label = ARMS[message[1]]
            message = b"I"+bytes([ROUTES.index(rule(self.label))])+message[2:]
        return super().control(message)

    def prepare(self, code):
        if self.case == "L":
            require(code == STEP+5, "unexpected remote step")
        return super().prepare(code)

    def receive(self, stream, first):
        if first == NO_END:
            return FAIL
        raw, seq, flag, records = parse(stream, first, self.case, self.label, self.mask, self.prefix)
        self.valid()
        require(self.mask is not None and seq == self.choice.n+1, "wrong sequence")
        require(flag == state_for(self.k, seq, self.choice.retired), "status not authorized")
        saved = (raw, seq, records, flag)
        duplicate = self.pending is not None
        require(not duplicate or self.pending == saved, "not the original transaction")
        reply = receipt(self.k, seq, self.mask, flag, duplicate, [y for _, y in rows(records)])
        self.valid()
        self.pending = saved
        return reply


def run(case):
    require(case in CASES, "case")
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    with closing(Consumer(case)) as reader:
        while True:
            tag = take(inp, 1)
            if tag == CONTROL:
                message = get(inp)
                try:
                    answer = reader.control(message)
                except (PermissionError, ValueError, KeyError):
                    answer = DENY
                put(out, answer)
                if message == b"Z":
                    return
            else:
                try:
                    if STEP <= tag[0] < STEP+10:
                        answer = reader.prepare(tag[0])
                    else:
                        answer = reader.receive(inp, tag)
                except (PermissionError, ValueError, KeyError):
                    answer = FAIL
                out.write(answer)
                out.flush()


if __name__ == "__main__":
    run(sys.argv[1])
