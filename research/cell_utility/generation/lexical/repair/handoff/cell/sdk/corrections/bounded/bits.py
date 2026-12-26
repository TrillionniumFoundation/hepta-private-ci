"""Exact finite seven-bin arithmetic and length-free packet reads."""
from bisect import bisect_right
from itertools import accumulate
from math import comb

from ...telemetry.coder import BASE
from ..codec import width, accumulate as number, reverse, unbag

SHIFT = 14
assert 1 << SHIFT == BASE


def shortest(lo, span, precision):
    """Return integer j, length l for a shortest dyadic cell inside [lo,lo+span)/2^precision."""
    assert span > 0 and 0 <= lo <= (1 << precision)-span
    skipped = span.bit_length()-1
    for k in (skipped, skipped-1):
        start = -((-lo) >> k)
        if (start+1) << k <= lo+span:
            return start, precision-k
    raise AssertionError("one of the two scales contains an aligned cell")


def arithmetic(labels, masses):
    lower, span = 0, 1
    for y, mass in zip(labels, masses, strict=True):
        lower = (lower << SHIFT)+span*sum(mass[:y])
        span *= mass[y]
    tag, small = shortest(lower, span, SHIFT*len(labels))
    bound = width(7**len(labels))
    direct = bound <= small
    if direct:
        size = 1+bound
        tag = (1 << bound)+number(labels, 7)
    else:
        size = 1+small
    pad = (-size) % 8
    packet = (tag << pad).to_bytes((size+pad)//8, "big")
    return packet, dict(direct=int(direct), bits=size, ceiling=bound+1, pad=pad)


class Bits:
    def __init__(self, read):
        self.read = read
        self.word = self.left = self.used = 0
        self.bytes = bytearray()

    def take(self, n):
        self.used += n
        if self.left < n:
            want = (n-self.left+7)//8
            data = self.read(want)
            assert len(data) == want
            self.bytes.extend(data)
            self.word = (self.word << (8*want))+int.from_bytes(data, "big")
            self.left += 8*want
        self.left -= n
        high, self.word = divmod(self.word, 1 << self.left)
        return high

    def finish(self):
        assert self.word == 0 and self.left < 8
        assert self.used+self.left == 8*len(self.bytes)


class Interval:
    def __init__(self, stream):
        self.stream = stream
        self.lower, self.span = 0, 1
        self.precision = self.bits = self.prefix = 0

    def predict(self, mass):
        cuts = tuple(accumulate(mass))
        assert cuts[-1] == BASE
        self.precision += SHIFT
        lower = self.lower << SHIFT
        while True:
            # The bits read describe one dyadic cell. Stop as soon as one
            # outcome fully contains it, including equality at the top edge.
            gap = (self.prefix << self.precision)-(lower << self.bits)
            unit = self.span << self.bits
            y = bisect_right(cuts, gap//unit)
            assert 0 <= y < 7 and gap >= 0
            if gap+(1 << self.precision) <= cuts[y]*unit:
                self.lower = lower+self.span*(cuts[y]-mass[y])
                self.span *= mass[y]
                return y
            assert self.bits < self.precision
            self.prefix = (self.prefix << 1)+self.stream.take(1)
            self.bits += 1


class Decode:
    """A call ends at the current padded byte, without first fetching the next byte."""
    def __init__(self, read, n, use_arithmetic):
        self.stream, self.j = Bits(read), 0
        self.decoder = None
        if self.stream.take(1):
            self.absolute = reverse(self.stream.take(width(7**n)), n, 7)
        elif use_arithmetic:
            self.decoder = Interval(self.stream)
        else:
            self.absolute = None
            count = self.stream.take(n.bit_length())
            assert count <= n
            code = self.stream.take(width(comb(n, count)*6**count))
            rank, digits = divmod(code, 6**count)
            self.patch = dict(zip(unbag(rank, n, count), reverse(digits, count, 6), strict=True))

    def next(self, guess, mass):
        i = self.j
        self.j += 1
        if self.decoder:
            return self.decoder.predict(mass)
        if self.absolute is not None:
            return self.absolute[i]
        if i not in self.patch:
            return guess
        op = self.patch[i]
        return op+int(op >= guess)
