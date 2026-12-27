"""Integer normal equations and an exact quantized readout computed in the recipient."""
from fractions import Fraction
from stream_owner import require
from .contract import Q

D = 11


def zero():
    return [[[0]*(D+1) for _ in range(D)]+[[0, 0] for _ in range(4)] for _ in range(2)]


def cell(t, row):
    return 2*int(bool(row[2] or row[3]))+row[7] if t == 0 else 2*int(row[4] > 0)+row[8]


def add(block, t, row, y):
    require(len(row) == D and y in (False, True), "design")
    for x, vec in zip(row, block[t][:D]):
        for j, v in enumerate(row):
            vec[j] += x*v
        vec[-1] += x*int(y)
    count = block[t][D+cell(t, row)]
    count[0] += int(y)
    count[1] += 1


def total(blocks):
    out = zero()
    for block in blocks:
        for left, right in zip(out, block, strict=True):
            for a, b in zip(left, right, strict=True):
                for j, x in enumerate(b):
                    a[j] += x
    return out


def fit(rows):
    # All diagonal pivots stay positive because X'X + 4I is positive definite.
    a = [[Fraction(x+4*int(i == j)) for j, x in enumerate(row)] for i, row in enumerate(rows[:D])]
    for i in range(D):
        p = a[i][i]
        require(p > 0, "positive pivot")
        a[i] = [x/p for x in a[i]]
        for j in range(D):
            if i != j:
                a[j] = [x-a[j][i]*y for x, y in zip(a[j], a[i])]
    return [round(Q*r[-1]) for r in a]


class Model:
    def __init__(self, values):
        self.tables = {**values, "M": total(values.values())}
        self.coeff = {k: [fit(mat) for mat in block] for k, block in self.tables.items()}

    def score(self, key, t, row):
        if key == "L":
            hit, n = self.tables["M"][t][D+cell(t, row)]
            return round(Fraction(Q*(hit+1), n+2))
        return sum(a*b for a, b in zip(self.coeff[key][t], row, strict=True))

    def order(self, key, fields, limit):
        kind = "R" if key == "RM" else "M" if key == "MR" else key
        if kind == "N":
            return [[], []]
        if kind == "R":
            scores = [x[2]*100000+x[3]*10000+x[4]*100+x[1]*10+x[5] for _, x in fields]
        else:
            scores = [self.score(kind, 0, row) for _, row in fields]
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        selected = list(dict.fromkeys(fields[i][0] for i in order))
        return [scores, selected[:limit or None]]

    def finish(self, method, fields, scores, options):
        rule = "M" if method == "RM" else "R" if method == "MR" else method
        decision, matrix = [], []
        for i, candidates in options:
            if rule == "R":
                ranks = [v[9]*100000+v[8]*10000+v[3]*1000+v[4]*100-v[10]*10-v[1] for v in candidates]
            else:
                ranks = [self.score(rule, 1, v) for v in candidates]
            matrix.append(ranks)
            if not ranks:
                continue
            best = ranks.index(max(ranks))
            x, v = fields[i][1], candidates[best]
            if method in ("R", "RM"):
                accept = bool(v[9] or ((x[2] or x[3] or x[4]) and (v[8] or v[4] or (x[7] and v[3]))))
            else:
                accept = scores[i] > Q//2
            if accept:
                decision.append([i, best])
        return [matrix, decision]
