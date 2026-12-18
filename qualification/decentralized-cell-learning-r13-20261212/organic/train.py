"""Fit independent source readouts and select a routing tree by exact empirical utility."""
from data import *
from functools import lru_cache
import time
bits = 1 << np.arange(4)
srcbit = bits[np.searchsorted(teachers, t)]
pop = np.array([u.bit_count() for u in range(16)])
B = np.array([a[5] for a in ep])
nb = np.array([a[6] for a in ep])
M = len(ep)
idx = np.repeat(np.arange(M), nb)
A = binary[B].astype(bool)
acc = np.unique(g, return_inverse=True)[1]
K = k.astype(int)

def norm(x):
    return x / np.maximum(1, np.linalg.norm(x, axis=1, keepdims=True))
X = norm(np.column_stack([norm(f['now'].astype(float)), norm(f['past'].astype(float)) * 0.65, binary * 0.5, lag[:, 9:] * 0.25, np.ones(N)]))
C = len(grammar)
L = np.eye(C)[Y]

def readout(tr):
    x = X[tr]
    cov = x.T @ x
    cov.flat[::len(cov) + 1] += 2.0
    return np.linalg.solve(cov, x.T @ L[tr])

def test_overlap():
    assert len(teachers) == 4
    for h in range(5):
        z = K != h
        for x in [g, q, i, raw, vec]:
            assert not set(x[z]) & set(x[~z])
    for s, h, tr, te in F:
        assert np.array_equal(np.flatnonzero((t != s) & (K != h)), tr)
        assert np.array_equal(np.flatnonzero((t == s) & (K == h)), te)

def evaluate(ids, scores):
    result = np.empty((len(ids), 4), np.int16)
    pos = 0
    for e in np.unique(idx[ids]):
        state = {}
        b, n = (B[e], nb[e])
        dom = 'O' if d[b] == 'retail' else 'R'
        assert ids[pos] == b and ids[pos + n - 1] == b + n - 1
        for row in range(b, b + n):
            z = scores[pos].copy()
            z[-1] = -np.inf
            have = set(obs[row][1]) | set(obs[row][2]) | set(state)
            while True:
                choice = int(z.argmax())
                p = grammar[choice]
                sym = p[:1].upper()
                if sym in ('', 'L') or (sym == 'I' and have & {'E', 'N'}) or (sym in ('A', 'C') and dom in have) or (sym in ('P', 'U') and sym in have) or (sym == 'H' and ('pairs' in have or {'H', 'D'} <= have)):
                    break
                z[choice] = -np.inf
            out = interp(p, obs[row], dom, state)
            result[pos] = [int(out == gold[row]), bool(out), len(out), choice]
            pos += 1
    assert pos == len(ids)
    return result

def subsets(mask):
    return [a for a in range(1, 16) if a & mask == a]

def utility(x, arms):
    return 64 * x[..., 0].astype(int) - 4 * x[..., 2] - pop[arms]

def optimize(rows, matrix, available, max_depth=2, minimum=8, penalty=4 * 64):
    # Select a depth-limited tree on episode-level additive responses, with distinct-account support.
    keys = subsets(available)

    def best(v, cs=keys):
        arm = cs[int(np.argmax(v[cs]))]
        return (int(v[arm]), [arm])

    @lru_cache(None)
    def rec(ids, depth):
        r = np.asarray(ids)
        base = best(matrix[r].sum(0))
        if not depth:
            return base
        candidates = A[r]
        for c in np.flatnonzero(candidates.any(0) & ~candidates.all(0)):
            left, right = (tuple(r[~candidates[:, c]]), tuple(r[candidates[:, c]]))
            if len(left) < minimum or len(right) < minimum:
                continue
            if min((len(set(acc[B[list(a)]])) for a in [left, right])) < minimum:
                continue
            lo, lp = rec(left, depth - 1)
            hi, hp = rec(right, depth - 1)
            if lo + hi - penalty > base[0]:
                base = (lo + hi - penalty, [int(c), lp, hp])
        return base
    scores = matrix[rows].sum(0)
    return dict(single=best(scores, [v for v in keys if pop[v] == 1]), fixed=best(scores), tree=rec(tuple(rows), max_depth))

def arm_for(p, r):
    while len(p) > 1:
        p = p[1 + int(A[r, p[0]])]
    return p[0]

def apply(tr, ids):
    return np.repeat([arm_for(tr, a) for a in np.unique(idx[ids])], nb[np.unique(idx[ids])])

