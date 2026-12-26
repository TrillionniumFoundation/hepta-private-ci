"""Independent local replay. No archive, grants, caller script, or hidden status schedule."""
import sys

from stream_owner import require
from ..allocation.policy import RULES, values
from ..frames.codec import take
from ..insertion.model import payload, rows
from .codec import CONTEXT, FAIL, INACTIVE, ROUTES, context, extract, unpack_packet


WITHDRAW, CLOSE = 8, 16
VERIFIED = b"V"


def windows(symbols):
    out, pending = [], []
    for symbol in symbols:
        if symbol:
            pending.append(symbol)
        else:
            out.append(tuple(pending))
            pending.clear()
    require(out and not pending, "unfinished evidence")
    return tuple(out)


class Review:
    """Recompute 32 actual streams, without using the sender's sufficient statistics."""
    def __init__(self, k):
        self.k, self.n = k, 0
        self.fixed = RULES.get(k)
        self.totals = [[0, 0, 0] for _ in range(32)]
        self.closed = False

    def mask(self):
        if self.fixed is not None:
            return self.fixed
        return min(range(32), key=lambda m: (*self.totals[m], m != RULES["D"], m))

    def update(self, records):
        symbols = list(rows(records))
        for m, totals in enumerate(self.totals):
            data, bits = payload(records, values(m))
            totals[0] += len(data)
            totals[1] += bits
            totals[2] += sum((m >> s & 1) != bool(y) for s, y in symbols)

    def handle(self, stream, op, count, full):
        require(not self.closed, "already ended")
        if op in (WITHDRAW, CLOSE):
            require(self.n == count and count > 0, "unaligned control")
            if op == WITHDRAW:
                require(self.k.startswith("X") and self.fixed is None, "invalid retirement")
                self.fixed, self.totals = RULES["D"], None
            else:
                self.closed = True
            return
        require(op == 0 and 1 <= count <= 64, "record header")
        expected = self.mask()
        extra = None
        if full:
            number, n, flag = unpack_packet(self.k, take(stream, 2))
            data = take(stream, n)
            extra = context(self.k, expected, flag)
        elif self.k in CONTEXT:
            extra = take(stream, 1)
        event = extract(stream, self.k, count, extra)
        require(event != FAIL, "failure is not evidence")
        seq, mode, status, repeat, symbols = event
        require(seq == self.n+1 and mode == expected and repeat == int(seq == 1), "receipt order or mask")
        require((status == INACTIVE) == (self.fixed is not None), "grant availability")
        records = windows(symbols)
        if full:
            require((number, flag) == (seq, status), "request not bound")
            require(data == payload(records, values(mode))[0], "wire mismatch")
        if status == 0:
            self.update(records)
        self.n += 1


def run(full):
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    reviewers = [Review(k) for k in ROUTES]
    while not all(r.closed for r in reviewers):
        tag, count = take(inp, 2)
        op, index = divmod(tag, len(ROUTES))
        reviewers[index].handle(inp, op*len(ROUTES), count, full)
        out.write(VERIFIED)
        out.flush()


if __name__ == "__main__":
    require(sys.argv[1] in {"minimal", "full"}, "verification mode")
    run(sys.argv[1] == "full")
