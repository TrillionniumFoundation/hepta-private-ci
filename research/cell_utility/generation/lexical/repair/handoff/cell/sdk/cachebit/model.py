"""Empirical one-bit encoders. No test arrays, raw responses or task IDs."""
from collections import Counter
from dataclasses import dataclass
from itertools import groupby
from operator import itemgetter

from ..observation.model import MISSING, Student, points, winners

ARMS = ("joint", "exact", "none", "R", "C", "two", "full",
        "expired", "mismatch", "no_store", "limited", "deny")
ENCODERS = ("joint", "exact")
RECOVER = ("expired", "mismatch", "no_store")
REFERENCE = ("none", "R", "C")
SINGLE = ("full", "joint", "exact")


def bit(code, x):
    return (code >> x) & 1


@dataclass(frozen=True, repr=False)
class Codec:
    code: int
    answers: tuple
    hits: int
    utility: int


def fit_group(rows):
    """A lossless search over all complement classes and every allowed set pair."""
    if not rows or any(x not in range(8) for x, _ in rows):
        raise ValueError("complete approved training required")
    overall = winners(tuple(sorted(Counter(y for _, y in rows).items())))
    choices = [[], []]
    for code in range(0, 256, 2):
        counts = [Counter(), Counter()]
        for x, y in rows:
            counts[bit(code, x)][y] += 1
        labels = [winners(tuple(sorted(t.items()))) if t else overall for t in counts]
        for i in (0, 1):
            pair = tuple(a[i] for a in labels)
            hits = utility = 0
            for b, cell in enumerate(counts):
                for y, n in cell.items():
                    h, _, u = points(y, pair[b])
                    hits += n*h
                    utility += n*u
            choices[i].append(Codec(code, pair, hits, utility))
    return dict(joint=max(choices[0], key=lambda c: (c.utility, c.hits, -c.code)),
                exact=max(choices[1], key=lambda c: (c.hits, c.utility, -c.code)))


def fit(training):
    return {r: fit_group([(x, y) for _, x, y in block])
            for r, block in groupby(sorted(training), itemgetter(0))}


class Predictor:
    def __init__(self, samples):
        self.tables = fit(samples)
        self.local = Student(samples)

    def upload(self):
        return bytes(self.tables[r][arm].code for r in sorted(self.tables) for arm in ENCODERS)

    def summary(self):
        return {k: dict(hits=sum(t[k].hits for t in self.tables.values()),
                        utility=sum(t[k].utility for t in self.tables.values())) for k in ENCODERS}

    def forecast(self, r, arm, x):
        if x == MISSING or r not in self.tables:
            return self.local.forecast(r, "none", 0)[0][0]
        if arm in ENCODERS:
            return self.tables[r][arm].answers[x]
        query = arm if arm in REFERENCE else "UD"
        return self.local.forecast(r, query, x)[0][0]
