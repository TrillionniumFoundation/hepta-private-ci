"""All positive real roots, including isolated equality cases, for one score tilt."""
from replay import np, TOL, sha, save_json, save_csv, PIN, HERE, OUT, SAMPLE, REGIMES, read, calibration
from itertools import combinations
from pathlib import Path
import sys

DT = np.longdouble
TINY = DT('1e-10')


def directions():
    for i in range(7):
        yield 'single', i, -1
    for i, j in combinations(range(7), 2):
        yield 'opposed', i, j


def tilt(i, j):
    d = np.eye(7)[i]
    if j >= 0:
        d[j] -= 1.
    return d


def coefficients(terms, i, j):
    # Multiply by exp(t) for the opposed case. This positive factor does
    # not modify the sign. Singles need only a linear polynomial.
    tail = terms[..., [k for k in range(7) if k not in (i, j)]].sum(axis=-1)
    if j < 0:
        return np.zeros_like(tail), terms[..., i], tail
    return terms[..., i], tail, terms[..., j]


def positive(A, B, C):
    """Roots padded by +inf. Include a positive double root twice (even parity)."""
    A, B, C = [np.asarray(x, dtype=DT) for x in (A, B, C)]
    r = np.full((*A.shape, 2), np.inf, dtype=DT)
    linear = (A == 0.) & (B != 0.)
    r[..., 0][linear] = -C[linear] / B[linear]
    discr = B * B - 4 * A * C
    scale = B * B + np.abs(4 * A * C)
    if np.any((A != 0.) & (scale > 0.) & (discr != 0.)
              & (abs(discr) < 128 * np.finfo(DT).eps * scale)):
        raise ArithmeticError('discriminant requires higher precision')
    quad = (A != 0.) & (discr >= 0.)
    q = -.5 * (B[quad] + np.copysign(np.sqrt(discr[quad]), B[quad]))
    p = np.zeros_like(q)
    np.divide(C[quad], q, out=p, where=q != 0.)
    r[..., 0][quad] = q / A[quad]
    r[..., 1][quad] = p
    repeated = quad & (discr == 0.)
    r[..., 1][repeated] = r[..., 0][repeated]
    r[r <= 0.] = np.inf
    r.sort(axis=-1)
    assert not np.any(np.isnan(r))
    for root in (r[..., 0], r[..., 1]):
        ok = np.isfinite(root)
        x = root[ok]
        values = np.stack([A[ok] * x**2, B[ok] * x, C[ok]], axis=0)
        assert np.all(np.abs(values.sum(0)) <= 128 * np.finfo(DT).eps * np.abs(values).sum(0))
    return r


class Arrangement:
    def __init__(self, A, B, C):
        self.coef = A, B, C
        self.initial = np.where(C != 0., C, np.where(B != 0., B, A)) > 0.
        roots = positive(A, B, C)
        finite = roots[np.isfinite(roots)]
        self.values = np.unique(finite)
        self.points = np.log(self.values)
        self.count = len(self.points)
        self.multiplicity = len(finite)
        k = np.searchsorted(self.values, roots)
        self.first = 2 * k[..., 0] + 1
        self.second = 2 * k[..., 1] + 1
        self.left = np.r_[-np.inf, self.points].astype(DT)
        self.right = np.r_[self.points, np.inf].astype(DT)
        self.doses = np.zeros(self.count + 1, dtype=DT)
        if self.count > 0:
            self.doses[1:-1] = (self.left[1:-1] + self.right[1:-1]) / 2
            self.doses[0] = self.right[0] - 1.
            self.doses[-1] = self.left[-1] + 1.
            self.doses[(self.left < -TINY) & (self.right > TINY)] = 0.
        self.stable = (self.right - self.left) > TINY

    def cells(self, ids):
        pos = ids[:, None, None, None]
        sign = self.initial ^ (pos > self.first) ^ (pos > self.second)
        sign &= (pos != self.first) & (pos != self.second)
        assert not np.any(sign[..., 0] & sign[..., 1])
        return sign[..., 0].astype(np.int8) + 2 * sign[..., 1].astype(np.int8)


def ranking(cash, lower, missing, counts):
    """Worst fee suffices for absolute positivity by pathwise monotonicity."""
    ok = (cash > TOL) & (lower > TOL) & (missing == 0)
    nmiss = missing.max(axis=1)
    both = counts.min(axis=1) > 0
    active = counts.sum(axis=1) > 0
    margin = np.minimum(cash, lower).min(axis=1)
    return np.stack([nmiss == 0, -nmiss, both, ok.sum(1), active, margin], axis=1)


