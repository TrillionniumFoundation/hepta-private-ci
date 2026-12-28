"""Learn an optional continuation using only public simulated terminal symbols."""
from closure import *
from sklearn.ensemble import ExtraTreesRegressor

def examples(ids, base):
    rows = []
    ys = []
    owner = []
    costs = []
    counts = 0
    for k, (row, col) in enumerate(zip(ids, base[:, 3])):
        if row == B[idx[row]]:
            state = {}
            dom = 'O' if d[row] == 'retail' else 'R'
        prefix = interp(grammar[col], obs[row], dom, state)
        counts += len(prefix)
        assert bool(prefix) == base[k, 1] and len(prefix) == base[k, 2]
        options = set()
        for typ, key in enumerate(('p', 'h', 'c', 'L')):
            after = state.copy()
            q = interp(key, obs[row], dom, after)
            assert after == state
            if not q:
                continue
            tails = [q[:1], q, q[-1:], q[1:2], q[1:], q[::-1]]
            for pos, tail in enumerate(tails):
                if not tail:
                    continue
                fingerprint = json.dumps(tail)
                if fingerprint in options:
                    continue
                options.add(fingerprint)
                rows.append([row, typ, pos, len(tail), len(prefix), len(q), col, int(bool(prefix and prefix[-1][0] == tail[0][0])), int(any((z in prefix for z in tail))), int(not prefix), len(obs[row][1]), len(obs[row][2])])
                ys.append(int(prefix + tail == gold[row]) - int(prefix == gold[row]))
                owner.append(row)
                costs.append(len(tail))
    samples = np.array(rows, dtype='f')
    roots = np.array(owner, int)
    features = np.column_stack([samples[:, 1:], binary[roots], lag[roots, 9:]])
    return (roots, features, np.array(ys, int), np.array(costs, int), counts)

def run(start, step):
    for no in range(start, len(F), step):
        source, h, tr, te = F[no]
        sel = np.array(teachers) != source
        S = np.load(D / f'tmp{h}.npy', mmap_mode='r')
        anchor = evaluate(tr, S[tr][:, sel].mean(1))
        x, v, y, cost, count = examples(tr, anchor)
        m = ExtraTreesRegressor(n_estimators=24, max_depth=16, min_samples_leaf=8, max_features=22, random_state=no + 20173, n_jobs=1)
        m.fit(v, y)
        sub = np.load(D / 'corrected.npz')['1.0'][te]
        rows, feats, actual, fees, _ = examples(te, sub)
        est = m.predict(feats)
        # Separate decisions and evaluation. Label estimates contain no target fields.
        res = []
        for margin in (0, 1 / 64, 1 / 16):
            benefit = est - margin * fees
            high = np.zeros(N)
            np.maximum.at(high, rows, benefit)
            pick = np.full(N, len(rows), int)
            ix = np.flatnonzero((benefit > 0) & (benefit == high[rows]))
            np.minimum.at(pick, rows[ix], ix)
            ids = pick[pick < len(rows)]
            res.append(np.column_stack([rows[ids], actual[ids], fees[ids], feats[ids, :2]]).astype(int).tolist())
        o = dict(fold=h, teacher=source, tr_examples=len(x), positive=int((y > 0).sum()), lost=int((y < 0).sum()), candidates=len(rows), calls=count, chosen=res)
        (D / f'ext{no}.json').write_text(json.dumps(o))
        print(no, len(x), len(rows), o['positive'], [len(v) for v in res], flush=True)

def collect():
    logs = [json.loads((D / f'ext{no}.json').read_text()) for no in range(20)]
    base = np.load(D / 'corrected.npz')['1.0']
    results = {}
    for k in range(3):
        arms = [x for log in logs for x in log['chosen'][k]]
        metric = base.copy()
        for r, z, c, _, _ in arms:
            metric[r, 0] += z
            metric[r, 1] = 1
            metric[r, 2] += c
        print(k, len(arms), [int(metric[v, 0].sum()) for v in [np.ones(N, bool), active, multi, novelty()]], int(metric[~active, 1].sum()), int(metric[:, 2].sum()), sum((z > 0 for r, z, c, t, p in arms)), sum((z < 0 for r, z, c, t, p in arms)))
        results['extension' + str(k)] = metric
    (D / 'terminal.json').write_text(json.dumps(logs))
    np.savez_compressed(D / 'terminal.npz', **results)
if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3:
        run(*map(int, sys.argv[1:]))
    else:
        collect()
