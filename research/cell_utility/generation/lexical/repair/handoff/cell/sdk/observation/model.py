"""Only integer reason groups, approved projections and public train action sets."""
from collections import Counter, defaultdict
from functools import lru_cache
from random import Random

NTRAIN, NTEST, PRICE = 74, 40, 3332
PERMUTATIONS, SEED = 1000, 861410
NAMES = 5
QUERIES = ("none", "U", "R", "S", "D", "UD")
ARMS = QUERIES + ("C", "deny")
MASK = dict(none=0, U=1, R=2, S=4, D=6, UD=7)
BIND, USAGE, DETAILS = 11, 12, 13
MISSING = 255
DONE = 100


def reads(query):
    if query == "none":
        return ()
    return (BIND,) + ((USAGE,) if "U" in query else ()) + ((DETAILS,) if query != "U" else ())


def points(y, z):
    n = y.bit_count()+z.bit_count()
    h = int(y == z)
    f = 20000*(y & z).bit_count()//n if n else 10000
    return h, f, PRICE*h+f


def preference(z):
    # Prefer smaller sets, then the alphabetically earliest set. Lower rank wins.
    return z.bit_count(), tuple(i for i in range(NAMES) if z & 1 << i)


MENU = tuple(sorted(range(1 << NAMES), key=preference))
SCORES = tuple(tuple(points(y, z) for z in range(1 << NAMES)) for y in range(1 << NAMES))


@lru_cache(maxsize=65536)
def winners(counts):
    def test(z):
        h = u = 0
        for y, n in counts:
            a, _, b = SCORES[y][z]
            h += n*a
            u += n*b
        return h, u
    values = {z: test(z) for z in MENU}
    return (max(MENU, key=lambda z: values[z][::-1]), max(MENU, key=values.get))


def predict(rows, arm, x):
    local = [y for a, y in rows if a != MISSING and x != MISSING and a & MASK[arm] == x & MASK[arm]]
    pool = local or [y for _, y in rows]
    return winners(tuple(sorted(Counter(pool).items()))), not local


def choose(rows):
    """Training only. Each held observation is queried using a fixed candidate."""
    totals = {}
    for query in QUERIES[:4]:
        score = 0
        for i, (x, y) in enumerate(rows):
            estimates, _ = predict(rows[:i]+rows[i+1:], query, x)
            score += points(y, estimates[0])[2]
        totals[query] = score
    return max(totals, key=totals.get), totals


class Student:
    """Compile tables once. No access to a task identifier, simulator or reference."""
    def __init__(self, training):
        by_reason = defaultdict(list)
        for r, x, y in training:
            by_reason[r].append((x, y))
        self.selected = {}
        self.loo = Counter()
        self.table = {}
        self.permuted = {}
        self.baseline = winners(tuple(sorted(Counter(y for _, _, y in training).items())))
        rng = Random(SEED)
        for r in sorted(by_reason):
            rows = by_reason[r]
            query, totals = choose(rows)
            self.loo.update(totals)
            self.loo["C"] += totals[query]
            self.selected[r] = query
            for k in QUERIES:
                for x in symbols(k):
                    self.table[r, k, x] = predict(rows, k, x)
            baseline = self.table[r, "none", 0][0][0]
            self.permuted[r, MISSING] = bytes([baseline])*PERMUTATIONS
            for x in symbols(query):
                self.permuted[r, x] = bytearray()
            for _ in range(PERMUTATIONS):
                answers = [a for a, _ in rows]
                rng.shuffle(answers)
                sample = [(a, row[1]) for a, row in zip(answers, rows, strict=True)]
                for x in symbols(query):
                    prediction, _ = predict(sample, query, x)
                    self.permuted[r, x].append(prediction[0])

    def query(self, r, arm):
        if arm == "C":
            return self.selected.get(r, "none")
        return "U" if arm == "deny" else arm

    def forecast(self, r, arm, x):
        k = self.query(r, arm)
        if r not in self.selected:
            return self.baseline, True
        if x == MISSING:
            return self.table[r, "none", 0][0], True
        return self.table[r, k, x]

    def control(self, r, x):
        return self.permuted.get((r, x), bytes([self.baseline[0]])*PERMUTATIONS)


def symbols(k):
    return tuple(x for x in range(8) if x & MASK[k] == x)
