"""No expert trained on a calibration target's own source can propose to its calibrator."""
from corrected import *
SYMS = 'ENOURPHD'
slots = np.array([[[len(o[j].get(s, [])) for s in SYMS] for j in (1, 2)] for o in obs], dtype='f')

def add_inputs(s, ids):
    a, x = rank_inputs(s, ids)
    kinds = np.zeros((C, len(SYMS) + 2), 'f')
    for c, z in enumerate(grammar[:-1]):
        m = z[:1].upper()
        for r, b in enumerate(SYMS):
            kinds[c, r] = m == 'I' and b in 'EN' or (m in ('C', 'A') and b in 'OR') or (m != '' and m == b)
        kinds[c, -2] = any((v.islower() for v in z))
        kinds[c, -1] = m == 'I'
    flat = a.ravel()
    k0 = kinds[flat]
    slots0 = slots[ids].repeat(a.shape[1], axis=0)
    cov = (slots0 * k0[:, None, :len(SYMS)]).sum(2)
    return (a, np.column_stack([x, k0, cov, np.minimum(slots0.reshape(len(x), -1), 3)]).astype('f'))

def fit_cross(h, mask):
    # All training paths omit the held-out accounts and use only the currently enrolled teachers.
    sources = np.array(teachers)[bits & mask > 0]
    S = np.load(D / f'tmp{h}.npy', mmap_mode='r')
    tr = np.flatnonzero((K != h) & (srcbit & mask > 0))
    te = np.flatnonzero((K == h) & (srcbit & mask == 0))
    assert not set(t[tr]) & set(t[te]) and (not set(g[tr]) & set(g[te]))
    samples = []
    stats = dict(fold=h, mask=mask, sources=sources.tolist(), train=len(tr), test=len(te), training_calls=0, valid=0, positive=0)
    for target in sources:
        rows = tr[t[tr] == target]
        sub = np.isin(teachers, sources[sources != target])
        assert not set(t[rows]) & set(np.array(teachers)[sub])
        x = S[rows][:, sub]
        aa, V = add_inputs(x, rows)
        y, calls, _ = viable_label(x, rows, aa)
        ok = y >= 0
        samples.append((V[ok], y[ok]))
        stats['training_calls'] += calls
        stats['valid'] += int(ok.sum())
        stats['positive'] += int(y[ok].sum())
    m = ExtraTreesClassifier(n_estimators=24, max_depth=18, min_samples_leaf=8, max_features=18, random_state=18941 + 16 * h + int(mask), n_jobs=1).fit(*(np.concatenate(v) for v in zip(*samples)))
    stats['nodes'] = sum((v.tree_.node_count for v in m.estimators_))
    score = np.zeros((len(te), C))
    scores = []
    comp = 0
    for omitted in sources:
        avail = np.isin(teachers, sources[sources != omitted])
        J, T = add_inputs(S[te][:, avail], te)
        q = m.predict_proba(T)[:, 1].reshape(J.shape)
        preds = np.zeros_like(score)
        preds[np.arange(len(te))[:, None], J] = q
        score += preds
        scores.append(preds)
        comp += int(m.decision_path(T)[0].nnz) - len(T) * len(m.estimators_)
    stats['comparisons'] = comp
    score /= len(sources)
    result = evaluate(te, score)
    # Count the unconstrained agreements before the runtime feasibility filter.
    stats['single_agreement'] = int(np.all([np.argmax(z, axis=1) == np.argmax(score, axis=1) for z in scores], axis=0).sum())
    return (te, result, stats)
tasks = [(h, m) for h in range(5) for m in range(1, 15) if pop[m] in (2, 3)]

def run_cluster(start, step):
    for h, m in tasks[start::step]:
        te, result, stats = fit_cross(h, m)
        np.savez_compressed(D / f'pair{h}_{m}.npz', indices=te, rr=result)
        (D / f'pair{h}_{m}.json').write_text(json.dumps(stats))
        print(h, m, stats, flush=True)

def collect():
    R = {v: np.zeros((N, 4), 'i2') for v in ['full', 'out0', 'out1', 'out2']}
    counts = []
    for h, m in tasks:
        z = np.load(D / f'pair{h}_{m}.npz')
        for b, ii in enumerate(z['indices']):
            if pop[m] == 3:
                key = 'full'
            else:
                old = 15 ^ srcbit[ii]
                cut = old ^ m
                key = 'out' + str(list(bits[bits & old > 0]).index(cut))
            R[key][ii] = z['rr'][b]
        counts.append(json.loads((D / f'pair{h}_{m}.json').read_text()))
    for q, z in R.items():
        print(q, [int(z[v, 0].sum()) for v in [np.ones(N, bool), active, multi]], int(z[~active, 1].sum()), int(z[:, 2].sum()))
    (D / 'cross.json').write_text(json.dumps(counts, indent=1))
    np.savez_compressed(D / 'cross.npz', **R)
if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3:
        run_cluster(*map(int, sys.argv[1:]))
    else:
        collect()
