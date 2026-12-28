"""Novelty support, historical task overlap. Recompute paired account and nested-task statistics."""
from bound import *
from data import i, raw, vec
# Four old R12 exact-hit ids only, to identify any overlap with earlier results.
# The archived source JSON is not needed to reproduce any of the new experiments.
legacy = [2208, 2228, 2671, 2832]
source = 'edc0876110cfc4078e3589f528d84a52c81c02b590d471128cb110f3d44c0c1a'

def tokens(y):
    return tuple((u for u, _ in y))

def edge(y):
    return any((inverse.get(a) in ('N', 'E') and inverse.get(b) in ('O', 'R') for a, b in itertools.pairwise(tokens(y))))

def windows(rows):
    z = collections.Counter()
    for row in rows:
        for start in range(len(row)):
            for end in range(start + 1, len(row) + 1):
                z[row[start:end]] += 1
    return z

def support():
    np_ok = np.zeros(N, bool)
    ordinary, canon, prefix, all_pairs, ppairs, fold_num = np.zeros((6, N), int)
    symbolic = [tokens(y) for y in gold]
    _, row_ids, target, stats = build()
    trained = [[] for _ in gold]
    for r, y in zip(row_ids, target):
        if y:
            trained[r].append(T[symbols[y]])
    trained = list(map(tuple, trained))
    mask = np.array([edge(y) for y in gold])
    desc = json.loads((ROOT / 'exclusion.json').read_text())
    for no, (src, h, tr, te) in enumerate(F):
        for a in (t, g, q, i, raw, vec, dialog):
            assert not set(a[tr]) & set(a[te])
        for ix in [tr, te]:
            assert nrows[np.unique(dialog[ix])].sum() == len(ix)
        removed = set(dialog[tr[mask[tr]]])
        reduced = tr[~np.isin(dialog[tr], list(removed))]
        assert not any(mask[reduced])
        assert desc[no] == dict(fold=no, removed=len(removed), removed_blocks=len(tr) - len(reduced), kept=len(reduced), test=len(te))
        train_all = windows((symbolic[r] for r in tr))
        collapsed = windows((patterns[r] for r in tr))
        train_prefix = windows((trained[r] for r in tr))
        for r in te:
            tail = symbolic[r]
            fold_num[r] = no
            np_ok[r] = all((op in inverse and a is not None for op, a in gold[r]))
            if new[r]:
                ordinary[r] = train_all[tail]
                canon[r] = collapsed[patterns[r]]
                prefix[r] = train_prefix[tail]
                all_pairs[r] = int(all((train_all[x] > 0 for x in itertools.pairwise(tail))))
                ppairs[r] = int(all((train_prefix[x] > 0 for x in itertools.pairwise(tail))))
    assert len(set(g)) == 87 and all((len(set(g[q == task])) == 1 for task in set(q)))
    assert np.array_equal(internal_pairs, composed & (all_pairs > 0))
    assert len(set(g[legacy])) == 1 and len(set(q[legacy])) == 1
    assert all(new[legacy])
    return dict(known=np_ok, raw_count=ordinary, normalized_count=canon, fit_count=prefix, all_pairs=all_pairs, trained_pairs=ppairs, fold=fold_num, edge=mask)

def groups(rows):
    r = np.flatnonzero(rows)
    return dict(blocks=len(r), accounts=len(set(g[r])), tasks=len(set(q[r])), dialogues=len(set(dialog[r])), patterns=len(set((patterns[i0] for i0 in r))), teachers={s: int(sum(t[r] == s)) for s in teachers})

def load_policy(key):
    return json.loads(gzip.decompress((ROOT / (key + '.json.gz')).read_bytes()))

def stats_matrix(p):
    return np.array([(y == a, len(a)) for a, y in zip(p, gold, strict=True)], int)

def errors(p, possible):
    eligible = np.zeros(N, bool)
    for e in ep:
        s = ()
        for r in range(e[5], e[5] + e[6]):
            eligible[r] = follow(s, r, gold[r]) is not None
            s = follow(s, r, p[r])
            assert s is not None
    assert not np.any(eligible & ~possible)
    exact = stats_matrix(p)[:, 0].astype(bool)
    right_tool = np.array([tokens(a) == tokens(y) for a, y in zip(p, gold)])
    abstain = np.array([not a for a in p])

    def one(subset):
        z = dict(impossible=int((~possible & subset).sum()), wrong_history=int((possible & ~eligible & subset).sum()), abstained=int((eligible & abstain & ~exact & subset).sum()), wrong_tools=int((eligible & ~abstain & ~right_tool & subset).sum()), matched=int((exact & subset).sum()))
        assert sum(z.values()) == subset.sum()
        z['right_tools_wrong_arguments_any_history'] = int((~exact & right_tool & subset).sum())
        return z
    return dict(all=one(np.ones(N, bool)), novel=one(new))

def bootstrap(cluster):
    # Same resampled clusters for every method. Measure probability differences per held-out row.
    _, idx = np.unique(cluster, return_inverse=True)
    n = int(idx.max()) + 1
    b = np.random.default_rng(7213).multinomial(n, np.full(n, 1 / n), size=10000)

    def interval(x, mask):
        denom = b @ np.bincount(idx, weights=mask)
        raw = b @ np.bincount(idx, weights=x * mask)
        return [round(z, 6) for z in np.quantile(raw[denom > 0] / denom[denom > 0], [0.025, 0.975]).tolist()]
    return interval
