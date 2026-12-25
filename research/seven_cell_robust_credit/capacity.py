"""Post-outcome family limits. These functions may use C outcomes, never for selection."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

from swap import NAMES, Q, RULES, Step, check, clip, consume, panel, prepare, source, track


def two_parent_limit(points):
    # Benefits measured in loss saved. A maximum of min(x,y) on the convex
    # hull is at a vertex or crosses x=y on an edge. Enumerating all chords
    # includes every edge and uses exact rational arithmetic.
    candidates = [(min(x, y), j, j, Fraction(1)) for j, (x, y) in enumerate(points)]
    for i, j in combinations(range(len(points)), 2):
        x, y = points[i]
        u, v = points[j]
        den = x-y-u+v
        if den:
            w = Fraction(v-u, den)
            if 0 < w < 1:
                z = w*x+(1-w)*u
                check(z == w*y+(1-w)*v, "intersection")
                candidates.append((z, i, j, w))
    best, i, j, w = max(candidates)
    return dict(ceiling=float(best), exact=str(best), positive=best > 0,
                rules=[i, j], first_weight=str(w))


def oracle_switches(rows, target):
    # Allow hindsight even for the first expert. Exact k-or-fewer-switch DP.
    costs = [0]*7
    loss = [[abs(value-y) for value in row] for row, y in rows]
    table = []
    for row in loss:
        costs = [a+b for a, b in zip(costs, row, strict=True)]
        table.append(costs)
    if min(table[-1]) < target:
        return 0
    if sum(map(min, loss)) >= target:
        return None
    for k in range(1, len(rows)):
        prev = table
        table = [loss[0]]
        for t, row in enumerate(loss[1:], 1):
            change = min(prev[t-1])
            table.append([r+min(stay, change) for r, stay in zip(row, table[-1], strict=True)])
        if min(table[-1]) < target:
            return k
    raise ValueError("oracle inconsistency")


def run(folder):
    step = Step()
    locked = prepare(folder, step)
    result = {}
    combined = [[Fraction(), Fraction()] for _ in RULES]
    for name in NAMES:
        series, lag, _, b, _ = source(folder, name)
        choice = locked[name]
        rows = list(panel(list(map(clip, series)), lag, step))[b-lag-1:]
        errors, _, n, _ = consume(folder, name, choice, step)
        strong = min(errors[k] for k in ("fixed0", "fixed1", "last", "season", "average", "local"))
        target = [min(strong, errors[f"p{i}i0"]) for i in range(2)]
        points = []
        for j in range(len(RULES)):
            gains = []
            for i in range(2):
                cost = track(rows, choice[f"p{i}"], j, step)[0]
                gain = Fraction(target[i]-cost, Q*n)
                gains.append(gain)
                combined[j][i] += gain/len(NAMES)
            points.append(gains)
        result[name] = dict(two_parent=two_parent_limit(points),
                            distinct_payoffs=len(set(map(tuple, points))),
                            min_hindsight_switches=oracle_switches(rows, min(target)),
                            pure_winners=[j for j, p in enumerate(points) if min(p) > 0])
    return dict(post_hoc=True, by_source=result, common_rule_equal_source=two_parent_limit(combined),
                positive_sources=sum(r["two_parent"]["positive"] for r in result.values()))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2))
