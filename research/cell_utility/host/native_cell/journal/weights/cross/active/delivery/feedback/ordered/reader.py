"""Remote receipt and admission for a single precommitted activation."""
from contextlib import closing
import sys

from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.protocol import (
    DENY, get, put)
from ..frames.codec import take
from ..insertion.model import rows
from ..solo.codec import CONTROL, FAIL, STEP, receipt, state_for
from ..barrier.reader import Consumer as Activated
from ..barrier.codec import NO_END
from .codec import CASES, parse


class Consumer(Activated):
    def __init__(self, contract):
        super().__init__("L")
        self.contract = contract

    def receive(self, stream, first):
        if first == NO_END:
            return FAIL
        raw, seq, flag, records = parse(stream, first, self.contract, self.label, self.mask)
        self.valid()
        require(self.mask is not None and self.prefix == [0] and seq == self.choice.n+1, "wrong sequence")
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
