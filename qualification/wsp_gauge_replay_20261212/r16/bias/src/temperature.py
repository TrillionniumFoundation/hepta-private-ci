"""Post-hoc effective-row scaling, independently selected on T.

A shared PRICE row multiplied by t implements softmax(t z) in real arithmetic
because its intercept is common. The archived z values include the original
forward rounding; this script does not claim byte-level equivalence of a new run.
"""
from replay import (np, sha, SAMPLE, PIN, OUT, REGIMES, HISTORY, save_csv, save_json,
                    read, calibration, scenarios, HERE)
from roots import ranking
from scipy.optimize import brentq
import sys, json

TOL = 1.e-10
ALGS = ('positive', 'inverted')


def _roots(b, c):
    """Finite positive roots via zeros of derivative of exp(-b_max t) f(t)."""
    if len(c) <= 1 or np.all(c > 0.) or np.all(c < 0.):
        return []
    b = b - b[-1]
    c = c / np.abs(c).max()
    # Distinct sorted exponents, nonzero coefficients. No overflow on [0,inf).
    critical = _roots(b[:-1], b[:-1] * c[:-1])
    def function(x):
        return float(c @ np.exp(b * x))
    left = 0.
    prev = function(left)
    roots = []
    for right in (*critical, np.inf):
        after = function(right) if np.isfinite(right) else float(c[-1])
        if right != np.inf and abs(after) < 1.e-14:
            # A near-tangent root has no certified sign at binary64 precision.
            # Refuse to call this a complete numerical sweep in that case.
            raise ArithmeticError('near-multiple root')
        if prev * after < 0.:
            stop = right
            if np.isinf(stop):
                stop = max(1., 2. * left)
                while function(stop) * after <= 0.:
                    stop *= 2.
                    if stop > 1.e16:
                        raise ArithmeticError('tail not bracketed')
            roots.append(brentq(function, left, stop, xtol=1.e-13, rtol=1.e-14))
        left, prev = right, after
    return roots


def roots(b, c):
    unique, index = np.unique(b, return_inverse=True)
    coef = np.bincount(index.ravel(), weights=c, minlength=len(unique))
    live = coef != 0.
    if not live.any() or abs(coef.sum()) < 1.e-13:
        raise ArithmeticError('ambiguous or identically zero boundary at origin')
    return _roots(unique[live], coef[live])


def search(x, ab, side):
    alpha, beta = ab
    coeff = x.H * alpha + (x.H @ beta)[..., None]
    points = {}
    for i in range(x.n):
        for r in range(2):
            for s in range(2):
                for root in roots(x.z[i] * side, coeff[i, r, s]):
                    points.setdefault(root, []).append((i, r, s))
    borders = np.asarray(sorted(points))
    left = np.r_[0., borders]
    right = np.r_[borders, np.inf]
    reps = left + 1.
    reps[:-1] = (left[:-1] + right[:-1]) * .5
    if side > 0:
        reps[(left < 1. - TOL) & (right > 1. + TOL)] = 1.
    args = np.empty(2 * len(borders) + 1)
    args[::2], args[1::2] = reps, borders
    nactive, absolute, rootpass, bothpass, tiny, narrowest = 0, 0, 0, 0, 0, np.inf
    choice = None
    for start in range(0, len(args), 64):
        ids = np.arange(start, min(len(args), start + 64))
        z = x.z * side
        probs = np.exp(args[ids, None, None] * (z - z.max(1, keepdims=True)))
        probs /= probs.sum(2, keepdims=True)
        edges = np.einsum('bnk,nrsk->bnrs', alpha * probs + beta, x.H)
        for pos, index in enumerate(ids):
            if index % 2:
                for i, r, s in points[args[index]]:
                    assert abs(edges[pos, i, r, s]) < 1.e-9
                    edges[pos, i, r, s] = 0.
        decision = np.concatenate((np.zeros((*edges.shape[:-1], 1)), edges), axis=-1).argmax(-1)
        paths = x.paths(decision)
        c, u, missing, a, _ = x.metrics(paths, .5)
        score = ranking(c, u, missing, a)
        for pos, index in enumerate(ids):
            passed = int(score[pos, 3] == 3)
            if index % 2:
                rootpass += passed
                continue
            absolute += passed
            bothpass += passed * int(score[pos, 2] > 0)
            nactive += int(score[pos, 4] > 0)
            cell = index // 2
            margin = float(np.min(np.abs(edges[pos])))
            narrowest = min(margin, narrowest)
            if right[cell] - left[cell] <= TOL or margin <= 1.e-12:
                tiny += 1
                continue
            scale = float(side * args[index])
            merit = tuple(float(v) for v in score[pos]) + (-abs(scale - 1.),)
            if choice is None or merit > choice[0]:
                choice = merit, dict(scale=scale, min_advantage_abs=margin,
                                     scale_low=float(left[cell]),
                                     scale_high=float(right[cell]) if np.isfinite(right[cell]) else None,
                                     rank=list(merit)), paths[pos].copy()
    assert choice is not None
    direct = x.direct(*ab, x.z * (choice[1]['scale'] - 1.))
    assert np.array_equal(direct, choice[2])
    return choice[1], dict(unique_roots=len(borders), open_cells=len(reps), active=nactive,
                           absolute=absolute, absolute_both=bothpass, tie_absolute=rootpass,
                           narrow=tiny, smallest_margin=float(narrowest))