account = bootstrap(g)
task_bs = bootstrap(q)

def compare(z, w):
    diff = z - w
    hit = diff[:, 0]
    cost = diff[:, 1]
    net = hit - cost / 16

    def one(y, m):
        return dict(total=float(y[m].sum()), diff_per_block=round(y[m].mean().item(), 6), account_ci=account(y, m), task_ci=task_bs(y, m))
    all_mask = np.ones(N, bool)
    return dict(exact=one(hit, all_mask), multi=one(hit, multi), novel=one(hit, new), calls=one(cost, all_mask), net=one(net, all_mask), wins=int((hit > 0).sum()), losses=int((hit < 0).sum()), teachers={s: int(hit[t == s].sum()) for s in teachers}, account_wins=sum((int(hit[g == a].sum() > 0) for a in set(g))), account_losses=sum((int(hit[g == a].sum() < 0) for a in set(g))))

def describe(rows, k):

    def describe_single(r):
        return dict(row=int(r), teacher=t[r], task=q[r], account=g[r], dialog=int(dialog[r]), program=''.join((inverse.get(tool, '?') for tool, _ in gold[r])), **{key: int(z[r]) for key, z in k.items()})
    return [describe_single(r) for r in rows]

def run_support():
    k = support()
    known = k['known']
    edge = k['edge']
    opt, possible = json.loads(gzip.decompress((ROOT / 'bound.gz').read_bytes()))
    possible = np.array(possible, bool)
    verify(opt)
    bound_out = json.loads((ROOT / 'bound.json').read_text())
    for key, val in json.loads(json.dumps(count(opt))).items():
        assert bound_out[key] == val
    assert np.all(known[possible])
    estimates = dict(new=new, known=new & known, composed_known=composed & known, all_pairs_valid=composed & known & (k['trained_pairs'] == 1), no_raw_window=new & known & (k['raw_count'] == 0), no_norm_window=new & known & (k['normalized_count'] == 0), edge=edge, edge_novel=edge & new, edge_possible_novel=edge & new & possible, reachable=possible, reachable_novel=possible & new, reachable_mixed=possible & composed, reachable_absent_pair=possible & composed & (k['trained_pairs'] == 0), reachable_no_raw_window=possible & new & (k['raw_count'] == 0))
    analysis = {s: groups(m) for s, m in estimates.items()}
    kept = {}
    replay = {}
    any_hit = set()
    summary = json.loads((ROOT / 'evaluation.json').read_text())['policies']
    methods = {}
    for name, report in summary.items():
        p = load_policy(name)
        assert report == json.loads(json.dumps(count(p)))
        x = stats_matrix(p)
        assert np.all(possible[x[:, 0] == 1])
        methods[name] = x
        ids = np.flatnonzero(new & (x[:, 0] == 1))
        any_hit.update(ids)
        kept[name] = dict(edge_novel=int(sum(edge[ids])), edge_hits=int(x[edge, 0].sum()), missing_pairs=int(sum(k['trained_pairs'][ids] == 0)), no_raw_window=int(sum(k['raw_count'][ids] == 0)), no_norm_window=int(sum(k['normalized_count'][ids] == 0)), rows=ids.tolist(), net=float(x[:, 0].sum() - x[:, 1].sum() / 16))
        if name in ('atom', 'typed', 'expand', 'best', 'budget', 'ban'):
            replay[name] = errors(p, possible)
    assert not set(g[list(any_hit)]) & set(g[legacy])
    stability = {}
    for suffix in ('atom', 'typed', 'expand'):

        def ids(mode, j):
            return kept[(mode + str(j) if mode == 'drop' or j else '') + suffix]['rows']
        pooled = [set(ids('keep', j)) for j in range(3)]
        stability[suffix] = dict(kept=[ids('keep', j) for j in range(3)], drop=[ids('drop', j) for j in range(3)], all_three=sorted(set.intersection(*pooled)))
    refs = {}
    for nm, file, field in [('macro', 'corrected', '1.0'), ('single', 'routes', 'single'), ('posthoc', 'routes', 'post_hit')]:
        refs[nm] = np.load(ROOT.parent / 'organic' / (file + '.npz'))[field][:, [0, 2]].astype(int)
    diffs = {}
    for x, y in [('atom', 'macro'), ('atom', 'single'), ('atom', 'posthoc'), ('atom', 'ban'), ('expand', 'typed'), ('best', 'macro'), ('budget', 'macro')]:
        diffs[x + '-' + y] = compare(methods[x], (refs | methods)[y])
    report = dict(definitions=analysis, results=kept, error_partition=replay, legacy_source=source, legacy=describe(legacy, k), rows=describe(sorted(any_hit), k), seed_stability=stability, differences=diffs)
    print('Novel hit union for diagnosis only', groups(new & np.isin(np.arange(N), list(any_hit))))
    print('Legacy overlap excluded. Novel decomposition', replay['atom']['novel'])
    (ROOT / 'support.json').write_text(json.dumps(report, indent=1))
if __name__ == '__main__':
    run_support()
