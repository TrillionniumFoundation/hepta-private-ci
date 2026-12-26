"""No fitted priors. Every online update uses just one already decoded complete trial."""
from fractions import Fraction
from random import Random

from stream_owner import require
from ..allocation.policy import Moments, RULES


CHANNELS = ("full", "deny", "missing", "revoke")
POLICIES = ("B", "I", "F", "H")
LABELS = (*RULES, *(c+"_"+p for c in CHANNELS for p in POLICIES))
WITHDRAWN = 3
ALLOW, REJECT, UNKNOWN = range(3)


def controls(seq, retired):
    return (ALLOW, REJECT if seq % 3 == 0 else ALLOW, UNKNOWN if seq % 3 == 0 else ALLOW,
            WITHDRAWN if retired else ALLOW)


def losses(windows):
    return [(e, w, b) for e, w, _, b in Moments().absorb(windows)]


def action(masks, state):
    require(0 <= state < 5, "prefix")
    return sum(((masks[k] >> state) & 1) << i for i, k in enumerate(LABELS))


class Experts:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.trials = 0
        self.table = [[0, 0, 0] for _ in range(32)]

    def choose(self):
        def by(column):
            def key(i):
                e, w, b = self.table[i]
                return self.table[i][column], w, e, i != RULES["D"], i
            return min(range(32), key=key)

        high = max(row[2] for row in self.table)
        weights = [1 << (high-row[2]) for row in self.table]
        draw = self.rng.randrange(sum(weights))
        for mask, count in enumerate(weights):
            if draw < count:
                return (by(0), by(1), by(2), mask), weights
            draw -= count
        raise ValueError("draw outside support")

    def add(self, observed):
        self.trials += 1
        for total, point in zip(self.table, observed, strict=True):
            for j, v in enumerate(point):
                total[j] += v


class Strategy:
    def __init__(self, seed):
        self.books = {name: Experts(seed) for name in CHANNELS}
        self.seq = 0
        self.pending = None

    def choose(self, seq):
        require(seq == self.seq+1 and self.pending is None, "unsettled feedback")
        masks = dict(RULES)
        weights = {}
        for k, book in self.books.items():
            if book is None:
                choices, dist = (RULES["D"],)*4, [int(i == RULES["D"]) for i in range(32)]
            else:
                choices, dist = book.choose()
            weights[k] = dist
            masks.update({k+"_"+p: m for p, m in zip(POLICIES, choices, strict=True)})
        self.seq, self.pending = seq, masks
        return masks, weights

    def settle(self, sequence, consent, windows):
        require(sequence == self.seq and self.pending and len(consent) == len(CHANNELS), "receipt order")
        require(all(status in (ALLOW, REJECT, UNKNOWN) if self.books[k] is not None else status == WITHDRAWN
                    for k, status in zip(CHANNELS, consent)), "receipt scope")
        entries = losses(windows) if ALLOW in consent else None
        for k, status in zip(CHANNELS, consent, strict=True):
            if status == ALLOW:
                self.books[k].add(entries)
        self.pending = None
        return entries

    def retire(self):
        require(self.pending is None and self.books["revoke"] is not None, "retirement boundary")
        self.books["revoke"] = None


class Certificate:
    """Metrics never feed the engine. Evaluate all histories, including held feedback, only afterwards."""
    def __init__(self):
        self.allowed = [0]*32
        self.all = [0]*32
        self.subset = self.total = Fraction(0)
        self.visible = self.actual = self.n = self.ranges = self.squares = 0

    def add(self, status, weights, draw, entries):
        y = [v[2] for v in entries]
        spread = max(y)-min(y)
        mean = Fraction(sum(w*v for w, v in zip(weights, y, strict=True)), sum(weights))
        self.actual += y[draw]
        self.total += mean
        self.all = [a+b for a, b in zip(self.all, y)]
        if status == ALLOW:
            self.subset += mean
            self.visible += y[draw]
            self.allowed = [a+b for a, b in zip(self.allowed, y)]
            self.squares += spread*spread
            self.n += 1
        else:
            self.ranges += spread

    def result(self):
        # Four positive terms of the series 2 atanh(1/3) are a strict lower bound on ln(2).
        lower = sum(Fraction(2, k*3**k) for k in (1, 3, 5, 7))
        excess = self.subset-min(self.allowed)
        full = self.total-min(self.all)
        require(excess <= 5+lower*self.squares/8 and full <= excess+self.ranges, "regret certificate")
        def micro(value):
            return int(value*10**6//1)
        return dict(admitted=self.n, admitted_min=min(self.allowed), fixed_min=min(self.all),
                    admitted_H=self.visible, actual_H=self.actual,
                    allowed_mean_micro=micro(self.subset), mean_micro=micro(self.total),
                    squared_ranges=self.squares, missing_ranges=self.ranges)
