"""Diagnostic continuum of offset pairs and the retained historical-side circuit."""
from fractions import Fraction
from joint_credit import (GRID, LAGS, FEES, G, check, menu, design_choice, inputs, fit, replace,
                          decide, prepared, paths, totals, summarize, json, Path, np, argparse)


def representatives(cuts):
    u = np.unique(np.concatenate(cuts))
    if not len(u):
        return np.array([0.])
    return np.r_[u[0], np.nextafter(u, np.inf)]


def all_pairs(p, m, names, mode):
    # Treat frozen numerical scores as real constants. All trade tests are strict.
    panels = [p[k] for k in names]
    prep = [prepared(x, m, mode) for x in panels]
    first = representatives([-a[0][np.isfinite(a[0])] for a in prep])
    count = 0
    accepted = np.zeros(len(names), int)
    gaps = np.zeros(len(names), int)
    witnesses = []
    for two in first:
        cuts = []
        for orig, sign, score, _ in prep:
            for h in range(len(orig)):
                selected = np.flatnonzero(orig[h] > -two)
                if len(selected):
                    i = selected[0]
                    row = score[h, i, :, int(sign[h, i] < 0)]
                    cuts.append(-row[np.isfinite(row)])
        one = representatives(cuts if cuts else [np.empty(0)])
        count += len(one)
        for j, (x, a) in enumerate(zip(panels, prep)):
            if not len(one):
                break
            # Keep rows already eligible on all previous panels.
            pairs = np.c_[np.full_like(one, two), one]
            moves = paths(x, a, pairs)
            q = totals(x, moves).sum(1)
            priced = (q[:, :, 3] == 0).all(1)
            margin = q[:, :, :2].min((1, 2))
            passed = priced & (margin > 0.)
            gaps[j] += int((passed & (margin <= 1.e-10)).sum())
            one = one[passed]
            accepted[j] += len(one)
            if j+1 == len(names) and len(one):
                witnesses.append(float(margin[passed].max()))
    check(not gaps.any())
    return dict(panels=names, mode=mode, first_cells=len(first), cells=count,
                prefix_survivors=accepted.tolist(), tiny_positive=gaps.tolist(),
                best_joint_minimum_last=max(witnesses, default=None))


def circuit(p, m, pair):
    # Prove the sign of the coefficient of the only remaining odd variable.
    check(m.variant == 'drop_price' and m.side.shape[0] == 12)
    col = -m.side[:, len(GRID)-1]
    # sqrt(18) > 4.24264, also below the binary64 evaluation.
    radius = 4*sum(abs(Fraction(t)) for t in col[1:]) / Fraction('4.24264')
    floor = Fraction(col[0])-radius
    check(floor > Fraction(719, 10**6))
    counts = {}
    for key, x in p.items():
        if key.endswith('_F') and key != 'A_F':
            continue
        a, first, v, side = prepared(x, m, 'flip')
        proxy = np.zeros(a.size, dtype=np.int8)
        proxy[x.idx] = 2*(x.code%2)-1
        proxy = proxy.reshape(a.shape)
        check(np.array_equal(first, proxy))
        replay = paths(x, (a, first, v, side), [pair])[0]
        second_proxy = np.broadcast_to(proxy[:,None,:,None,None], side.shape)
        forced = paths(x, (a, proxy, v, second_proxy), [pair])[0]
        no_credit = decide(x, replace(m, side=-m.side), pair, 'no_feedback')
        counts[key] = dict(inputs=len(x.idx), mismatched_second_side=int((replay != forced).sum()),
                           decisions_changed_if_feedback_off=int((no_credit != replay).sum()),
                           calls_all_scenarios=int((replay == 1).sum()), puts_all_scenarios=int((replay == -1).sum()))
    return {'uniform_sign_lower': float(floor), 'counts': counts}


def evaluate(path):
    _, p, _ = inputs(path)
    _, form, reg = design_choice(p['fit'], p['B'])[0]
    m = fit(p['fit'], form, reg)[0]
    selected = menu(p['C'], m, 'flip')[0]
    return {'collapsed_direction': circuit(p, m, selected),
            'continuum': [all_pairs(p, m, names, mode) for names, mode in [
                (['W_F'], 'full'), (['W_F'], 'flip'), (['A_F'], 'flip'),
                (['W_F','A_F'], 'flip'), (['W_F','X_F','Z_F','F','C'], 'flip')]]}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(evaluate(ap.parse_args().archive), indent=2, allow_nan=False))
