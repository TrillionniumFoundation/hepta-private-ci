"""Full-order codes. All sizes are in bytes, no implicit length."""
from bisect import bisect_right
from dataclasses import dataclass
from io import BytesIO

from ..direct_flight.simulator import check
from ..direct_flight_delta.codec import HEAD, indices
from ..direct_flight_rank import rank
from ..direct_flight_mux.code import Code, END

WIDTH = tuple(t[1] for t in rank.OPTIONS)
GROUPS = tuple(tuple(n for n in range(1, 129) if WIDTH[n] == k) for k in range(49))
MASS = tuple(sum(rank.TOTAL[n] for n in group) for group in GROUPS)
OFFSET = tuple(sum(rank.TOTAL[j] for j in GROUPS[WIDTH[n]] if j < n) for n in range(129))
FIXED = Code.make(144, "full")
ORDERED = ("full", "header", "bucket")


def bound(n):
    check(1 <= n <= 256, "possible short ordinals")
    slots = n*256
    starts = [0]
    exact = (slots+1) << 384
    for k in range(1, 49):
        starts.append(slots)
        slots += ((n*MASS[k]-1) >> (8*k))+1
        exact += n*MASS[k] << (384-8*k)
    starts.append(slots)
    return tuple(starts), slots+1, exact


def certificate():
    check(sum(MASS) == (1 << 384)-1 and all(MASS[1:]), "complete histogram")
    cap = 65536 << 384
    rows = {n: bound(n) for n in range(1, 257)}
    necessary = max(n for n, (_, _, x) in rows.items() if x <= cap)
    feasible = max(n for n, (_, used, _) in rows.items() if used <= 65536)
    check(necessary == feasible == 158, "sharp bound")
    return dict(maximum=feasible, unit=1 << 384,
                cases={str(n): dict(words=rows[n][1], kraft=rows[n][2]) for n in (144, 158, 159)})


def exact(read, n):
    out = read(n)
    check(len(out) == n, "truncated frame")
    return out


@dataclass(frozen=True)
class Bucket:
    limit: int
    starts: tuple

    @classmethod
    def make(cls, n):
        start, used, _ = bound(n)
        check(used <= 65536, "insufficient capacity")
        return cls(n, start)

    def encode(self, seq, mask):
        check(1 <= seq <= self.limit, "ordinal")
        positions = indices(mask)
        if not positions:
            return bytes([seq-1])
        n = positions.bit_count()
        k = WIDTH[n]
        x = (OFFSET[n]+rank.number(mask, positions))*self.limit+seq-1
        return ((self.starts[k] << (8*k))+x).to_bytes(2+k, "big")

    def receive(self, seq, read):
        check(1 <= seq <= self.limit, "ordinal")
        first = exact(read, 1)[0]
        if first < self.limit:
            check(first == seq-1, "empty ordinal")
            return 0, 1
        word = 256*first+exact(read, 1)[0]
        k = bisect_right(self.starts, word)-1
        check(1 <= k <= 48, "reserved prefix")
        x = ((word-self.starts[k]) << (8*k))+int.from_bytes(exact(read, k), "big")
        r, phase = divmod(x, self.limit)
        check(r < MASS[k] and phase == seq-1, "padding or wrong ordinal")
        for n in GROUPS[k]:
            if r < rank.TOTAL[n]:
                return rank.restore(n, r), 2+k
            r -= rank.TOTAL[n]
        raise ValueError("population rank")


BASE = 144*256
EXT = BASE+198*144


class Header:
    """Untouched rank bodies. 198 complete pairs and 57 extended groups."""

    @staticmethod
    def encode(seq, mask):
        check(1 <= seq <= 144, "ordinal")
        frame = rank.packet(seq, mask)
        tag = frame[2]
        if not tag:
            return bytes([seq-1])
        x = 144*(tag-1)+seq-1
        header = (BASE+x).to_bytes(2, "big") if tag <= 198 else (
            (EXT << 8)+x-198*144).to_bytes(3, "big")
        return header+frame[3:]

    @staticmethod
    def receive(seq, read):
        check(1 <= seq <= 144, "ordinal")
        first = exact(read, 1)[0]
        if first < 144:
            check(first == seq-1, "empty ordinal")
            return 0, 1
        word = first*256+exact(read, 1)[0]
        check(word < 65535, "terminal in data")
        x = word-BASE if word < EXT else 198*144+256*(word-EXT)+exact(read, 1)[0]
        t, phase = divmod(x, 144)
        check(t < 255 and phase == seq-1, "descriptor or ordinal")
        k = rank.TAGS[t+1][1]
        frame = HEAD.pack(seq, t+1)+exact(read, k)
        return rank.read(seq, frame), 2+int(word >= EXT)+k


CODES = {"full": FIXED, "header": Header(), "bucket": Bucket.make(144),
         "day": Code.make(144, "day"), "implicit": Code.make(144, "implicit")}


def decode(code, seq, frame):
    value, size = code.receive(seq, BytesIO(frame).read)
    check(size == len(frame), "trailing data")
    return value