def bindings():
    return {name: sha(HERE / name) for name in
            ('temperature.py', 'temperature_protocol.md', 'roots.py', 'replay.py', 'audit.py')}


def select():
    path = OUT / 'scale_sealed.json'
    if path.exists():
        raise FileExistsError(path)
    choices, counts = [], []
    assert sha(SAMPLE) == PIN
    with np.load(SAMPLE, allow_pickle=False) as data:
        x = read(data, 'T', data)
        for regime in REGIMES:
            for family, side in zip(ALGS, (1, -1)):
                p, stats = search(x, calibration(data, regime), side)
                print('T', regime, family, p['scale'], stats, flush=True)
                choices.append(dict(regime=regime, family=family, **p))
                counts.append(dict(regime=regime, family=family, **stats))
            choices.append(dict(regime=regime, family='zero_row', scale=0.))
    save_csv(OUT / 'scale_roots.csv', counts)
    save_json(path, dict(programs=bindings(), sample=PIN, choices=choices))
    print('seal', sha(path), flush=True)


def evaluate():
    assert sha(SAMPLE) == PIN
    plan = json.loads((OUT / 'scale_sealed.json').read_text())
    assert plan['sample'] == PIN and plan['programs'] == bindings()
    rows, grouped = [], []
    with np.load(SAMPLE, allow_pickle=False) as data:
        for key in 'T' + HISTORY:
            x = read(data, key, data)
            selections = [dict(**p, delta=x.z * (p['scale'] - 1.)) for p in plan['choices']]
            rows += list(scenarios(x, data, selections))
    for label, panels in [('T', 'T'), ('history', HISTORY)]:
        for p in plan['choices']:
            sub = [r for r in rows if r['panel'] in panels and r['family'] == p['family']
                   and r['regime'] == p['regime']]
            assert len(sub) == len(panels) * 12
            grouped.append(dict(panel=label, regime=p['regime'], family=p['family'], scale=p['scale'],
                calls=sum(r['calls'] for r in sub) // 12, puts=sum(r['puts'] for r in sub) // 12,
                max_missing=max(r['missing'] for r in sub), passed=sum(r['absolute'] for r in sub),
                strict=sum(r['strict'] for r in sub), cash=min(r['cash_worst'] for r in sub),
                ndu=min(r['ndu_worst'] for r in sub)))
    save_csv(OUT / 'scale_scenarios.csv', rows)
    save_csv(OUT / 'scale_summary.csv', grouped)


if __name__ == '__main__':
    {'select': select, 'evaluate': evaluate}[sys.argv[1]]()
