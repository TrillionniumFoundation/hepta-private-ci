"""Next-tool vs a compositional continue-list decision, with grouped validation."""
from atoms import *
from sklearn.ensemble import ExtraTreesClassifier
from dataclasses import dataclass

@dataclass(frozen=True)
class Policy:
    repeat: str
    threshold: float
    weights: float
# For the shared continuation learner the last class refers to the last emitted tool type.
policies = [Policy('atom', 1.0, 1.0), Policy('ban', 1.0, 1.0), Policy('typed', 1.0, 1.0), Policy('typed', 1.0, 1.5), Policy('typed', 1.0, 0.6), Policy('typed', 1.3, 1.0), Policy('typed', 0.7, 1.0), Policy('typed', 1.0, 2.5)]
names = ['atom', 'ban', 'typed', 'favor', 'short', 'safe', 'active', 'expand']
Xall, ids, Y, raw_stats = build()

def fit(tr, seed):
    rows = np.isin(ids, tr)
    slots = Xall[rows]
    op = Y[rows]
    prev = slots[:, 1].astype(int)
    X = np.column_stack([expanded[ids[rows]], slots])
    models = {}
    for mode, y in [('atom', op), ('typed', np.where((op > 0) & (prev == op), R, op))]:
        mod = ExtraTreesClassifier(n_estimators=32, max_depth=19, min_samples_leaf=5, max_features=29, n_jobs=1, random_state=seed).fit(X, y)
        models[mode] = mod
    return models

def run(models, te, selected=None):
    plan = {name: {} for name in names if selected is None or name in selected}
    eps = np.unique(dialog[te])
    # At each step each model only receives the states of the policies which use it.
    for typ, routes in [('atom', [0, 1]), ('typed', list(range(2, len(policies))))]:
        routes = [r for r in routes if names[r] in plan]
        mod = models[typ]
        pending = [(int(B[e]), int(B[e] + nrows[e]), j0, {}, []) for e in eps for j0 in routes]
        while pending:
            candidates = [induced(mem, r) for r, _, _, mem, prefix in pending]
            features = np.array([feature(turn[0], turn[4], a) for turn, a in zip(pending, candidates)], 'f')
            X = np.column_stack([expanded[[s[0] for s in pending]], features])
            P = np.zeros((len(X), R + 1))
            P[:, mod.classes_] = mod.predict_proba(X)
            batch = []
            for ix, (r, end, j0, mem, prefix) in enumerate(pending):
                p = policies[j0]
                last = prefix[-1][0] if prefix else 0
                choice = P[ix, :R].copy()
                choice[0] *= p.threshold
                if last:
                    if p.repeat == 'typed':
                        choice[last] += p.weights * P[ix, R]
                    elif p.repeat == 'ban':
                        choice[last] = 0
                slots = candidates[ix]
                while True:
                    j = int(np.argmax(choice))
                    if j == 0:
                        break
                    arg = next((v for v in slots[j] if (j, v) not in prefix), None)
                    if arg is not None:
                        break
                    choice[j] = -1.0
                if j and len(prefix) < 32:
                    execute(mem, r, j, arg)
                    prefix.append((j, arg))
                    batch.append((r, end, j0, mem, prefix))
                else:
                    plan[names[j0]][r] = [[T[symbols[u]], list(v) if isinstance(v, tuple) else v] for u, v in prefix]
                    if r + 1 < end:
                        batch.append((r + 1, end, j0, mem, []))
            pending = batch
    for result in plan.values():
        assert set(result) == set(te)
    return plan

def metrics(tr, te, outputs):
    new = novel(tr, te)

    def one(z):
        hit = np.array([z[j] == gold[j] for j in te])
        called = np.array([len(z[j]) for j in te])
        return [int(hit.sum()), int((hit & active[te]).sum()), int((hit & multi[te]).sum()), int((~active[te] & (called > 0)).sum()), int(called.sum()), int((hit & new).sum())]
    return {k: one(v) for k, v in outputs.items()}

def fold(no):
    src, h, tr, te = F[no]
    # Fixed training-only split: predict a teacher and an account fold not used by the inner teacher learner.
    other = [s for s in teachers if s != src][h % 3]
    val_fold = (h + 1) % 5
    ix = tr[(K[tr] != val_fold) & (t[tr] != other)]
    ev = tr[(K[tr] == val_fold) & (t[tr] == other)]
    for a in [t, g, q]:
        assert not set(a[ix]) & set(a[ev])
    valid = metrics(ix, ev, run(fit(ix, no + 12147), ev))

    def quality(s):
        z = valid[s]
        return (z[0], -z[4])

    def net(s):
        z = valid[s]
        return (16 * z[0] - z[4], z[0])
    best = max(names, key=quality)
    budget = max(names, key=net)
    outputs = run(fit(tr, no + 29543), te)
    result = {n: [z[r] for r in te] for n, z in outputs.items()}
    return (dict(no=no, test_teacher=src, test_fold=h, test_size=len(te), train=len(tr), inner=len(ix), validation=len(ev), inner_test_teacher=other, inner_test_fold=val_fold, stats=valid, best=best, budget=budget), result)

def run_shard(start, step):
    for no in range(start, 20, step):
        val, output = fold(no)
        (ROOT / f'temp{no}.gz').write_bytes(gzip.compress(json.dumps([val, output], separators=(',', ':')).encode(), mtime=0))
        print('complete', no, flush=True)

def collect():
    # Outer labels are used here only after every prediction and inner choice has been frozen.
    bundles = [json.loads(gzip.decompress((ROOT / f'temp{no}.gz').read_bytes())) for no in range(20)]
    allnames = names + ['best', 'budget']
    allout = {n: [None] * N for n in allnames}
    meta = []
    mask = np.zeros(N, bool)
    for no, (row, output) in enumerate(bundles):
        src, h, tr, te = F[no]
        meta.append(row)
        mask[te] = novel(tr, te)
        for n in allnames:
            for i, a in zip(te, output[row.get(n, n)], strict=True):
                allout[n][i] = a
    (ROOT / 'choices.json').write_text(json.dumps(dict(splits=meta, data=raw_stats), indent=1))
    assert mask.sum() == 985
    for key, val in allout.items():
        assert not any((q is None for q in val))
        path = ROOT / (key + '.json.gz')
        path.write_bytes(gzip.compress(json.dumps(val, separators=(',', ':')).encode(), mtime=0))
    print('done')
if __name__ == '__main__':
    if len(sys.argv) == 3:
        run_shard(*map(int, sys.argv[1:]))
    else:
        collect()
