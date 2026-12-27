"""Single research-head coordinate, exact action boundaries, paired stress."""
import argparse
import json
from pathlib import Path
from paired_cuts import F, np, heads, panel, read, require, simulate, rational_dot, evaluate


def find_boundaries(data, base, full):
    e, o, ix, cost, days, _ = data
    positions = {v: i for i, v in enumerate(ix)}

    def affine(i, key, r=0):
        f = o if key.endswith('_diff') or key == 'odd' else e
        return rational_dot(f[i], full[key+'_1'][:, r]) + F(full[key+'_0'][r])

    def project(i):
        j = ix[i] % 4
        gate = min(F(.999), max(F(.001), affine(i, 'gate')))
        if gate < F(.90):
            return None
        h = min(F(0), max(F(-8), affine(i, f'{j}_hole', 1)))
        direction = affine(i, 'odd') + affine(i, f'{j}_diff', 1)
        name = f'{j}_mean_1'
        initial = rational_dot(e[i], base[name][:, 1]) + F(base[f'{j}_mean_0'][1])
        common = affine(i, 'even') - F(cost[i]) - F(.1) + initial
        b = gate*(common + abs(direction)) + (1-gate)*h
        d = [gate*F(x)*(F(v)-F(u)) for x, u, v in
             zip(e[i], base[name][:, 1], full[name][:, 1], strict=True)]
        return b, d

    # Only the third slot with both rights intact can read this coefficient.
    name = '2_mean_1'
    require(np.flatnonzero(base[name][:, 1] != full[name][:, 1]).tolist() == [5])
    require(np.array_equal(base['3_mean_1'], full['3_mean_1']))
    cuts = []
    for i in np.flatnonzero(ix % 4 == 2):
        result = project(i)
        if result is None:
            continue
        b, d = result
        if (b > 0) == (b + d[5] > 0):
            continue
        require(b > 0 > b + d[5])
        hour = int(ix[i] // 4)
        for j in (0, 1):
            if 4*hour+j not in positions:
                continue
            prev = project(positions[4*hour+j])
            # With two rights neither earlier slot can trade, even if every
            # coordinate in its own common-Q edit interpolates independently.
            if prev is not None:
                origin, slopes = prev
                require(origin + sum(max(F(0), s) for s in slopes) < 0)
        cuts.append((-b / d[5], hour))
    return cuts


def stress(data, tape):
    pnl = data[-1].reshape(-1, 4, 3, 2)
    g, c = pnl[..., 0], pnl[..., 1]
    f = np.array([0., .1, .25, .5])
    a = tape[:, :, :, None, None]
    cash = np.where(a != 0, a*g[..., None] - c[..., None] - f, 0.)
    u = 0.
    for j in (3, 2, 1, 0):
        u = np.nan_to_num((cash[:, :, j] + .9375*u).clip(-4, 4), nan=-4.)
    return cash.sum(2), u


def audit(root):
    db, base, edits, instant, _ = read(root)
    full = heads(base, edits, instant, 'T_gate')[0][247]

    def model(scale):
        if scale == 1.:
            return full
        w = full.copy()
        w['2_mean_1'] = full['2_mean_1'].copy()
        b = base['2_mean_1'][5, 1]
        w['2_mean_1'][5, 1] = b + scale * (full['2_mean_1'][5, 1] - b)
        return w

    data = {k: panel(db, base, k) for k in 'TNDYWXZ'}
    cuts = sorted((point, k, hour) for k, x in data.items()
                  for point, hour in find_boundaries(x, base, full))
    points = [F(0)] + [c[0] for c in cuts] + [F(1)]
    require(all(x < y for x, y in zip(points, points[1:])))
    probes = [model(float((a+b)/2)) for a, b in zip(points, points[1:])]
    starts = dict(T=np.zeros((len(probes), 2, 3, 4)), later=np.zeros((len(probes), 2, 3, 4)))
    for k, x in data.items():
        a = simulate(x, [model(0.), *probes, model(1.)])
        require(np.array_equal(a[0], a[1]) and np.array_equal(a[-2], a[-1]))
        a = a[1:-1]
        cash, u = stress(x, a)
        for i, (_, source, h) in enumerate(cuts):
            dif = np.flatnonzero(np.any(a[i+1] != a[i], axis=1))
            require(dif.tolist() == ([h] if source == k else []))
            if source == k:
                require(abs(a[i, h, 2]) == 1 and a[i+1, h, 2] == 0)
                require(np.isfinite(cash[:, h]).all())
                group = starts['T' if k == 'T' else 'later']
                group[i+1:, 0] += cash[i+1, h] - cash[i, h]
                group[i+1:, 1] += u[i+1, h] - u[i, h]
    # A short dyadic witness is picked after exploratory inspection.
    # The coordinate and the rule are retrospective. No claim of a blind test.
    last_fit = max(point for point, k, h in cuts if k == 'T')
    next_test = min(point for point, k, h in cuts if k != 'T' and point > last_fit)
    scales = []
    for bits in range(1, 25):
        factor = 1 << bits
        scales.append(F(-(-last_fit * factor // 1), factor))
    selected = scales[2]
    require(selected == F(7, 8) and all(last_fit <= z < next_test for z in scales[2:]))
    chosen = model(float(selected))
    require(sum(np.count_nonzero(chosen[k] != full[k]) for k in full) == 1)
    idx = sum(c[0] <= selected for c in cuts)
    money, u = starts['later'][idx]
    withdrawn = {'cash_delta_nominal': float(money[1, 1]), 'ndu_delta_nominal': float(u[1, 1]),
                 'cash_delta_range': [float(money.min()), float(money.max())],
                 'ndu_delta_range': [float(u.min()), float(u.max())],
                 'positive_both': int(((money > 1.e-10) & (u > 1.e-10)).sum())}
    cash, u = starts['later'][idx] - starts['later'][-1]
    require((cash > 0).all() and (u > 0).all())
    delta = dict(all_stresses_better_than_unmodified_T_edit=int(((cash > 0) & (u > 0)).sum()),
                 lower_cash_gain=round(float(cash.min()), 2),
                 lower_ndu_gain=round(float(u.min()), 2))
    report = {}
    for stage, keys in [('train', 'T'), ('later', 'NDYWXZ')]:
        metrics = []
        changed = 0
        for k in keys:
            tape = simulate(data[k], [model(0.), chosen, full])
            compare = simulate(data[k], [model(float(elt)) for elt in scales[2:]])
            require((compare == tape[1]).all())
            metrics.append(evaluate(data[k], tape))
            changed += int((tape[1] != tape[2]).sum())
        totals = {name: sum(m[name] for m in metrics).tolist() for name in metrics[0]}
        report[stage] = dict(metrics=totals, changed_slots=changed)
    require(report['train']['changed_slots'] == 0 and report['later']['changed_slots'] == 1)
    # Restore the saved word in the isolated candidate, including the sign
    # of zero. No artifact on disk is modified.
    changed = chosen['2_mean_1']
    require(not np.shares_memory(changed, full['2_mean_1']))
    changed[5, 1] = full['2_mean_1'][5, 1]
    require(all(chosen[name].tobytes() == t.tobytes() for name, t in full.items()))
    train_n = sum(k == 'T' for _, k, _ in cuts)
    return {'private_copy_restored': True, 'source_action_breakpoints': {'train': train_n, 'later': len(cuts)-train_n},
            'last_training_cut': float(last_fit), 'next_later_cut': float(next_test),
            'dyadic_upward_rounding_bits': [3, 24],
            'sample_scale': float(selected), 'relative_to_full': delta,
            'relative_to_withdrawal': withdrawn,
            'aggregate_order': ['withdraw', 'scale_7_8', 'fitted'], **report}


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('archive', type=Path)
    print(json.dumps(audit(args.parse_args().archive), indent=2, allow_nan=False))
