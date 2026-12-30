"""Certified lower bounds for effective PRICE row norm with free affine calibration.

No class-specific intercept is allowed in this test. The proof assumes the
measured frozen hidden-distance envelope and unchanged pre-existing rounding
residuals. Each slot is relaxed to use its own perturbation within the norm cap.
"""
from certificate import (SAMPLE, PIN, F, q, exp_bounds, ceil, UNIT, DAY, obligations, obligation,
                         read, np, sha, OUT, save_json, product, Path, sys, json)
import certificate, os

CROSS = Path(os.environ.get('CROSS', Path(__file__).resolve().parents[2] / 'device' / 'cross.npz'))
CROSS_PIN = 'a9e0e98853226b1e5a92dd4754c31343e8d7780302c24f285f9f4b48ddef843d'
RATIO = 10**11
STEP = 100000


def panels():
    assert sha(SAMPLE) == PIN and sha(CROSS) == CROSS_PIN
    with np.load(CROSS, allow_pickle=False) as f:
        distances = dict(zip(f['A_ts'].tolist(), f['A_d'], strict=True))
        assert len(distances) == len(f['A_ts']) == 399
    with np.load(SAMPLE, allow_pickle=False) as f:
        ts = f['A_t'][f['A_ix']]
        anchors = dict(zip(ts, ts - f['A_age'], strict=True))
        for k in ('N', 'D'):
            x = read(f, k, f)
            assert np.array_equal(x.t[x.ix], ts[np.isin(ts, x.t)])
            x.distance = np.stack([distances[anchors[t]] for t in x.t[x.ix]])
            assert x.distance.shape == (x.n, 6) and x.distance.min() > 0
            yield x


class Constraint:
    def __init__(self, x, i, sign, exercise, rights):
        self.distance = x.distance[i]
        self.forward = sign * (1 if exercise else -1) > 0
        z = [q(v) for v in x.z[i]]
        self.active = obligation(x, i, sign, exercise, rights)
        self.prior = self.active[1:, z.index(max(z))]
        bounds = [exp_bounds(a - max(z)) for a in z]
        low = [(v * UNIT).__floor__() for v, _ in bounds]
        high = [ceil(v * UNIT) for _, v in bounds]
        self.total = [[int(v) for v in seq] for seq in (self.active[0], low, high)]

    def coefficient(self, step):
        raw, low, high = self.total
        best = -8 * UNIT
        for j, diameter in enumerate(self.distance, start=1):
            # The stored diameter is the upper-rounded maximum Euclidean
            # distance crossing this cut. Add one more micro-unit for padding.
            radius = F(step * (int(diameter) + 1), STEP * 10**6)
            factor = ceil(RATIO / exp_bounds(-radius)[0])
            cap = [factor if (k >= j) == self.forward else RATIO for k in range(7)]
            top = sum(a * b for a, b in zip(cap, raw))
            den = sum(a * b for a, b in zip(cap, low if top >= 0 else high))
            best = max(best, ceil(F(UNIT * top, den)))
        return np.array([best, *self.prior], dtype=np.int64)


def terms():
    waiting, choices = [], []
    for x in panels():
        valid = np.isfinite(x.pay[x.ix]).all(axis=(1, 2))
        prev = np.zeros(x.hours, dtype=int)
        for i, slot in enumerate(x.ix):
            h = slot // 4
            if valid[i]:
                prev[h] += 1
            elif prev[h] < 2:
                for side in (1, -1):
                    waiting.append(Constraint(x, i, side, False, (2,) if prev[h] == 0 else (1, 2)))
        if x.label != 'D':
            continue
        days = np.unique(x.days)
        assert len(days) == 3
        for day, direction in ((days[0], 1), (days[-1], -1)):
            possible = []
            for i in np.flatnonzero(valid & (x.t[x.ix] // DAY == day)):
                move, spread = map(q, x.pay[x.ix[i], 2])
                for s in (1, -1):
                    if s * move - spread - F(1, 2) > 0:
                        assert s == direction
                        for r in (1, 2):
                            possible.append(Constraint(x, i, s, True, (r,)))
            assert len(possible) == 6
            choices.append(possible)
    assert len(choices) == 2
    return waiting, choices


def matrices(data, step):
    wait, choices = data
    A = [row.coefficient(step) for row in wait]
    B, C = [[r.coefficient(step) for r in subset] for subset in choices]
    for b, c in product(B, C):
        yield np.stack([*A, b, c])


def slack(upper, terms):
    total = np.zeros(5, dtype=object)
    mass = 0
    for i, weight in terms:
        assert type(i) is int and type(weight) is int and 0 <= i < len(upper) and weight > 0
        total += weight * upper[i].astype(object)
        mass += weight
    worst = max(total)
    assert type(worst) is int and mass > 0
    return F(-worst, mass * UNIT)


def propose(upper):
    from scipy.optimize import linprog
    n = len(upper)
    res = linprog(np.r_[np.zeros(n), 1.], A_ub=np.c_[upper.T / UNIT, -np.ones(5)], b_ub=np.zeros(5),
                  A_eq=np.r_[np.ones(n), 0.][None], b_eq=[1.], bounds=[(0., None)] * n + [(None, None)],
                  method='highs', options={'primal_feasibility_tolerance': 1.e-9,
                                           'dual_feasibility_tolerance': 1.e-9})
    assert res.success
    weights = np.rint(res.x[:-1] * 10**12).astype(np.int64)
    proposal = [[int(i), int(weights[i])] for i in np.flatnonzero(weights > 0)]
    return proposal if slack(upper, proposal) > 0 else None


def verify(path):
    assert __debug__
    proof = json.loads(path.read_text())
    assert proof['sample'] == PIN and proof['cross'] == CROSS_PIN
    assert proof['source'] == sha(__file__) and proof['certificate'] == sha(certificate.__file__)
    step = proof['step']
    assert type(step) is int and 0 < step < STEP
    margins = [slack(A, w) for A, w in zip(matrices(terms(), step), proof['support'], strict=True)]
    assert len(margins) == 36 and min(margins) > 0
    result = dict(cases=len(margins), excluded_norm=step / STEP, least_slack=float(min(margins)),
                  proof_sha256=sha(path), distance_sha256=CROSS_PIN)
    save_json(OUT / 'row_summary.json', result)
    print(result, flush=True)


def generate(path):
    data = terms()
    low, high, saved = 0, STEP // 10, None
    while high > low + 1:
        t = (low + high) // 2
        supports = []
        for A in matrices(data, t):
            trial = propose(A)
            if trial is None:
                break
            supports.append(trial)
        if len(supports) == 36:
            low, saved = t, supports
        else:
            high = t
        print('norm audit', t / STEP, 'covered', len(supports), flush=True)
    assert low and saved is not None
    save_json(path, dict(sample=PIN, cross=CROSS_PIN, source=sha(__file__),
                         certificate=sha(certificate.__file__), step=low, support=saved))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    path = OUT / 'row_proof.json'
    if '--generate' in sys.argv:
        generate(path)
    verify(path)
