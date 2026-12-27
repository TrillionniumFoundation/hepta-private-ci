"""Dedicated verification channels. No prior script, supplied clock or per-trial record boundaries."""
import sys

from stream_owner import require
from ..frames.codec import take
from ..insertion.model import rows
from ..ordered.codec import parse
from ..ranking.verifier import Observer
from ..solo.codec import FAIL, INACTIVE, STEP, context, extract
from ..solo.verifier import VERIFIED, WITHDRAW, windows
from .codec import RESET, RETIRE, STOP, begin, last, open_route, read_summary


class Independent(Observer):
    def __init__(self, case, arm):
        super().__init__(case, arm)
        self.role = arm
        if arm == "X":
            self.method = "R"

    def event(self, stream, first, full):
        mask = self.mask()
        if full:
            require(first == bytes([STEP+5]) and take(stream, 1) == bytes([mask]), "incorrect activation")
            _, number, flag, records = parse(stream, take(stream, 1), self.case, self.arm, mask)
            count = sum(1+len(w) for w in records)
        else:
            count, claimed, flag = read_summary(stream, self.role, first[0])
            require(claimed == mask, "table mismatch")
        result = extract(stream, self.k, count, context(self.k, mask, flag))
        require(result != FAIL, "missing response")
        seq, chosen, status, repeat, symbols = result
        require(seq == self.n+1 and chosen == mask and repeat == int(seq == 1), "receipt")
        require(status == flag and (flag == INACTIVE) == (self.fixed is not None), "grant coverage")
        actual = windows(symbols)
        if full:
            require(seq == number and actual == records, "not the same record")
            require([v for _, v in rows(actual)] == symbols, "inconsistent positions")
        if status == 0:
            self.update(actual)
        self.n += 1


def run():
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    _, case, arm, scope, full = open_route(take(inp, 1)[0])
    lane = begin(scope)
    reviewer = Independent(case, arm)
    out.write(VERIFIED)
    out.flush()
    while True:
        tag = take(inp, 1)
        if tag in (STOP, RESET, RETIRE):
            position, count = take(inp, 2)
            require(position == lane and count == reviewer.n and count, "wrong progress")
            if tag == RETIRE:
                reviewer.handle(inp, WITHDRAW, count, full)
            elif tag == RESET:
                require(lane < last(scope), "outside authority")
                require(arm != "X" or reviewer.fixed == 9, "retirement")
                lane += 1
                reviewer = Independent(case, arm)
            else:
                require(lane == last(scope), "premature stop")
        else:
            reviewer.event(inp, tag, full)
        out.write(VERIFIED)
        out.flush()
        if tag == STOP:
            return


if __name__ == "__main__":
    run()
