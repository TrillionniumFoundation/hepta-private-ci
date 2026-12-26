"""One independent ledger for each role, fed either the explicit context or all original bytes."""
import sys

from stream_owner import require
from ..frames.codec import take
from ..insertion.model import rows
from ..solo.codec import CONTEXT, FAIL, INACTIVE, STEP, context, extract
from ..solo.verifier import Review, VERIFIED, windows
from .codec import ARMS, CASES, parse, rule


class Observer(Review):
    def __init__(self, case, arm):
        super().__init__(rule(arm))
        self.case, self.arm = case, arm

    def handle(self, stream, op, count, full):
        if op:
            return super().handle(stream, op, count, full)
        require(not self.closed and 1 <= count <= 64, "review state")
        mask = self.mask()
        extra = None
        if full:
            steps = 1 if self.case == "L" else count
            transcript = take(stream, 2*steps)
            require(list(transcript[1::2]) == [mask]*steps, "another table")
            require(transcript[0] == STEP+5 and all(STEP <= z < STEP+5 for z in transcript[2::2]),
                    "activation sequence")
            states = [0]+[z-STEP for z in transcript[2::2]]
            _, seq, flag, records = parse(stream, take(stream, 1), self.case, self.arm, mask, states)
            extra = context(self.k, mask, flag)
        elif self.k in CONTEXT:
            extra = take(stream, 1)
        claim = extract(stream, self.k, count, extra)
        require(claim != FAIL, "failure is not approval")
        n, mode, status, repeat, symbols = claim
        require(n == self.n+1 and mode == mask and repeat == int(n == 1), "delivery")
        require((status == INACTIVE) == (self.fixed is not None), "grant availability")
        actual = windows(symbols)
        if full:
            require((n, status, actual) == (seq, flag, records), "different observations")
            require([y for _, y in rows(records)] == symbols, "lost symbol")
        if status == 0:
            self.update(actual)
        self.n += 1


def run(case, method):
    require(case in CASES and method in {"minimal", "full"}, "audit requested")
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    reviewers = [Observer(case, k) for k in ARMS]
    while not all(r.closed for r in reviewers):
        tag, count = take(inp, 2)
        op, index = divmod(tag, 8)
        reviewers[index].handle(inp, op*8, count, method == "full")
        out.write(VERIFIED)
        out.flush()


if __name__ == "__main__":
    run(*sys.argv[1:])
