"""Reconstruct the inner decisions, replay all temporal states and check held-out edge support."""
from support import *
from flow import experiments, flags, policies, inner_choices, reduced, prior, links, ranks

def recover(n):
    rows, o = json.loads(gzip.decompress((ROOT / ('flow_' + n + '.gz')).read_bytes()))
    assert len(rows) == len(F) and set(o) == set(policies)
    extra = {k: [None] * N for k in inner_choices}
    new_mask = np.zeros(N, bool)
    edge_count = 0
    for no, (src, h, tr, te) in enumerate(F):
        rec = rows[no]
        assert rec['method'] == n and rec['fold'] == no
        ix, removed = reduced(tr, n)
        assert rec['train'] == len(ix) and rec['removed'] == removed and (rec['test'] == len(te))
        graph = rec['outer_graph']
        assert np.array_equal(graph['earlier'], prior[ix].sum(0))
        assert np.array_equal(graph['makes_visible'], links[ix].sum(0))
        counts = np.asarray(graph['earlier'])
        edge_count += int(np.count_nonzero((np.asarray(graph['makes_visible']) >= 3) & (counts > counts.T)))
        new_mask[te] = novel(ix, te)
        for rule in inner_choices:
            candidates = [k for k in policies if k != 'reverse']
            chosen = max(candidates, key=lambda s: ranks(rec['scores'][s], rule))
            assert chosen == rec['choices'][rule]
            for r in te:
                extra[rule][r] = o[chosen][r]
    assert np.all(new_mask[new]) and np.all(new_mask[flags[n]])
    for p in o.values():
        rowcheck(p)
    return (rows, o | extra, new_mask, edge_count)

def hit_stats(z, mask):
    rows = np.flatnonzero((z[:, 0] == 1) & mask)
    return dict(hits=len(rows), accounts=len(set(g[rows])), tasks=len(set(q[rows])), teachers=[int(sum(t[rows] == s)) for s in teachers], patterns=len(set((patterns[r] for r in rows))))

def evaluate(n, possible, k):
    rows, o, local, edges = recover(n)
    edge_mask = flags[n]
    key_set = new & edge_mask
    z = {nm: stats_matrix(p) for nm, p in o.items()}
    scores = {}
    examples = set()
    edge_examples = set()
    for nm, a in z.items():
        hit = a[:, 0].astype(bool)
        calls = a[:, 1]
        assert np.all(possible[hit])
        examples.update(np.flatnonzero(hit & new))
        edge_examples.update(np.flatnonzero(hit & key_set))
        scores[nm] = dict(total=int(hit.sum()), multi=int((hit & multi).sum()), active=int((hit & active).sum()), false=int(((calls > 0) & ~active).sum()), calls=int(calls.sum()), net=float(hit.sum() - calls.sum() / 16), local=hit_stats(a, local), prior_novel=hit_stats(a, new), edge=hit_stats(a, edge_mask), both=hit_stats(a, key_set), teacher=[int(hit[t == s].sum()) for s in teachers], novel_ids=np.flatnonzero(hit & new).tolist(), edge_ids=np.flatnonzero(hit & edge_mask).tolist())
    baseline = stats_matrix(load_policy('atom' if n == 'intact' else 'drop0atom'))
    comparisons = {x + '-' + y: compare(z[x], z[y]) for x, y in [('base40', 'reverse'), ('skip40', 'base40')]}
    if n in ('intact', 'identity_item'):
        for m in ('base40', 'selected', 'price', 'transfer'):
            comparisons[m + '-autoregressive'] = compare(z[m], baseline)
        if n == 'intact':
            macro = np.load(ROOT.parent / 'organic' / 'corrected.npz')['1.0'][:, [0, 2]].astype(int)
            for m in ('selected', 'price', 'transfer'):
                comparisons[m + '-macro'] = compare(z[m], macro)
    support_counts = {label: groups(mask) for label, mask in [('edge', edge_mask), ('both', key_set), ('edge_possible', edge_mask & possible), ('both_possible', key_set & possible), ('local', local), ('local_possible', local & possible)]}
    counts = dict(removed=[r['removed'] for r in rows], num_dependencies=edges, picks={rule: dict(collections.Counter((r['choices'][rule] for r in rows))) for rule in inner_choices})
    return dict(group=support_counts, training=counts, scores=scores, comparisons=comparisons, diagnostic_rows=describe(sorted(examples), k), edge_novel=sorted(map(int, edge_examples)))

def report():
    _, possible = json.loads(gzip.decompress((ROOT / 'bound.gz').read_bytes()))
    k = support()
    output = {}
    for n in experiments:
        data = evaluate(n, np.array(possible, bool), k)
        output[n] = data
        print(n, 'edge', data['group']['edge']['blocks'], 'reachable', data['group']['edge_possible']['blocks'], flush=True)
        for name, scores in data['scores'].items():
            print(name, scores['total'], scores['multi'], scores['calls'], scores['prior_novel']['hits'], scores['edge']['hits'], scores['edge']['accounts'], scores['both']['hits'], flush=True)
    (ROOT / 'flow.json').write_text(json.dumps(output, separators=(',', ':')))
if __name__ == '__main__':
    report()
