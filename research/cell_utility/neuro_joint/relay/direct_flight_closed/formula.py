"""Exact allocation from local decrease events, with a nonlinear packing tail."""
from dataclasses import dataclass, field
from math import factorial
from ..direct_flight.simulator import check
from ..direct_flight_offer.value import ALL, INF, ORDERS, coverage, choose
from ..direct_flight_witness.price import SLOTS

BITS = tuple(1 << i for i in range(8))
METRICS = ("publications", "slots", "decreases", "indicators", "pairs",
           "heavy", "local_states", "nonzero_states", "all_up_discount", "all_down_discount")


def legal_pairs():
    return [(a, b) for a in range(1, 256) for b in range(256) if not a & b]


def share(a, b):
    check(0 < a <= ALL and 0 <= b <= ALL and not a & b, "disjoint masks")
    plus = ORDERS//(a | b).bit_count()
    minus = plus-ORDERS//b.bit_count() if b else 0
    return tuple(plus if a & flag else minus if b & flag else 0 for flag in BITS)


def residual(n):
    check(0 <= n <= SLOTS, "valid block")
    return 0 if n <= 2 else -1 if n == 3 else 3+(41*n+7)//8-6*n


def subsets(mask):
    sub = mask
    while True:
        yield sub
        if not sub:
            return
        sub = (sub-1) & mask


def packet_tail(changes):
    """Players outside mask cannot affect the price on any changed slot."""
    mask = sum(flag for i, flag in enumerate(BITS)
               if any(q[i] < INF for _, q in changes))
    size = mask.bit_count()
    values = {}
    for s in subsets(mask):
        active = [i for i, flag in enumerate(BITS) if s & flag]
        up, down = [0]*8, [0]*8
        for p, q in changes:
            old = min((p[i] for i in active), default=INF)
            new = min((q[i] for i in active), default=INF)
            if new < old:
                for i in active:
                    up[i] += q[i] < old
                for i in range(1, 8):
                    down[i] += not (s & BITS[i] and q[i] == new)
        values[s] = (sum(map(residual, up[1:])), sum(map(residual, down[1:])))
    correction = [[0, 0] for _ in BITS]
    for i, flag in enumerate(BITS):
        if mask & flag:
            for t in subsets(mask ^ flag):
                k = t.bit_count()
                weight = ORDERS*factorial(k)*factorial(size-k-1)//factorial(size)
                for j in (0, 1):
                    correction[i][j] += weight*(values[t | flag][j]-values[t][j])
    return mask, values, correction


@dataclass
class Direct:
    terms: dict = field(default_factory=dict)
    tails: list = field(default_factory=list)
    stats: list = field(default_factory=lambda: [0]*len(METRICS))
    shares: list = field(default_factory=lambda: [[0, 0, 0] for _ in BITS])

    def emit(self, a, b, j, c):
        self.stats[3] += 1
        self.terms.setdefault((a, b), [0, 0, 0])[j] += c

    def slot(self, p, q):
        self.stats[1] += 1
        lower = {}
        for i, x in enumerate(q):
            if x < p[i]:
                self.stats[2] += 1
                flag = BITS[i]
                lower[x] = lower.get(x, 0) | flag
                if i:
                    prior = sum(f for f, v in zip(BITS, p) if v <= x)
                    self.emit(flag, prior, 1, 6)
        for x, a in lower.items():
            b = sum(f for f, v, w in zip(BITS, p, q) if v <= x or w < x)
            self.emit(a, b, 2, 42)
            for bit in BITS[1:]:
                if a & bit:
                    self.emit(bit, b, 2, -6)

    def correct(self, changes):
        mask, values, correction = packet_tail(changes)
        self.tails.append((mask, values))
        self.stats[5] += 1
        self.stats[6] += len(values)
        self.stats[7] += sum(any(row) for row in values.values())
        self.stats[8] -= values[mask][0]
        self.stats[9] -= values[mask][1]
        for i, (up, down) in enumerate(correction):
            self.shares[i][1] += up
            self.shares[i][2] += down

    def complete(self, kernel):
        self.stats[4] = len(self.terms)
        for (a, b), (hits, up, down) in self.terms.items():
            for row, marginal in zip(self.shares, kernel(a, b), strict=True):
                row[0] += hits*marginal
                row[1] += up*marginal
                row[2] += down*marginal

    def collapsed(self):
        return [[g, u+d, 9000*g-u-d] for g, u, d in self.shares]

    def value(self, s):
        """Independent reconstruction for check only, outside allocation timing."""
        gross = up = down = 0
        for (a, b), (g, u, d) in self.terms.items():
            if a & s and not b & s:
                gross += g
                up += u
                down += d
        for mask, correction in self.tails:
            u, d = correction[mask & s]
            up += u
            down += d
        return [gross, up, down, 9000*gross-up-down]


def direct(events, tape, kernel=share):
    check(len(choose(events, ALL)) == len(events), "unobserved replacement risk")
    out = Direct()
    for mask in coverage(events):
        out.emit(mask, 0, 0, 1)
    previous = -1
    for date, updates in tape:
        check(date >= previous and date >= 0 and len(updates) == 8, "time or shape")
        if date != previous:
            books = {}
            previous = date
        changes = []
        out.stats[0] += 1
        for slot in sorted(set().union(*updates)):
            check(0 <= slot < SLOTS, "slot range")
            p = books.get(slot, (INF,)*8)
            q = list(p)
            for i, row in enumerate(updates):
                if slot in row:
                    check(0 <= row[slot] < p[i], "strict local improvement")
                    q[i] = row[slot]
            q = books[slot] = tuple(q)
            out.slot(p, q)
            changes.append((p, q))
        if len(changes) >= 3:
            out.correct(changes)
    out.complete(kernel)
    return out
