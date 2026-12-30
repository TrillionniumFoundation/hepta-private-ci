"""Independently verify an impossibility certificate with exact arithmetic.

No LP solver is imported. Score and payoff data in the pinned file are
interpreted as exact binary64 values, settlement/decision fees as rationals.
No held-out data outside the six historical audit panels enter this test.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import json, sys
from pathlib import Path
from replay import read, np, sha, SAMPLE, PIN, HISTORY, OUT, DAY, save_json

UNIT = 10**13
GAMMA = F(15, 16)
AXES = np.asarray([[int(i == j) for j in range(5)] for i in range(5)], dtype=object)
ROOTS = (AXES[[0, 1, 2, 3]], AXES[[0, 1, 3, 4]])


def q(value):
    return F(float(value))


def ceil(x):
    return -((-x.numerator) // x.denominator)


@lru_cache(maxsize=None)
def exp_bounds(x):
    """Rational enclosure for exp(x), using monotone alternating remainders."""
    assert -8 <= x <= 0
    # |x/16| <= 1/2. Odd and even partial sums bracket exp(x/16).
    t = s = F(1)
    for j in range(1, 20):
        t *= x / (16 * j)
        s += t
    lo, hi = s, s + t * x / (16 * 20)
    # Round the enclosure outwards before the power to bound integer size.
    scale = 10**22
    low = F((lo * scale).__floor__(), scale)**16
    high = F(ceil(hi * scale), scale)**16
    assert 0 < low <= high and high - low < F(1, 10**18)
    return low, high


def obligation(x, i, action, exercise, rights):
    # For unknown actual rights use the larger oriented coefficient per column
    # (an outer relaxation). WAIT requires the action advantage to be <= 0.
    sign = 1 if exercise else -1
    j = x.ix[i] % 4
    cost = q(x.cost[i]) + F(1, 10)
    assert action in (-1, 1) and 0 < cost < 1
    scores = [q(a) for a in x.z[i]]
    weights = [exp_bounds(z - max(scores)) for z in scores]
    by_right = []
    for r in rights:
        before = GAMMA * q(x.V[j, r])
        after = GAMMA * q(x.V[j, r - 1])
        raw = [min(4, max(-4, action * q(m) - cost + after)) - before for m in x.M]
        # Seven intercepts reduce to a common trapezoid for every direction,
        # slot, and continuation constraint. Its axes are (-4,0), (-2,1),
        # (2,1), (4,0) in signed exposure and interior (unclipped) mass.
        assert raw[0] == raw[1] and raw[5] == raw[6] and 2 * raw[3] == raw[2] + raw[4]
        assert raw[0] == -4 * action - before and raw[6] == 4 * action - before
        assert raw[2] == -2 * action - cost + after - before
        assert raw[4] == 2 * action - cost + after - before
        by_right.append([raw] + [[raw[k]] * 7 for k in (0, 2, 4, 6)])
    out = np.empty((5, 7), dtype=np.int64)
    for vertex, k in product(range(5), range(7)):
        v = max(sign * mat[vertex][k] for mat in by_right)
        upper = v * weights[k][int(v >= 0)]
        out[vertex, k] = ceil(UNIT * upper)
        assert abs(out[vertex, k]) <= 8 * UNIT
    return out


def obligations():
    if sha(SAMPLE) != PIN:
        raise ValueError('historical sample mismatch')
    with np.load(SAMPLE, allow_pickle=False) as source:
        panels = {k: read(source, k, source) for k in HISTORY}
    waiting = []
    for x in panels.values():
        valid = np.isfinite(x.pay[x.ix]).all(axis=(1, 2))
        # A slot without an observation never exercises. A slot with an
        # unquoted execution cannot exercise under the complete-quote test.
        # If fewer than two earlier valid slots exist, at least one right
        # remains, so that a missing execution slot MUST choose WAIT.
        previous = np.zeros(x.hours, dtype=np.int64)
        for i, j in enumerate(x.ix):
            h = j // 4
            if valid[i]:
                previous[h] += 1
            elif previous[h] < 2:
                remaining = (2,) if previous[h] == 0 else (1, 2)
                for action in (1, -1):
                    waiting.append(obligation(x, i, action, False, remaining))
    x = panels['D']
    days = np.unique(x.days)
    assert len(days) == 3
    valid = np.isfinite(x.pay[x.ix]).all(axis=(1, 2))
    spikes = []
    # With two of three days deleted, each individual day must have strictly
    # positive cash, in particular at lag 1000 and settlement fee 1/2.
    for day, required in ((days[0], 1), (days[-1], -1)):
        choices = []
        for i in np.flatnonzero(valid & (x.t[x.ix] // DAY == day)):
            move, spread = map(q, x.pay[x.ix[i], 2])
            for s in (1, -1):
                if s * move - spread - F(1, 2) > 0:
                    assert s == required
                    choices.append(obligation(x, i, s, True, (1, 2)))
        assert len(choices) == 3
        spikes.append(choices)
    for call, put in product(*spikes):
        yield np.stack([*waiting, call, put])


def split(vertices, i, j):
    # Each row is a barycentric point, with a common denominator equal to
    # its row sum. The children bisect edge ij at its exact midpoint.
    assert 0 <= i < j < 4
    for end in (i, j):
        child = 2 * vertices
        child[end] = vertices[i] + vertices[j]
        yield child


def check_leaf(upper, vertices, terms):
    """Return a rational upper bound on the normalized dual margin."""
    assert 1 <= len(terms) <= len(upper)
    support = set()
    weight = 0
    total = np.zeros((5, 7), dtype=object)
    for idx, multiplier in terms:
        assert type(idx) is int and type(multiplier) is int
        assert 0 <= idx < len(upper) and multiplier > 0 and idx not in support
        support.add(idx)
        weight += multiplier
        total += multiplier * upper[idx].astype(object)
    margins = vertices @ total
    worst = max(margins.ravel())
    assert type(worst) is int and worst < 0
    return F(worst, weight * UNIT * sum(vertices[0]))


def verify(path):
    if not __debug__:
        raise RuntimeError('run without -O')
    doc = json.loads(Path(path).read_text())
    assert doc['sample'] == PIN and doc['verifier'] == sha(__file__)
    assert doc['unit'] == UNIT and len(doc['cases']) == 9
    stats = []
    for k, (pair, upper) in enumerate(zip(doc['cases'], obligations(), strict=True)):
        assert len(pair) == 2 and upper.shape[1:] == (5, 7)
        margins = []
        heights = []
        sizes = []
        def walk(node, vertices, level):
            assert level <= 64
            if 'leaf' in node:
                assert set(node) == {'leaf'}
                margins.append(check_leaf(upper, vertices, node['leaf']))
                heights.append(level)
                sizes.append(len(node['leaf']))
            else:
                assert set(node) == {'edge', 'children'} and len(node['children']) == 2
                for record, v in zip(node['children'], split(vertices, *node['edge']), strict=True):
                    walk(record, v, level + 1)
        for tree, vertices in zip(pair, ROOTS, strict=True):
            walk(tree, vertices, 0)
        stats.append(dict(pair=k, constraints=len(upper), leaves=len(margins), max_depth=max(heights),
                          max_support=max(sizes), least_slack=float(-max(margins)),
                          rational_least_slack=str(-max(margins))))
    return dict(paths=len(stats), decisions_excluded=True, proof_sha256=sha(path), sample=PIN,
                max_depth=max(r['max_depth'] for r in stats), leaves=sum(r['leaves'] for r in stats),
                least_slack=min(r['least_slack'] for r in stats), detail=stats)


if __name__ == '__main__':
    report = verify(sys.argv[1] if len(sys.argv) > 1 else OUT / 'certificate.json')
    save_json(OUT / 'certificate_summary.json', report)
    print({k: v for k, v in report.items() if k != 'detail'})
