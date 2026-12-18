"""Same candidate scores, excluding unavailable programs from the calibration loss."""
from dynamic import *

def viable_label(s, tr, labels):
    anchor = evaluate(tr, s.mean(1))[:, 3]
    hits = []
    count = 0
    fake = 0
    for a, r in enumerate(tr):
        if r == B[idx[r]]:
            state = {}
            dom = 'O' if d[r] == 'retail' else 'R'
        for v in labels[a]:
            ans = interp(grammar[v], obs[r], dom, state.copy())
            if v and (not ans):
                hits.append(-1)
                fake += int(not gold[r])
            else:
                hits.append(int(ans == gold[r]))
            count += len(ans)
        count += len(interp(grammar[anchor[a]], obs[r], dom, state))
    return (np.asarray(hits), count, fake)

def fit2(no, h, tr, te, sel, mode='all'):
    s = np.load(D / f'tmp{h}.npy', mmap_mode='r')
    assert sorted(np.array(teachers)[sel]) == sorted(set(t[tr]))
    assert not set(g[tr]) & set(g[te])
    a = s[tr][:, sel]
    b = s[te][:, sel]
    I, V = rank_inputs(a, tr)
    J, T = rank_inputs(b, te)
    y, calls, fake = viable_label(a, tr, I)
    valid = y >= 0
    m = ExtraTreesClassifier(n_estimators=24, max_depth=18, min_samples_leaf=8, max_features=18, random_state=12941 + no, n_jobs=1).fit(V[valid], y[valid])
    probs = m.predict_proba(T)[:, 1].reshape(J.shape)
    out = np.full((len(te), C), -100.0)
    out[np.arange(len(te))[:, None], J] = probs
    counts = dict(fold=h, sources=np.array(teachers)[sel].tolist(), train=len(tr), test=len(te), calls=calls, candidates=len(y), nodes=sum((t.tree_.node_count for t in m.estimators_)), positive=int(y[valid].sum()), supported=int(valid.sum()), invalid_would_train_wait=fake)
    return (out, counts)

def run(start, step):
    for i in range(start, len(F), step):
        src, h, tr, te = F[i]
        out, o = fit2(i, h, tr, te, np.array(teachers) != src)
        np.savez_compressed(D / f'v{i}.npz', scores=out)
        (D / f'v{i}.json').write_text(json.dumps(o))
        print(i, o, flush=True)

def summarize():
    out = np.zeros((N, C))
    stats = []
    for i, (src, h, tr, te) in enumerate(F):
        out[te] = np.load(D / f'v{i}.npz')['scores']
        stats.append(json.loads((D / f'v{i}.json').read_text()))
    (D / 'corrected.json').write_text(json.dumps(stats, indent=1))
    R = {}
    for w in (1.0, 0.9, 1.1):
        sc = out.copy()
        sc[:, 0] *= w
        m = evaluate(np.arange(N), sc)
        R[str(w)] = m
        print(w, [int(m[v, 0].sum()) for v in [np.ones(N, bool), active, multi]], int(m[~active, 1].sum()), int(m[:, 2].sum()))
    np.savez_compressed(D / 'corrected.npz', **R)
if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3:
        run(*map(int, sys.argv[1:]))
    else:
        summarize()
