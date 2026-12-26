"""For the new learners, check prices from integer cutoffs without calling the byte encoder."""
import sys

from stream_owner import require
from ..frames.codec import take
from ..ordered.audit import lengths
from ..ordered.codec import CASES, rank
from ..ordered.verifier import Observer as Replay
from ..solo.verifier import VERIFIED
from .policy import ARMS, ONLINE, alias


class Observer(Replay):
    def __init__(self, case, arm):
        super().__init__(case, alias(arm))
        self.method = arm

    def mask(self):
        if self.fixed is not None or self.method not in ONLINE:
            return super().mask()
        first = [9] if self.method == "V" else [31, 11]
        pool = range(32) if self.method != "R" else first
        def key(i):
            return self.totals[i][0], (first.index(i) if i in first else len(first)), i
        return min(pool, key=key)

    def update(self, records):
        if self.method not in ONLINE:
            return super().update(records)
        s = sum(1+len(w) for w in records)
        for i in ((11, 31) if self.method == "R" else range(32)):
            self.totals[i][0] += lengths(s, rank(records, i))[self.case]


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
