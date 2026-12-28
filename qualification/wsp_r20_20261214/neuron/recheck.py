"""Independent forward-only checks for the declared archive. No later quote look-ahead."""
from joint_credit import (G, FEES, LAGS, SIDES, GRID, DIGEST, Panel, Model, sha, check,
                          fit, menu, decide, inputs, design_choice, outcome, design,
                          scale, replace, argparse, json, Path, np, summarize)


def independent_fit(x, variant, lam):
    norm = scale(x)
    even, odd = design(x, norm, variant)
    # Explicit targets, including an alternative exact training-knot expansion.
    gross, paid = x.pay[x.idx, 1].T
    raw = np.column_stack([gross-paid-.1, -gross-paid-.1])
    y = np.where(np.isnan(raw), -4, np.maximum(-4, np.minimum(4, raw)))

    def model(grid):
        positive = np.array([np.minimum(y, g)-min(g, 0.) for g in grid])
        negative = np.array([np.maximum(y, g)-max(g, 0.) for g in grid])
        cube = np.concatenate([positive, negative])
        fitted = []
        for sign, matrix in ((1, even), (-1, odd)):
            response = (.5*(cube[:, :, 0]+sign*cube[:, :, 1])).T
            ridge = np.sqrt(lam*len(matrix)) * np.eye(matrix.shape[1])
            a, b = np.vstack((matrix, ridge)), np.vstack((response, np.zeros((len(ridge), len(cube)))))
            fitted.append(np.linalg.lstsq(a, b, rcond=None)[0])
        return Model(norm, variant, lam, grid, *fitted)

    return model(GRID), model(np.unique(np.r_[-4., 0., 4., y.ravel()]))


def scalar(x, net, pair, mode):
    # Consume one row at a time. Settlement is touched only after the action.
    table = net.score(x)
    mask = np.zeros(len(x.time), bool)
    mask[x.idx] = True
    n = len(x.dates)
    replay = np.zeros((n, 4, 12), np.int8)
    values = np.zeros((12, 4))
    for h in range(n):
        for z, (lag, fee) in enumerate(zip(LAGS, FEES)):
            sequence, rights = [], 2
            for j in range(4):
                k = h*4+j
                if not rights or not mask[k]:
                    continue
                if rights == 2:
                    current = table[h, j, len(net.grid)-1]
                else:
                    prev, cash = sequence[0]
                    check(x.time[4*h+prev] + 311000 < x.time[k])
                    if not np.isfinite(cash):
                        break
                    credit = cash if mode != 'no_feedback' else 0.
                    if credit >= 0:
                        cut, values_now = (4-credit)/(G**(j-prev)), table[h,j,:len(net.grid)]
                    else:
                        cut, values_now = (-4-credit)/(G**(j-prev)), table[h,j,len(net.grid):]
                    current = np.array([np.interp(cut, net.grid, col) for col in values_now.T])
                common, signed = current
                if mode == 'flip':
                    signed = -signed
                left = common + signed + pair[2-rights]
                right = common - signed + pair[2-rights]
                if left == right or max(left, right) <= 0.:
                    continue
                s = 1 if left > right else -1
                replay[h,j,z] = s
                gross, cost = x.pay[k, lag]
                sequence.append((j, s*gross-cost-fee))
                rights -= 1
            # Sum separately by observed trades rather than stepping all four slots.
            for j, cash in sequence:
                if np.isfinite(cash):
                    values[z, 0] += cash
                else:
                    values[z, 3] += 1
            for column, missing in ((1, -4.), (2, 4.)):
                tail = 0.
                later = 4
                for j, cash in reversed(sequence):
                    if np.isfinite(cash):
                        tail = min(4., max(-4., cash+G**(later-j)*tail))
                    else:
                        tail = missing
                    later = j
                values[z, column] += G**later*tail
    return replay, values


def check_credit():
    rng = np.random.default_rng(98496)
    credit = rng.uniform(-12., 12., 100000)
    reward = rng.uniform(-4., 4., len(credit))
    factor = G**rng.integers(1, 4, len(credit))
    goal = ((credit+factor*reward).clip(-4, 4)-credit.clip(-4, 4))/factor
    cut = np.where(credit >= 0, 4-credit, -4-credit)/factor

    def value(b):
        return np.where(credit >= 0, np.minimum(reward, b)-np.minimum(0., b),
                        np.maximum(reward, b)-np.maximum(0., b))

    quant = cut.clip(-4, 4)*16
    lower = np.floor(quant)
    grid_value = value(lower/16)+(quant-lower)*(value((lower+1)/16)-value(lower/16))
    discrepancy = float(abs(goal-value(cut)).max())
    interpolation = float(abs(goal-grid_value).max())
    check(discrepancy < 1.e-12 and interpolation <= 1./64 + 1.e-12)
    return dict(n=len(credit), formula_error=discrepancy, max_interpolation=interpolation)


def verify(path):
    _, p, _ = inputs(path)
    _, form, reg = design_choice(p['fit'], p['B'])[0]
    net, _ = fit(p['fit'], form, reg)
    alternate, exact = independent_fit(p['fit'], form, reg)
    err = float(max(abs(alternate.side-net.side).max(), abs(alternate.mean-net.mean).max()))
    check(err < 1.e-10)
    pair, _ = menu(p['C'], net, 'flip')
    check(pair is not None)
    names = ['C','F','A_F','W_F','X_F','Z_F','W_all','X_all','Z_all']
    n = mutation = 0
    variants = {'all_knots': exact}
    for kind in ('float16', 'float32'):
        variants[kind] = replace(net, side=net.side.astype(kind).astype(float), mean=net.mean.astype(kind).astype(float))
    comparison = {k: {} for k in variants}
    out = {}
    for name in names:
        x = p[name]
        ref = decide(x, net, pair, 'flip')
        for mode in ('full', 'flip', 'no_feedback'):
            actions, measures = scalar(x, alternate, pair, mode)
            expected = decide(x, net, pair, mode)
            check(np.array_equal(actions, expected))
            n += actions.size
            from joint_credit import totals
            check(np.max(abs(totals(x, expected[None])[0].sum(0)-measures)) < 1.e-9)
        for j in range(4):
            # Remove all present and future payments within each episode.
            poisoned = x.pay.copy()
            poisoned.reshape(-1,4,3,2)[:, j:] = np.nan
            rerun = decide(replace(x, pay=poisoned), net, pair, 'flip')
            check(np.array_equal(ref[:, :j+1], rerun[:, :j+1]))
            mutation += ref[:, :j+1].size
        for label, other in variants.items():
            v, _ = scalar(x, other, pair, 'flip')
            comparison[label][name] = int((ref != v).sum())
        if name in ('C', 'F'):
            out[name] = summarize(x, ref)
    saved = net.side.tobytes()
    copy = net.side.copy()
    copy *= -1
    for name in names:
        check(np.array_equal(decide(p[name], replace(net, side=copy), pair),
                             decide(p[name], net, pair, 'flip')))
    copy *= -1
    check(saved == copy.tobytes() == net.side.tobytes())
    check(sha(path) == DIGEST)
    return {'formula': check_credit(), 'augmented_svd_max_error':err, 'scalar_decisions': n,
            'masked_prefix_matches': mutation, 'changes_from_129_grid': comparison,
            'matrix_inverse_byte_equal': True, 'exact_knots': len(exact.grid), 'focus':out}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(verify(ap.parse_args().archive), indent=2, allow_nan=False))
