"""The only runtime input is the same five-valued, already completed prefix."""
from collections import Counter, defaultdict
from itertools import combinations
from struct import Struct

from prefix import Q
from stream_owner import require
from ..insertion.model import rows


RULES = dict(N=0, A=31, P=11, D=9)
METHODS = ("B", "I", "O", *RULES, "R")
ARMS = (*METHODS, "plain")
PAIRS = tuple(combinations(ARMS, 2))
MULTI = Struct(">5H")
BILLS = Struct(">32H")


def values(mask):
    return [Q if mask >> i & 1 else 0 for i in range(5)] if mask is not None else None


def figures(counts, multi):
    require(len(counts) == len(multi) == 5, "five observed states")
    for i, (a, b) in enumerate(counts):
        require(a >= 0 and 0 <= multi[i] <= b, "impossible parallel total")
    # A prepared branch loses a bit whenever the next symbol is reply or parallel.
    for mask in range(32):
        errors, bits, prepares = 0, 0, 0
        for i, (a, b) in enumerate(counts):
            prepare = mask >> i & 1
            prepares += prepare*(a+b)
            errors += a if prepare else b
            bits += a+b+(a+multi[i] if prepare else b)
        yield errors, bits, prepares


class Moments:
    """An unfilled packet cannot be merged into the next trial."""
    def __init__(self):
        self.counts = [[0, 0] for _ in range(5)]
        self.multi = [0]*5
        self.bills = [0]*32
        self.n = 0

    def absorb(self, windows):
        require(windows, "empty trial")
        counts = [[0, 0] for _ in range(5)]
        parallel = [0]*5
        for state, y in rows(windows):
            counts[state][int(y > 0)] += 1
            parallel[state] += int(y == 2)
        for s, (a, b) in enumerate(counts):
            self.counts[s][0] += a
            self.counts[s][1] += b
            self.multi[s] += parallel[s]
        local = list(figures(counts, parallel))
        current = [(wrong, bits, prepared, (bits+7)//8) for wrong, bits, prepared in local]
        for m, cell in enumerate(current):
            self.bills[m] += cell[-1]
        self.n += 1
        return current

    def metrics(self):
        return [[wrong, bits, self.bills[m]] for m, (wrong, bits, _) in
                enumerate(figures(self.counts, self.multi))]


def choose(native, counts, multi, bills):
    require(len(bills) == 32 and all(isinstance(b, int) for b in bills), "32 bills")
    stats = list(figures(counts, multi))
    require(all(8*bills[m] >= steps for m, (_, steps, _) in enumerate(stats)), "bill below lower bound")
    binary = sum((p > Q//2) << i for i, p in enumerate(native))
    bit = sum((b-multi[i] > a) << i for i, (a, b) in enumerate(counts))
    # If single and reply tie, prepare when parallel calls make the binary decision unambiguous.
    bit += sum((b-multi[i] == a and b > a) << i for i, (a, b) in enumerate(counts))
    require(binary == min(range(32), key=lambda m: (stats[m][0], m)), "binary mismatch")
    require(bit == min(range(32), key=lambda m: (stats[m][1], stats[m][0], m)), "bit mismatch")
    def cost(mask):
        return bills[mask], stats[mask][1], stats[mask][0], mask
    return dict(B=binary, I=bit, O=min(range(32), key=cost), **RULES,
                R=min(RULES.values(), key=cost), plain=None)


class Report:
    def __init__(self):
        self.summary = Counter()
        self.lanes = defaultdict(Counter)
        self.wins = defaultdict(Counter)

    def append(self, actual, params, sizes, points):
        n = sum(len(w)+1 for w in actual)
        self.summary.update(trials=1, windows=len(actual), steps=n, parallel=sum(w.count(2) for w in actual))
        for arm in ARMS:
            size, bits = sizes[arm]
            if arm != "plain":
                mask = params[arm]
                err, expected, prepares, bill = points[mask]
                require(size == bill and expected == bits, "unmatched operational cost")
                self.lanes[arm].update(error=err, prepares=prepares)
            else:
                require(bits == 2*n and size == (bits+7)//8, "literal mismatch")
            self.lanes[arm].update(octets=size, bits=bits, padding=8*size-bits)
        for a, b in PAIRS:
            left, right = sizes[a][0], sizes[b][0]
            self.wins[a, b].update(shorter=int(right < left), longer=int(right > left),
                                   equal=int(right == left))

    def render(self):
        return dict(summary=self.summary, lanes=self.lanes, comparisons=[
            [s["shorter"], s["longer"], s["equal"]] for s in (self.wins[k] for k in PAIRS)])