def select_one(panel, ab, terms, family, i, j):
    plus = tilt(i, j)
    arr = Arrangement(*coefficients(terms, i, j))
    summary = dict(family=family, i=i, j=j, positive_roots=arr.multiplicity,
                   distinct=arr.count, open_cells=arr.count + 1,
                   narrow=int((~arr.stable).sum()), complete=0, complete_both=0,
                   positive_all=0, positive_all_both=0, tie_positive=0, tie_positive_both=0)
    chosen = None
    for j0 in range(0, 2 * arr.count + 1, 192):
        ids = np.arange(j0, min(j0 + 192, 2 * arr.count + 1))
        path = panel.paths(arr.cells(ids))
        c, u, m, a, _ = panel.metrics(path, .5)
        rank = ranking(c, u, m, a)
        regular = ids % 2 == 0
        complete = rank[:, 0] > 0
        both = rank[:, 2] > 0
        absolute = rank[:, 3] == 3
        for k, condition in (('complete', regular & complete),
                             ('complete_both', regular & complete & both),
                             ('positive_all', regular & absolute),
                             ('positive_all_both', regular & absolute & both),
                             ('tie_positive', ~regular & absolute),
                             ('tie_positive_both', ~regular & absolute & both)):
            summary[k] += int(condition.sum())
        eligible = np.flatnonzero(regular & arr.stable[ids // 2])
        if not len(eligible):
            continue
        # Scores compare lexicographically. Magnitude is only a tie-breaker.
        k = max(eligible, key=lambda x: (*rank[x], -abs(arr.doses[ids[x] // 2])))
        cell = int(ids[k] // 2)
        dose = float(arr.doses[cell])
        merit = tuple(float(t) for t in rank[k]) + (-abs(dose),)
        if chosen is None or merit > chosen[0]:
            lo, hi = arr.left[cell], arr.right[cell]
            chosen = (merit, dict(family=family, i=i, j=j, t=dose, delta=(plus * dose).tolist(),
                                left=None if not np.isfinite(lo) else float(lo),
                                right=None if not np.isfinite(hi) else float(hi),
                                rank=list(merit), calls=int(a[k, 0]), puts=int(a[k, 1])), path[k].copy())
    assert chosen is not None
    actual = panel.direct(*ab, np.asarray(chosen[1]['delta']))
    if not np.array_equal(actual, chosen[2]):
        raise ArithmeticError('selected floating-point replay disagrees with polynomial cell')
    return summary, chosen[1]


def programs():
    return {name: sha(HERE / name) for name in
            ('roots.py', 'replay.py', 'audit.py', 'protocol.md', 'shared.py')}


def train():
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / 'sealed.json'
    if dest.exists():
        raise FileExistsError(dest)
    assert sha(SAMPLE) == PIN
    rows, policy, per_direction = [], [], []
    with np.load(SAMPLE, allow_pickle=False) as data:
        panel = read(data, 'T', data)
        for regime in REGIMES:
            ab = calibration(data, regime)
            terms = panel.coefficients(*ab)
            policy.append(dict(regime=regime, family='zero', i=-1, j=-1, t=0., delta=[0.]*7))
            for family, i, j in directions():
                row, chosen = select_one(panel, ab, terms, family, i, j)
                rows.append(dict(regime=regime, **row))
                per_direction.append(dict(regime=regime, **chosen))
            for family in ('single', 'opposed'):
                opts = [v for v in per_direction if v['regime'] == regime and v['family'] == family]
                winner = max(opts, key=lambda v: v['rank'])
                policy.append(winner)
                print('T', regime, family, winner['i'], winner['j'], winner['t'], winner['rank'], flush=True)
    save_csv(OUT / 'all_roots.csv', rows)
    save_json(OUT / 'direction_picks.json', per_direction)
    save_json(dest, {'historical_sha256': PIN, 'sources': programs(), 'policies': policy,
                     'directions_sha256': sha(OUT / 'direction_picks.json'),
                     'root_table_sha256': sha(OUT / 'all_roots.csv')})
    print('sealed.json', sha(dest), flush=True)


if __name__ == '__main__':
    train()