def fit_all():
    test_overlap()
    store = np.zeros((16, N, 4), np.int16)
    pooled = np.zeros((N, 4), np.int16)
    valid_scores = np.zeros((5, M, 16), int)
    digests = {}
    # Inner and outer, same per-source learning rule. A given teacher never uses another's examples.
    for h in range(5):
        start = time.monotonic()
        for hold in range(h, 5):
            train = (K != h) & (K != hold)
            ids = np.flatnonzero((K == h) | (K == hold))
            assert not np.any(train[ids])
            local = {}
            for bit in bits:
                tr = np.flatnonzero(train & (srcbit == bit))
                W = readout(tr)
                local[bit] = X[ids] @ W
                digests[f'{h}/{hold}/{bit}'] = hashlib.sha256(np.round(W, 10).astype('<f8').tobytes()).hexdigest()
            if h == hold:
                for bit in bits:
                    tr = np.flatnonzero(train & (srcbit != bit))
                    te = np.flatnonzero((K == h) & (srcbit == bit))
                    pooled[te] = evaluate(te, X[te] @ readout(tr))
            for mask in range(1, 15):
                scores = np.mean([local[x] for x in bits if x & mask], axis=0)
                if h == hold:
                    keep = srcbit[ids] & mask == 0
                    store[mask, ids[keep]] = evaluate(ids[keep], scores[keep])
                else:
                    ev = evaluate(ids, scores)
                    u = utility(ev, mask)
                    for outer, inner in [(h, hold), (hold, h)]:
                        select = K[ids] == inner
                        np.add.at(valid_scores[outer, :, mask], idx[ids[select]], u[select])
        print('account fold', h, 'seconds', round(time.monotonic() - start, 2), flush=True)
    np.savez_compressed(D / 'panel.npz', store=store, pooled=pooled, utility=valid_scores)
    (D / 'weights.json').write_text(json.dumps(digests, indent=2))

def route():
    z = np.load(D / 'panel.npz', allow_pickle=False)
    store = z['store']
    panel = z['utility']
    pick = collections.defaultdict(lambda: np.zeros(N, int))
    meta = []
    for source, h, tr, te in F:
        available = 15 ^ int(srcbit[te[0]])
        train = np.unique(idx[tr])
        assert np.array_equal(np.repeat(train, nb[train]), idx[tr])
        fit = optimize(train, panel[h], available)
        for key, (_, tree) in fit.items():
            pick[key][te] = apply(tree, te)
        pick['equal'][te] = available
        masks = sorted((b for b in bits if b & available))
        losses = {}
        for l, bit in enumerate(masks):
            pick['source' + str(l)][te] = bit
            keep = available ^ int(bit)
            restricted = train[srcbit[B[train]] != bit]
            # Neither validation outcomes nor scores from a departed teacher enter this re-fit.
            changed = optimize(restricted, panel[h], keep)
            losses[int(bit)] = changed
            stale = pick['tree'][te] & keep
            pick['drop' + str(l)][te] = np.where(stale > 0, stale, keep)
            pick['rewire' + str(l)][te] = apply(changed['tree'][1], te)
            pick['remain' + str(l)][te] = keep
        meta.append(dict(hold=source, fold=h, available=available, plan=fit, remove=losses))
    outputs = {}
    for key, m in pick.items():
        assert min(m) > 0 and (not (m & srcbit).any())
        assert (m[B][idx] == m).all()
        outputs[key] = np.column_stack([store[m, np.arange(N)], m]).astype('i2')
    outputs['pooled'] = np.column_stack([z['pooled'], np.zeros(N, dtype=int)]).astype('i2')
    # Retrospective strong whole source, chosen once per teacher on all its withheld blocks.
    for criterion in ['hit', 'net']:
        strong = np.zeros_like(outputs['equal'])
        for s in teachers:
            ids = t == s

            def score(x):
                return x[:, 0].sum() if criterion == 'hit' else utility(x, x[:, 4]).sum()
            alt = [outputs['source' + str(l)][ids] for l in range(3)]
            st = max(alt, key=score)
            strong[ids] = st
        outputs['post_' + criterion] = strong
    (D / 'trees.json').write_text(json.dumps(meta, indent=1))
    np.savez_compressed(D / 'routes.npz', **outputs)
    for key, m in outputs.items():
        print(key, [int(m[v, 0].sum()) for v in [np.ones(N, bool), active, multi]], int(m[~active, 1].sum()), int(m[:, 2].sum()), int(pop[m[:, 4]].sum()), utility(m, m[:, 4]).sum() / 64)
if __name__ == '__main__':
    import sys
    if '--routes-only' not in sys.argv:
        fit_all()
    route()
