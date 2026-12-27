"""Exploratory extension. Only historical outcomes before F choose these offsets."""
from joint_credit import (fit, inputs, design_choice, prepared, paths, totals, decide,
                          summarize, np, Path, argparse, json, check, G, LAGS, FEES)
from envelope import all_pairs


def representative(cuts):
    # Choose the inside midpoint of a finite interval to avoid rounding-edge dependence.
    # At the unbounded ends choose the closer of zero or the neighbouring edge.
    u = np.unique(np.concatenate(cuts)) if cuts else np.array([])
    if not len(u):
        return np.array([0.])
    m = .5*(u[:-1]+u[1:])
    m = np.where(m > u[:-1], m, u[1:])
    return np.r_[min(0., u[0]), m, max(0., np.nextafter(u[-1], np.inf))]


def search_calibration(xs, model, mode):
    prepared_panels = [prepared(x, model, mode) for x in xs]
    first = representative([-a[0][np.isfinite(a[0])] for a in prepared_panels])
    count = 0
    tests = ['pooled', 'each']
    best = {t: (None, None) for t in tests}
    passed = {t: 0 for t in tests}
    for two in first:
        cuts = []
        for origin, sign, score, _ in prepared_panels:
            for h in range(len(origin)):
                live = np.flatnonzero(origin[h] + two > 0)
                if len(live):
                    i = live[0]
                    z = score[h, i, :, int(sign[h, i] < 0)]
                    cuts.append(-z[np.isfinite(z)])
        one = representative(cuts)
        count += len(one)
        pairs = np.c_[np.full_like(one, two), one]
        values = []
        for x, a in zip(xs, prepared_panels):
            moves = paths(x, a, pairs)
            values.append(totals(x, moves).sum(1))
        results = np.array(values)
        for t, observed in [('each', results), ('pooled', results.sum(0, keepdims=True))]:
            worst = observed[:, :, :, :2].min((0, 2))
            ok = ((worst > 1.e-10).all(1) & (observed[:, :, :, 3] == 0.).all((0, 2)))
            passed[t] += int(ok.sum())
            if not ok.any():
                continue
            rank, pick = best[t]
            for ix in np.flatnonzero(ok):
                key = (worst[ix, 1], worst[ix, 0], -pairs[ix]@pairs[ix])
                if rank is None or key > rank:
                    rank, pick = key, tuple(pairs[ix])
            best[t] = (rank, pick)
    return {'cells': count, 'passing': passed, 'choices': {k: v[1] for k,v in best.items()}}


def follow(path):
    _, p, y = inputs(path)
    _, variant, reg = design_choice(p['fit'], p['B'])[0]
    model = fit(p['fit'], variant, reg)[0]
    c_dates = np.unique(p['C'].dates)
    for k in 'WXZ':
        p[k+'_C'] = p[k+'_all'].sub(c_dates)
    inputs_c = ['C','W_C','X_C','Z_C']
    observed = ['F','W_F','X_F','Z_F','A_F']
    check(max(p[k].time.max() for k in inputs_c) + 311000 < min(p[k].time.min() for k in observed))
    out = {}
    for mode in ('full', 'flip'):
        for train in (['C'],inputs_c):
            info = search_calibration([p[k] for k in train], model, mode)
            info['train'] = train
            info['replay'] = {}
            for t, choice in info['choices'].items():
                if t == 'each' and len(train) == 1:
                    continue
                tab = {}
                for k in inputs_c + observed + ['W_all','X_all','Z_all']:
                    act = decide(p[k], model, choice, mode)
                    rpt = summarize(p[k], act)
                    tab[k] = [rpt['call'], rpt['put'], *rpt['nominal'][:2], rpt['max_holes'],
                              *rpt['passes_del_012']]
                info['replay'][t] = tab
            out[mode+'_'+str(len(train))] = info
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(follow(ap.parse_args().archive), allow_nan=False, indent=2))
