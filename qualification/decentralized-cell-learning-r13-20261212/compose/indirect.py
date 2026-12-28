"""Remove full co-occurrences and test indirect ordering and local input statistics."""
from flow import *
from collections import Counter
scenarios = ['intact', 'identity_item', 'block', 'dialogue']

def family(y, which):
    return any((j > 0 and symbols[j] in which for j in y))
idn = np.array([family(y, 'NE') for y in Y])
item = np.array([family(y, 'OR') for y in Y])
flags['block'] = idn & item
mixed = np.intersect1d(dialog[idn], dialog[item])
flags['dialogue'] = np.isin(dialog, mixed)
assert np.all(flags['block'][flags['identity_item']]) and np.all(flags['dialogue'][flags['block']])
# Domain, first visible user message, current counts and all visible counts of one tool's own inputs.

def direct(r, j):
    sym = symbols[j]
    key = {'C': 'O', 'D': 'R'}.get(sym, sym)
    n = len(obs[r][1].get(key, []))
    if sym == 'H':
        n *= len(obs[r][1].get('D', []))
    return (dom[r], B[dialog[r]] == r, n, len(induced({}, r)[j]))
keys = [[direct(r, j) for r in range(N)] for j in range(R)]
levels = (15, 25, 40, 55)
names = {k + str(th): (k, th) for k in ('global', 'local', 'partial', 'path', 'noskip', 'invert') for th in levels}

def smooth(tr, te, global_model):
    p, q, order, graph, log = global_model
    f = p.copy()
    c = q.copy()
    changed = 0
    for j in range(1, R):
        bins = collections.defaultdict(Counter)
        for r in tr:
            bins[keys[j][r]][int(V[r, j - 1])] += 1
        parent = np.bincount(V[tr, j - 1]) / len(tr)
        for ix, r in enumerate(te):
            key = keys[j][r]
            if not key[2] or not key[3]:
                continue
            row = bins[key]
            if not row or len(parent) < 2:
                continue
            v = (np.array([row[z] for z in range(len(parent))]) + 5 * parent) / (sum(row.values()) + 5)
            if v[1:].sum() > p[ix, j]:
                f[ix, j] = v[1:].sum()
                c[ix, j] = 1 + np.argmax(v[1:])
                changed += 1
    return ((f, c, order, graph, log), changed)

def transit(model):
    _, _, order, graph, log = model
    reach = graph.copy()
    for u in range(R):
        reach |= reach[:, u, None] & reach[u, None, :]
    counts = np.asarray(log['earlier'])
    infer = reach & ~reach.T & (counts + counts.T == 0)
    assert not np.any(infer & infer.T)
    return infer

def adapted(model, local, edges, k):
    # Keep probability and ordering transformations separate.
    p, q, order, graph, log = model if k in ('global', 'partial') else local
    if k in ('path', 'partial', 'noskip', 'invert'):
        order = order + (edges.astype(float) - edges.T.astype(float)) * (-1 if k == 'invert' else 1)
    return (p, q, order, graph, log)

def infer(ix, te, seed):
    model = fit(ix, te, seed)
    local, n = smooth(ix, te, model)
    inferred = transit(model)

    def solve(config):
        k, th = config
        m = adapted(model, local, inferred, k)
        key = ('base' if k == 'noskip' else 'skip') + str(th)
        return decode(te, m, key)
    plans = {name: solve(config) for name, config in names.items()}
    return (plans, dict(changed=n, inferred=inferred.astype(int).tolist(), data=model[-1]))

def fold(no, n):
    src, h, tr, te = F[no]
    ix, gone = reduced(tr, n)
    src2 = [s for s in teachers if s != src][h % 3]
    hold = (h + 1) % 5
    sub = ix[(t[ix] != src2) & (K[ix] != hold)]
    ev = ix[(t[ix] == src2) & (K[ix] == hold)]
    for a in [g, q, t]:
        assert not set(a[ev]) & set(a[sub])
    assert nrows[np.unique(dialog[sub])].sum() == len(sub)
    inner, _ = infer(sub, ev, 10979 + no)
    z = novel(sub, ev)
    valid = {k: metrics(ev, a, z) for k, a in inner.items() if not k.startswith('invert')}
    chosen = {r: max(valid, key=lambda k: ranks(valid[k], r)) for r in inner_choices}
    o, details = infer(ix, te, 121319 + no)
    return (o, dict(fold=no, scenario=n, train=len(ix), removed=gone, validation=len(ev), inner=len(sub), valid=valid, chosen=chosen, details=details))

def train_case(n):
    out = {k: [None] * N for k in names}
    log = []
    for no in range(20):
        plans, info = fold(no, n)
        log.append(info)
        for key, plan in plans.items():
            for r, a in zip(F[no][-1], plan, strict=True):
                out[key][r] = a
        print(n, no, flush=True)
    assert all((all((p is not None for p in a)) for a in out.values()))
    (ROOT / ('indirect_' + n + '.gz')).write_bytes(gzip.compress(json.dumps([log, out], separators=(',', ':')).encode(), mtime=0))
if __name__ == '__main__':
    for n in scenarios[int(sys.argv[1])::int(sys.argv[2])]:
        train_case(n)
