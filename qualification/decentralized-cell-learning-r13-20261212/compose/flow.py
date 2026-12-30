"""Independent tool counts with learned precedence and observed data dependencies."""
from atoms import *

def codes(y):
    return [symbols.index(inverse[tool]) if tool in inverse else -1 for tool, _ in y]
Y = [codes(y) for y in gold]
V = np.array([[a.count(j) for j in range(1, R)] for a in Y], int)

def visible(r):
    return [len(z) for z in induced({}, r)] + [len(obs[r][1].get(j, [])) for j in symbols[1:]]
X = np.column_stack((expanded, np.array([visible(r) for r in range(N)], 'f')))

def order(y):
    return list(dict.fromkeys((j for j in y if j > 0)))

def has_type(y, left, right):
    return any((symbols[x] in left and symbols[y] in right for x, y in itertools.pairwise(y) if x > 0 and y > 0))
experiments = {'intact': ('', ''), 'identity_item': ('NE', 'OR'), 'identity_user': ('NE', 'U'), 'user_item': ('U', 'OR'), 'item_leaf': ('OR', 'PH'), 'item_item': ('OR', 'OR')}
flags = {n: np.array([has_type(y, *pair) for y in Y]) for n, pair in experiments.items()}
policies = {k + str(th): (th / 100, k) for k in ('base', 'skip') for th in (15, 25, 40, 55)}
policies['reverse'] = (0.4, 'reverse')
inner_choices = ['selected', 'price', 'transfer']

def reduced(tr, n):
    gone = np.unique(dialog[tr[flags[n][tr]]])
    ix = tr[~np.isin(dialog[tr], gone)]
    assert nrows[np.unique(dialog[ix])].sum() == len(ix) and (not any(flags[n][ix]))
    return (ix, len(gone))

def evidence():
    # Precompute only per-dialogue statistics. Fit always sums over its own complete training dialogues.
    before = np.zeros((N, R, R), np.int8)
    provides = np.zeros_like(before)
    for e in ep:
        m = {}
        for r in range(e[5], e[5] + e[6]):
            for a, b in itertools.combinations(order(Y[r]), 2):
                before[r, a, b] = 1
            for off, (j, (_, raw)) in enumerate(zip(Y[r], gold[r])):
                v = canonical(raw)
                items = induced(m, r)
                if j < 1 or v not in items[j]:
                    break
                execute(m, r, j, v)
                after = induced(m, r)
                for b in set(Y[r][off + 1:]):
                    if b > 0 and (not items[b]) and after[b]:
                        provides[r, j, b] = 1
    return (before, provides)
prior, links = evidence()

def fit(tr, te, seed):
    from sklearn.ensemble import ExtraTreesClassifier
    mod = ExtraTreesClassifier(n_estimators=40, max_depth=18, min_samples_leaf=4, max_features=29, random_state=seed, n_jobs=1).fit(X[tr], V[tr])
    pred = mod.predict_proba(X[te])
    prob = np.zeros((len(te), R))
    qty = np.zeros((len(te), R), int)
    for j, (cls, z) in enumerate(zip(mod.classes_, pred), start=1):
        extra = cls > 0
        if any(extra):
            prob[:, j] = z[:, extra].sum(1)
            qty[:, j] = cls[extra][z[:, extra].argmax(1)]
    counts = prior[tr].sum(0)
    gains = links[tr].sum(0)
    preference = (counts - counts.T) / (counts + counts.T + 2)
    graph = (gains >= 3) & (preference > 0)
    audit = dict(rows=len(tr), earlier=counts.tolist(), makes_visible=gains.tolist())
    return (prob, qty, preference, graph, audit)

def decode(te, model, variant):
    prob, qty, preference, graph, report = model
    threshold, rule = policies[variant]
    if rule == 'reverse':
        preference = -preference
    plans = []
    for ix, r in enumerate(te):
        if B[dialog[r]] == r:
            m = {}
        wanted = qty[ix].copy()
        wanted[prob[ix] < threshold] = 0
        path = []
        used = set()
        while len(path) < 32 and np.any(wanted):
            candidates = induced(m, r)
            todo = list(np.flatnonzero(wanted))
            available = {}
            for j in todo:
                arg = next((a for a in candidates[j] if (j, a) not in used), None)
                if arg is not None:
                    available[j] = arg
            if not available:
                break
            # Prefer a tool that the training group usually executes before other pending actions.
            j = max(available, key=lambda a: (sum((preference[a, b] for b in todo)), prob[ix, a], -a))
            if rule == 'skip' and any((graph[j, b] for b in available)):
                wanted[j] = 0
                continue
            a = available[j]
            used.add((j, a))
            execute(m, r, j, a)
            wanted[j] -= 1
            path.append([T[symbols[j]], list(a) if isinstance(a, tuple) else int(a)])
        plans.append(path)
    return plans

def metrics(te, z, new):
    calls = sum(map(len, z))
    hit = np.array([gold[r] == a for r, a in zip(te, z, strict=True)])
    return (int(hit.sum()), calls, int((hit & new).sum()))

def study(no, n):
    src, h, tr, te = F[no]
    ix, removed = reduced(tr, n)
    other = [s for s in teachers if s != src][h % 3]
    val_fold = (h + 1) % 5
    inner = ix[(K[ix] != val_fold) & (t[ix] != other)]
    ev = ix[(K[ix] == val_fold) & (t[ix] == other)]
    for a in [t, g, q]:
        assert not set(a[inner]) & set(a[ev])
    model = fit(inner, ev, 10979 + no)
    vnew = novel(inner, ev)
    valid = {k: metrics(ev, decode(ev, model, k), vnew) for k in policies if k != 'reverse'}
    # Explicitly exclude the reverse-order negative control from all model selection.
    chosen = {rule: max(valid, key=lambda k: ranks(valid[k], rule)) for rule in inner_choices}
    outer = fit(ix, te, 121319 + no)
    allout = {k: decode(te, outer, k) for k in policies}
    log = dict(method=n, fold=no, removed=removed, inner=len(inner), validation=len(ev), train=len(ix), test=len(te), scores=valid, choices=chosen, outer_graph=outer[-1])
    return (log, allout)

def ranks(score, rule):
    h, c, m = score
    price = 16 * h - c
    return {'selected': (h, -c), 'price': (price, h), 'transfer': (m, price, h)}[rule]

def run_one(n):
    rows = []
    out = {k: [None] * N for k in policies}
    for no in range(20):
        rec, y = study(no, n)
        rows.append(rec)
        for k, p in y.items():
            for r, z in zip(F[no][-1], p, strict=True):
                out[k][r] = z
        print(n, no, flush=True)
    assert all((all((z is not None for z in p)) for p in out.values()))
    (ROOT / ('flow_' + n + '.gz')).write_bytes(gzip.compress(json.dumps([rows, out], separators=(',', ':')).encode(), mtime=0))
if __name__ == '__main__':
    for n in list(experiments)[int(sys.argv[1])::int(sys.argv[2])]:
        run_one(n)
