"""Two disjoint role cells. The caller controls each fit's permitted outputs and grouped rows."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from flow import X, induced, canonical, execute, teachers, symbols, R, F, B, nrows, dialog, N, g, q, t, inverse, gold, decode
from indirect import transit
from atoms import np, itertools, hashlib, gzip, json
left = (1, 2, 3)
right = tuple(range(3, R))
orders = ('plain', 'direct', 'path', 'prior', 'left', 'right')
thresholds = (25, 55)

def splits(no, split):
    src, h, tr, te = F[no]
    selected = [s for s in teachers if s != src][split // 2]
    keys = sorted(set(g[tr]), key=lambda a: hashlib.sha256(f'roles/{a}'.encode()).digest())
    side = np.isin(g[tr], keys[split % 2::2])
    a = tr[(t[tr] == selected) & side]
    b = tr[(t[tr] != selected) & ~side]
    for z in (g, q, t, dialog):
        assert not set(z[a]) & set(z[b])
        assert not set(z[tr]) & set(z[te])
    for ix in (a, b):
        assert len(ix) == nrows[np.unique(dialog[ix])].sum()
    return (a, b, te)

def projection(ix, allowed):
    # Simulated local label filter; it forwards no returns from hidden tool calls.
    out = []
    for r in ix:
        z = []
        for u, a in gold[r]:
            if u not in inverse:
                continue
            j = symbols.index(inverse[u])
            if j in allowed:
                z.append((j, canonical(a)))
        out.append(z)
    return out

def features(ix, labels, allowed):
    # Labels are already filtered. Ignore an unreplayable action but never borrow a hidden result.
    v = np.zeros((len(ix), len(allowed)), int)
    cnt = np.zeros((R, R), int)
    provides = np.zeros_like(cnt)
    for idx, (r, actions) in enumerate(zip(ix, labels, strict=True)):
        if B[dialog[r]] == r:
            mem = {}
        op = [j for j, _ in actions]
        assert set(op) <= set(allowed)
        v[idx] = [op.count(j) for j in allowed]
        for j, b in itertools.combinations(dict.fromkeys(op), 2):
            cnt[j, b] += 1
        for pos, (j, a) in enumerate(actions):
            available = induced(mem, r)
            if a not in available[j]:
                continue
            execute(mem, r, j, a)
            updated = induced(mem, r)
            for b in set(op[pos + 1:]):
                if not available[b] and updated[b]:
                    provides[j, b] += 1
    return (v, cnt, provides)

def train(ix, te, allowed, labels, seed):
    from sklearn.ensemble import ExtraTreesClassifier
    y, cnt, provides = features(ix, labels, allowed)
    model = ExtraTreesClassifier(n_estimators=40, max_depth=18, min_samples_leaf=4, max_features=29, random_state=seed, n_jobs=1).fit(X[ix], y)
    p = np.zeros((len(te), R), float)
    quantity = np.zeros((len(te), R), int)
    for j, cls, s in zip(allowed, model.classes_, model.predict_proba(X[te]), strict=True):
        active = cls > 0
        if not any(active):
            continue
        p[:, j] = s[:, active].sum(1)
        quantity[:, j] = cls[active][s[:, active].argmax(1)]
    stats = dict(rows=len(ix), accounts=len(set(g[ix])), teacher=sorted(set(t[ix])), actions=y.sum(0).tolist(), before=cnt.tolist(), returns=provides.tolist())
    return (p, quantity, stats)

def combine(a, b):
    p, q, la = a
    u, v, lb = b
    prob = p + u
    qty = q + v
    prob[:, 3] = (p[:, 3] + u[:, 3]) / 2
    qty[:, 3] = np.where(p[:, 3] >= u[:, 3], q[:, 3], v[:, 3])
    return (prob, qty, {k: (np.array(la[k]) + np.array(lb[k])).tolist() for k in ('before', 'returns')})

def route(a, b, mode):
    p, q, info = a if mode == 'left' else b if mode == 'right' else combine(a, b)
    prior = np.array(info['before'])
    gain = np.array(info['returns'])
    assert not (prior + prior.T)[1:3, 4:6].any()
    assert not (gain + gain.T)[1:3, 4:6].any()
    order = (prior - prior.T) / (prior + prior.T + 2)
    links = (gain >= 3) & (order > 0)
    if mode == 'plain':
        order[:] = 0
        links[:] = False
    if mode == 'prior':
        links = (prior >= 3) & (order > 0)
    imputed = transit((p, q, order, links, dict(earlier=prior)))
    if mode in ('path', 'prior'):
        order += imputed.astype(float) - imputed.T.astype(float)
    return (p, q, order, links, dict(inferred=imputed.astype(int).tolist()))

def study(split):
    trajectories = {m + str(th): [None] * N for th in thresholds for m in orders}
    meta = []
    for no in range(20):
        ia, ib, te = splits(no, split)
        a = train(ia, te, left, projection(ia, left), 70891 + no)
        b = train(ib, te, right, projection(ib, right), 80911 + no)
        record = dict(split=split, fold=no, left=a[-1], right=b[-1])
        for m in orders:
            decision = route(a, b, m)
            if m in ('path', 'prior'):
                record[m] = decision[-1]
            for th in thresholds:
                p = decode(te, decision, 'skip' + str(th))
                for r, out in zip(te, p, strict=True):
                    trajectories[m + str(th)][r] = out
        meta.append(record)
        print(split, no, flush=True)
    (HERE / f'role{split}.gz').write_bytes(gzip.compress(json.dumps([meta, trajectories], separators=(',', ':')).encode(), mtime=0))
if __name__ == '__main__':
    for split in range(int(sys.argv[1]), 6, int(sys.argv[2])):
        study(split)
