"""Infer a single additive repair from legal action inequalities only."""
import numpy as np

_GRID = 1 << 20
_LO, _HI = 41944, 125829
_STRIDE = 1 << 17
_SPLIT = 48 * 86
_SIZE = _SPLIT + 4 * 49


def _breakpoints(X, H, A, Z, W, legal, y):
    # The reference beats each legal rival iff
    # d + a*t + b*tanh((z3+c*t)/2) >= 0, with t the hidden activation change.
    i, r = np.nonzero(legal & (np.arange(6) != y[:, None]))
    s = y[i]
    lin = np.zeros((len(X), 6))
    lin[:, 1:4] = Z[:, :3]
    d = lin[i, s] - lin[i, r]
    signs = np.array([0., 0., 0., 0., -1., 1.])
    b = signs[s] - signs[r]
    q = Z[i, 3]
    V = np.zeros((6, 48))
    V[1:4] = W[:3]
    a = V[s] - V[r]
    c = W[3]
    F = np.column_stack((X, np.ones(len(X))))
    G = np.column_stack((H, np.ones(len(X))))
    starts = [np.arange(2 * _SIZE) * _STRIDE + _LO]

    def project(rows, units, changes, feats, offset):
        # Include both sides of every grid tie. Test equality with argmax below.
        with np.errstate(invalid='ignore', divide='ignore', over='ignore'):
            steps = changes[:, None] * _GRID / feats[rows]
        m, n = np.nonzero((np.abs(steps) >= _LO - 1) &
                          (np.abs(steps) <= _HI + 1))
        v = steps[m, n]
        loc = offset + units[m] * feats.shape[1] + n
        group = 2 * loc + (v > 0)
        edge = np.abs(v).astype(np.int64)
        for k in (edge, edge + 1):
            keep = (k > _LO) & (k <= _HI)
            starts.append(group[keep] * _STRIDE + k[keep])

    def hidden(u, j, t):
        h = H[i[u], j] + t
        ok = np.abs(h) < 1
        row, col = i[u[ok]], j[ok]
        project(row, col, np.arctanh(h[ok]) - A[row, col], F, 0)

    u, j = np.nonzero((b[:, None] == 0) & (a != 0))
    hidden(u, j, -d[u] / a[u, j])

    # Split at the two possible stationary points before finding roots.
    u = np.flatnonzero(b != 0)
    aa = a[u]
    left = -1 - H[i[u]]
    right = left + 2
    with np.errstate(invalid='ignore', divide='ignore'):
        v = -b[u, None] * c / (2 * aa)
        x = 2 * np.arccosh(np.sqrt(v))
        p = (-x - q[u, None]) / c
        t = (x - q[u, None]) / c
    valid = (v > 1) & (aa != 0) & (c != 0)
    p1 = np.clip(np.where(valid, np.minimum(p, t), right), left, right)
    p2 = np.clip(np.where(valid, np.maximum(p, t), right), left, right)

    def value(x):
        return d[u, None] + aa*x + b[u, None]*np.tanh((q[u, None]+c*x)*.5)

    fl = value(left)
    for lo, hi in ((left, p1), (p1, p2), (p2, right)):
        fh = value(hi)
        crosses = ((fl <= 0) & (fh >= 0)) | ((fl >= 0) & (fh <= 0))
        row, j = np.nonzero((lo < hi) & (fl != fh) & crosses)
        if len(row):
            m = u[row]
            l, h = lo[row, j], hi[row, j]
            inc = fl[row, j] < fh[row, j]
            alpha, beta, gamma, eta, xi = d[m], a[m, j], b[m], q[m], c[j]
            for _ in range(52):
                mid = (l + h) * .5
                f = alpha + beta*mid + gamma*np.tanh((eta + xi*mid)*.5)
                move = (f < 0) == inc
                l = np.where(move, mid, l)
                h = np.where(move, h, mid)
            hidden(m, j, (l + h) * .5)
        fl = fh

    # A head parameter changes only one logit, so inversion is direct.
    gap = d + b*np.tanh(q*.5)
    for k in (1, 2, 3):
        slope = (s == k).astype(float) - (r == k)
        mask = slope != 0
        project(i[mask], np.full(mask.sum(), k-1), -gap[mask]/slope[mask], G, _SPLIT)
    mask = np.abs(d) < np.abs(b)
    project(i[mask], np.full(mask.sum(), 3),
            2*np.arctanh(-d[mask]/b[mask]) - q[mask], G, _SPLIT)
    return np.unique(np.concatenate(starts)), F, G


