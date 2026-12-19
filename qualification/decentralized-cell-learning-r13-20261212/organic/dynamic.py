"""Calibrate the empirical probability of an exact symbolic imitation, not task success."""
from train import *
from sklearn.ensemble import ExtraTreesClassifier
from pathlib import Path

def rank_inputs(s, ids):
    # Distinct cues for current and past visible user input. No future teacher response.
    Z = expanded[ids].astype('f')
    confidence = s.mean(axis=1)
    rs = np.arange(len(ids))
    top = np.argsort(-confidence[:, 1:-1], axis=1, kind='stable')[:, :5] + 1
    aux = np.column_stack([np.zeros(len(top), int), top])
    flat = aux.ravel()
    rows = rs.repeat(aux.shape[1])
    v = s[:, :, :-1]
    strongest = np.max(v, axis=2)
    local = np.swapaxes(v, 1, 2)[rows, flat]
    best = strongest[rows]
    gap = local - best
    vote = local == best

    def stack_stats(v):
        return np.column_stack([v.mean(1), v.max(1), v.min(1), v.std(1)])
    F0 = np.column_stack([stack_stats(local), stack_stats(best), stack_stats(gap), stack_stats(v[rows, :, 0]), stack_stats(s[rows, :, -1]), vote.sum(1), flat, np.tile(np.arange(aux.shape[1]), len(rs)), flat == 0, flat == 1, flat == 2, flat == 3, flat == 4, flat == 12, flat == 35, np.array([len(p) for p in grammar])[flat], np.array([p.islower() for p in grammar])[flat], Z[rows, :61], Z[rows, -4:]]).astype('f')
    return (aux, F0)

def replay_label(s, tr, labels):
    # train only. The reference state follows the equal mixture and is never set from a gold answer.
    anchor = evaluate(tr, s.mean(1))[:, 3]
    hits = []
    dom = None
    count = 0
    for a, r in enumerate(tr):
        if r == B[idx[r]]:
            state = {}
            dom = 'O' if d[r] == 'retail' else 'R'
        for v in labels[a]:
            p = grammar[v]
            ans = interp(p, obs[r], dom, state.copy())
            hits.append(int(ans == gold[r]))
            count += len(ans)
        count += len(interp(grammar[anchor[a]], obs[r], dom, state))
    return (np.asarray(hits), count)

def run_one(test_teacher, h, tr, te, sel, seed):
    s = np.load(D / f'tmp{h}.npy', mmap_mode='r')
    s_train = s[tr][:, sel]
    s_test = s[te][:, sel]
    assert not set(t[tr]) & set(t[te]) and (not set(g[tr]) & set(g[te]))
    assert sorted(set(t[tr])) == sorted(np.array(teachers)[sel])
    Xid, X0 = rank_inputs(s_train, tr)
    y, calls = replay_label(s_train, tr, Xid)
    Tid, T0 = rank_inputs(s_test, te)
    m = ExtraTreesClassifier(n_estimators=24, max_depth=18, min_samples_leaf=8, max_features=18, random_state=seed, n_jobs=1).fit(X0, y)
    nodes = sum((tree.tree_.node_count for tree in m.estimators_))
    probs = m.predict_proba(T0)[:, 1].reshape(Tid.shape)
    out = np.full((len(te), C), -100.0)
    out[np.arange(len(te))[:, None], Tid] = probs
    counts = dict(h=h, test_teacher=test_teacher, sources=np.array(teachers)[sel].tolist(), train=len(tr), test=len(te), calls=calls, candidates=len(y), nodes=nodes, positive=int(y.sum()))
    return (s_test.mean(1), out, counts)

def main(start, step):
    for i in range(start, len(F), step):
        test_teacher, h, tr, te = F[i]
        sel = np.array(teachers) != test_teacher
        sim, p, info = run_one(test_teacher, h, tr, te, sel, 12941 + i)
        np.savez_compressed(D / f'dyn{i}.npz', scores=p, initial=sim)
        (D / f'dyn{i}.json').write_text(json.dumps(info))
        print(i, info, flush=True)

def summary():
    p = np.zeros((N, C))
    sim = np.zeros((N, C))
    info = []
    for i, (_, h, tr, te) in enumerate(F):
        z = np.load(D / f'dyn{i}.npz')
        p[te] = z['scores']
        sim[te] = z['initial']
        info.append(json.loads((D / f'dyn{i}.json').read_text()))
    rows = {}
    for name, v in [('dynamic', p), ('equal', sim)]:
        m = evaluate(np.arange(N), v)
        rows[name] = m
        print(name, [int(m[v, 0].sum()) for v in [np.ones(N, bool), active, multi]], int(m[~active, 1].sum()), int(m[:, 2].sum()))
    print('rounding', np.any(rows['equal'] != np.load(D / 'routes.npz')['equal'][:, :4], axis=1).sum())
    np.savez_compressed(D / 'dynamic.npz', **rows)
    (D / 'dynamic.json').write_text(json.dumps(info, indent=1))
if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3:
        main(*map(int, sys.argv[1:]))
    else:
        summary()
