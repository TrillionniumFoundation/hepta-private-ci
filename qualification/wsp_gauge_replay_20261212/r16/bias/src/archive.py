"""Historic candidate scores against necessary N+D cash and quote conditions."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json, sys, os
from certificate import (F, q, ceil, np, exp_bounds, OUT, SAMPLE, PIN, DAY, GAMMA, UNIT,
                         sha, read, save_json)
import row_bound
import ordered

PINS = {'family': '420926740d97320b01af9b02713d4919fe38481dec8a45776e65c6d3456108f4',
        'edits': '191f891d2d930ccf93c9b64fe36a3af82cea8ebb91cbda35b9f2d93f415a4352',
        'second': 'fe52f4c1dd81f7319c0173a064aed911f3b4898484afd205a97eb159fb2167c2'}
BASE = Path(os.environ.get('ARCHIVES', SAMPLE.parent))


def weights(z):
    """Integer interval enclosing each stabilized exp, even for large score spans."""
    vals = [q(t) for t in z]
    bands = []
    for x in vals:
        x -= max(vals)
        count = 1
        while x < -8:
            x /= 2
            count *= 2
        assert count <= 64
        lo, hi = exp_bounds(x)
        bands.append(((UNIT * (lo**count)).__floor__(), ceil(UNIT * (hi**count))))
    return bands


class Inequality:
    def __init__(self, x, i, sign, rights, exercise, reset):
        self.i = i
        slot = x.ix[i] % 4
        cost = q(x.cost[i]) + F(1, 10)
        ordered_h = []
        for r in rights:
            v = 0 if reset else GAMMA * q(x.V[slot, r])
            u = 0 if reset else GAMMA * q(x.V[slot, r - 1])
            h = [min(4, max(-4, sign * q(m) - cost + u)) - v for m in x.M]
            assert h[0] == h[1] and h[5] == h[6] and 2 * h[3] == h[2] + h[4]
            ordered_h.append(h if exercise else [-v for v in h])
        self.h = [max(items) for items in zip(*ordered_h)]
        self.prior = [ceil(UNIT * self.h[j]) for j in (0, 2, 4, 6)]

    def matrix(self, bands):
        v = bands[self.i]
        top = sum(h * band[int(h >= 0)] for h, band in zip(self.h, v))
        den = sum(band[int(top < 0)] for band in v)
        assert den > 0
        return np.array([ceil(UNIT * top / den), *self.prior], dtype=np.int64)


def conditions(x, use_zero=False):
    valid = np.isfinite(x.pay[x.ix]).all(axis=(1, 2))
    prior = np.zeros(x.hours, dtype=np.int64)
    wait, actions = [], []
    for i, slot in enumerate(x.ix):
        h = slot // 4
        if not use_zero and not valid[i] and prior[h] < 2:
            for s in (1, -1):
                wait.append(Inequality(x, i, s, (2,) if prior[h] == 0 else (1, 2), False, False))
        prior[h] += int(valid[i])
    if x.label == 'D':
        days = np.unique(x.days)
        assert len(days) == 3
        for day, side in ((days[0], 1), (days[2], -1)):
            subset = []
            for i in np.flatnonzero(valid & (x.t[x.ix] // DAY == day)):
                move, spread = map(q, x.pay[x.ix[i], 2])
                for s in (1, -1):
                    if move * s - spread - F(1, 2) > 0:
                        assert s == side
                        for r in ((1,) if use_zero else (1, 2)):
                            subset.append(Inequality(x, i, s, (r,), True, use_zero))
            assert len(subset) == (3 if use_zero else 6)
            actions.append(subset)
    return wait, actions


def archive(key, data):
    path = BASE / (key + '.npz')
    assert sha(path) == PINS[key]
    with np.load(path, allow_pickle=False) as f:
        assert np.array_equal(f['ix'] - 32, data['A_ix'])
        logits = f['score'][:, -len(data['A_ix']):].astype(float)
        assert logits.shape[1:] == data['A_z'].shape and np.isfinite(logits).all()
        if key == 'family':
            meta = json.loads(str(f['meta']))
            assert meta['n'] == 114 and len(logits) == 125
            assert np.array_equal(logits[113], data['A_z'])
        if key == 'edits':
            assert np.array_equal(logits[0], data['A_z'])
    return logits


def range_upper(logits, z):
    # Outward round both subtractions when computing the largest oscillation.
    delta = logits - z[None]
    hi = np.nextafter(delta, np.inf).max(axis=-1)
    lo = np.nextafter(delta, -np.inf).min(axis=-1)
    return float(np.nextafter(hi - lo, np.inf).max())


def run(generate):
    if not __debug__:
        raise RuntimeError('run without -O')
    path = OUT / 'archive_proof.json'
    expected = dict(sample=PIN, inputs=PINS, program=sha(__file__), ordered=sha(ordered.__file__),
                    row_bound=sha(row_bound.__file__))
    support = {}
    if not generate:
        proof = json.loads(path.read_text())
        assert proof['bindings'] == expected
        support = proof['support']
    assert sha(SAMPLE) == PIN
    report, slacks, count = [], [], 0
    with np.load(SAMPLE, allow_pickle=False) as f:
        n, d = [read(f, k, f) for k in 'ND']
        assert np.array_equal(f['A_z'], np.vstack([n.z, d.z]))
        family = archive('family', f)
        osc = range_upper(family, f['A_z'])
        # Cross-distance perturbation, if any, is relative to frozen latest H.
        row_cap = ordered.score(tuple(ordered.terms()), 258, 1525)
        assert osc < .01525 and row_cap < 0
        waits_n, _ = conditions(n)
        waits_d, active = conditions(d)
        _, ordered_sides = conditions(d, True)
        required = sorted({t.i for side in ordered_sides for t in side})
        for key in ('edits', 'second'):
            before = 0
            caps = []
            scores = archive(key, f)
            for index, z in enumerate(scores):
                a, b = z[:n.n], z[n.n:]
                bands = {i: weights(b[i]) for i in required}
                # Maximum of the raw support on the only two viable sides.
                high = sum(max(int(t.matrix(bands)[0]) for t in side) for side in ordered_sides)
                caps.append(high / UNIT)
                if high <= 0:
                    before += 1
                    continue
                u = {t.i: weights(a[t.i]) for t in waits_n}
                bands.update({t.i: weights(b[t.i]) for t in waits_d})
                wait = [t.matrix(u) for t in waits_n] + [t.matrix(bands) for t in waits_d]
                for number, (call, put) in enumerate(product(*active)):
                    A = np.stack([*wait, call.matrix(bands), put.matrix(bands)])
                    name = f'{key}_{index}_{number}'
                    if generate:
                        support[name] = row_bound.propose(A)
                    assert support[name] is not None
                    slacks.append(row_bound.slack(A, support[name]))
                    count += 1
            report.append(dict(archive=key, candidates=len(scores), ordered_excluded=before,
                               additional_fixed_V_excluded=len(scores) - before,
                               largest_raw_upper=max(caps), smallest_raw_upper=min(caps)))
    assert len(support) == count and min(slacks) > 0
    if generate:
        path.write_text(json.dumps(dict(bindings=expected, support=support), sort_keys=True,
                                   separators=(',', ':')) + '\n')
    result = dict(family_count=len(family), maximum_oscillation=osc,
                  combined_raw_upper=row_cap / UNIT, reference_row_extra_radius=.00258,
                  proofs=count, least_slack=float(min(slacks)), detail=report, proof_sha256=sha(path))
    print(result, flush=True)
    save_json(OUT / 'archive_summary.json', result)


if __name__ == '__main__':
    run('--generate' in sys.argv)