def _scores(z, legal):
    scores = np.empty(z.shape[:-1] + (6,))
    scores[..., 0] = 0
    scores[..., 1:4] = z[..., :3]
    scores[..., 5] = np.tanh(z[..., 3]*.5)
    scores[..., 4] = -scores[..., 5]
    scores[..., ~legal] = -np.inf
    return scores


def _feasible(X, H, A, Z, W, legal, y, probes):
    starts, F, G = _breakpoints(X, H, A, Z, W, legal, y)
    group, lo = np.divmod(starts, _STRIDE)
    hi = np.where(group == np.roll(group, -1), np.roll(lo, -1)-1, _HI)
    idx, positive = np.divmod(group, 2)
    lo, hi = np.where(positive, lo, -hi), np.where(positive, hi, -lo)
    keep = np.ones(len(lo), dtype=bool)
    split = np.searchsorted(idx, _SPLIT)
    # Eliminate most candidates using the largest observed disagreements.
    batches = [np.arange(len(y))]
    if len(probes):
        batches = [probes, np.setdiff1d(batches[0], probes)]
    for start, stop, feats, offset, coeff in (
            (0, split, F, 0, W.T), (split, len(lo), G, _SPLIT, np.eye(4))):
        for rows in batches:
            active = np.flatnonzero(keep[start:stop]) + start
            features, pre, act = feats[rows].T, A[rows].T, H[rows].T
            size = 8192 if len(rows) <= 3 else 2048
            for pos in range(0, len(active), size):
                sl = active[pos:pos+size]
                unit, col = np.divmod(idx[sl]-offset, feats.shape[1])
                change = ((lo[sl]+hi[sl])//2)[:, None] * features[col] / _GRID
                if offset == 0:
                    change = np.tanh(pre[unit]+change) - act[unit]
                z = Z[rows] + change[..., None]*coeff[unit, None]
                keep[sl] = (_scores(z, legal[rows]).argmax(-1) == y[rows]).all(-1)
    return idx[keep], lo[keep], hi[keep]


def _prior(params):
    # Estimate marginal scales within each tensor. Use any unambiguous
    # shared rounding convention as additional evidence for a location.
    flat, scales, counts, forced, digits = [], [], [], [], []
    for name, bound in (('w1', .59), ('b1', .20), ('w2', .41), ('b2', .14)):
        x = np.asarray(params[name])
        n = x.size
        variance = (np.sum(x*x) + 4*(bound/3)**2)/(n+4)
        if name == 'w1':
            variance = (np.sum(x*x, axis=0) + 16*variance)/(len(x)+16)
        if name == 'w2':
            variance = (np.sum(x*x, axis=1, keepdims=True) + 24*variance)/(x.shape[1]+24)
        scale = np.broadcast_to(np.sqrt(variance), x.shape)
        special = np.zeros_like(x, dtype=bool)
        # Coarse decimal or binary grids can reveal an off-grid scalar.
        precision = 0
        for mul in [2**k for k in range(1, 20)] + [10**k for k in range(1, 8)]:
            bad = np.abs(x*mul - np.rint(x*mul)) > 1.e-8
            if bad.sum() == 1 and (n >= 40 or (mul <= 4096 and
                    np.abs(x[bad]*mul*32-np.rint(x[bad]*mul*32))[0] > 1.e-7)):
                special = bad
                precision = mul
                break
            if not bad.any():
                break
        if not precision:
            bad = x != x.astype(np.float32).astype(float)
            if bad.sum() == 1 and np.count_nonzero(x) > 2:
                special = bad
                precision = -1
        flat.append(x)
        scales.append(scale)
        counts.append(np.full(x.shape, n))
        forced.append(special)
        digits.append(np.full(x.shape, precision))

    def join(parts):
        return np.r_[np.column_stack(parts[:2]).ravel(), np.column_stack(parts[2:]).ravel()]
    return tuple(join(parts) for parts in (flat, scales, counts, forced, digits))


def _density(x, sigma, delta, bits):
    # Likelihood ratio for a clean value x + delta versus the observed x.
    density = np.exp(np.clip(-delta*(2*x+delta)/(2*sigma*sigma), -12, 12))
    if bits:
        # Grid shifts are exact dyadics. Cancellation can leave an unusually
        # coarse mantissa, while some inverse shifts cannot reproduce x.
        clean = x + delta
        if bits == 32:
            clean = clean.astype(np.float32).astype(float)
        valid = clean - delta == x
        exps = np.frexp(clean)[1] - np.frexp(x)[1]
        density *= valid * np.exp2(np.clip(exps, 0, 4))
    return density


def solve(params, X, legal, actions):
    y = np.asarray(actions, dtype=np.int64)
    legal = np.asarray(legal, dtype=bool)
    W = params['w2']
    A = X @ params['w1'].T + params['b1']
    H = np.tanh(A)
    Z = H @ W.T + params['b2']
    scores = _scores(Z, legal)
    mismatches = np.flatnonzero(scores.argmax(-1) != y)
    changed = len(mismatches) > 0
    x, scale, counts, forced, digits = _prior(params)
    if forced.sum() > 1 or (not changed and not forced.any()):
        return None

    gap = scores.max(-1) - scores[np.arange(len(y)), y]
    probes = mismatches[np.argsort(-gap[mismatches])[:3]]
    idx, lo, hi = _feasible(X, H, A, Z, W, legal, y, probes)
    if not len(idx):
        return None
    bits = 0
    if np.mean(x.astype(np.float64).view(np.uint64) & 1) > .3:
        bits = 64
    elif (np.mean(x == x.astype(np.float32).astype(float)) > .995 and
          np.mean(x.astype(np.float32).view(np.uint32) & 1) > .3):
        bits = 32
    if forced.any():
        loc = int(np.flatnonzero(forced)[0])
        if not np.any(idx == loc):
            return None
    else:
        # Integrate over allowed increments, so a tiny feasible interval
        # does not receive the same weight as a wide interval.
        width = hi-lo+1
        delta = (lo[:, None] + np.floor(width[:, None]*(np.arange(16)+.5)/16))/_GRID
        mass = width * _density(x[idx, None], scale[idx, None], delta, bits).mean(axis=1)
        totals = np.bincount(idx, weights=mass, minlength=_SIZE)
        if totals.max() <= 0:
            return None
        balanced = totals/counts
        loc = int(np.argmax(totals/np.sqrt(counts)))
        # Require support under both a scalar and a tensor sampling prior.
        p = totals[loc] / totals.sum()
        q = balanced[loc] / balanced.sum()
        if p*q < (.85 if len(mismatches) == 1 else .49):
            return None

    m = idx == loc
    delta = np.concatenate([np.arange(l, h+1) for l, h in zip(lo[m], hi[m])]) / _GRID
    if forced.any():
        clean = x[loc] + delta
        mul = digits[loc]
        if mul == -1:
            ok = clean == clean.astype(np.float32).astype(float)
        else:
            ok = np.abs(clean*mul - np.rint(clean*mul)) <= 1.e-8
        delta = delta[ok]
        if not len(delta):
            return None
    # A feasible weighted median minimizes expected absolute error.
    delta.sort()
    weights = _density(x[loc], scale[loc], delta, bits)
    if weights.sum() <= 0:
        return None
    k = np.searchsorted(np.cumsum(weights), weights.sum()*.5)
    if not changed and np.average(np.abs(delta-delta[k]), weights=weights) > .015:
        return None
    if loc < _SPLIT:
        layer, j, f = 1, *divmod(loc, 86)
    else:
        layer, j, f = 2, *divmod(loc-_SPLIT, 49)
    bias = f == (85 if layer == 1 else 48)
    key = ('b' if bias else 'w') + str(layer)
    coord = (j,) if bias else (j, f)
    value = float(x[loc]+delta[k])
    # Check the actual forward path once, including exact tie order.
    p = dict(params)
    p[key] = p[key].copy()
    p[key][coord] = value
    h = np.tanh(X @ p['w1'].T + p['b1'])
    if not np.array_equal(_scores(h @ p['w2'].T + p['b2'], legal).argmax(-1), y):
        return None
    return key, coord, value
