"""Aggregate outer predictions, paired uncertainty and decision-level disagreements."""
from train import *

def normprog(y):
    return tuple((v for op, sub in itertools.groupby((a for a, _ in y)) for v in folded(op, list(sub))))

def folded(op, v):
    return ['*' + op] if len(v) > 1 and op in ('get_order_details', 'get_reservation_details') else v

def novelty():
    support = [normprog(x) for x in gold]
    new = np.zeros(N, bool)
    for src, h, tr, te in F:
        allowed = set((support[z] for z in tr))
        new[te] = [support[z] not in allowed for z in te]
    assert int(new.sum()) == 985
    return new
novel = novelty()

def describe(m, edges=None):
    out = dict(n=N, hit=int(m[:, 0].sum()), activated=int(m[:, 1].sum()), nonempty=int(m[active, 0].sum()), multi=int(m[multi, 0].sum()), false=int(m[~active, 1].sum()), calls=int(m[:, 2].sum()), new=int(m[novel, 0].sum()), by_teacher=[int(m[t == a, 0].sum()) for a in teachers], by_domain=[int(m[d == a, 0].sum()) for a in ('airline', 'retail')], by_account_hurt_empty=int((np.bincount(acc, weights=m[:, 0] - ~active) < 0).sum()))
    if edges is not None:
        out.update(edges=int(edges.sum()), net=float((64 * m[:, 0].astype(int) - 4 * m[:, 2] - edges).sum() / 64))
    return out
groups = len(set(g))
allrows = np.ones(N, bool)
boot = np.random.default_rng(381304).multinomial(groups, np.full(groups, 1 / groups), size=10000)

def paired(m, n, mask=allrows):
    delta = (m[mask, 0] - n[mask, 0]).astype(int)
    ix = acc[mask]
    x = np.bincount(ix, weights=delta, minlength=groups)
    z = np.bincount(ix, minlength=groups)
    reps = boot @ x / (boot @ z)
    return dict(net=int(delta.sum()), wins=int((delta > 0).sum()), losses=int((delta < 0).sum()), better_users=int((x > 0).sum()), worse_users=int((x < 0).sum()), pp=100 * float(delta.mean()), interval=(np.quantile(reps, [0.025, 0.975]) * 100).tolist())

def collect():
    lean = np.load(D / 'routes.npz')
    full = np.load(D / 'cross.npz')
    results = {k: lean[k] for k in lean.files}
    results['R12'] = np.load(D / 'reference.npz')['baseline']
    results['raw'] = np.load(D / 'dynamic.npz')['dynamic']
    results['shadow'] = np.load(D / 'ceiling.npz')['posterior']
    results.update({f'viable{x}': y for x, y in np.load(D / 'corrected.npz').items()})
    results.update({f'cross{x}': y for x, y in full.items()})
    results.update({f'gate_{x}': y for x, y in np.load(D / 'gate.npz').items()})
    results.update(dict(np.load(D / 'terminal.npz').items()))
    stats = {}
    for key, m in results.items():
        if key in ('R12', 'shadow'):
            edges = None
        elif key in lean.files:
            edges = pop[m[:, 4]] if key != 'pooled' else np.ones(N, int)
        elif key.startswith('crossout'):
            edges = np.full(N, 2)
        elif key.startswith('gate_'):
            edges = m[:, 4]
        else:
            edges = np.full(N, 3)
        stats[key] = describe(m, edges)
    compare = {}
    for x in ['tree', 'raw', 'viable1.0', 'crossfull', 'gate_union', 'gate_uncertain', 'extension1']:
        compare[x] = {y: {z: paired(results[x], results[y], mask) for z, mask in [('all', allrows), ('nonempty', active), ('multi', multi), ('empty', ~active)]} for y in ['equal', 'single', 'post_hit', 'pooled', 'R12', 'raw', 'viable1.0']}
    for j2 in range(3):
        l = str(j2)
        for a, b in [('rewire', 'drop'), ('rewire', 'remain'), ('crossout', 'remain'), ('crossout', 'rewire')]:
            compare[a + l + ':' + b + l] = {z: paired(results[a + l], results[b + l], mask) for z, mask in [('all', allrows), ('nonempty', active), ('multi', multi)]}
    U = json.loads((D / 'trees.json').read_text())
    seen = np.load(D / 'ceiling.npz')['possible'].astype(bool)
    for key, m in results.items():
        if key.startswith('extension'):
            continue
        assert not m[~seen, 0].any()
    graph = dict(splits=sum((len(r['plan']['tree'][1]) > 1 for r in U)), depth2=sum((len(r['plan']['tree'][1]) > 1 and any((len(u) > 1 for u in r['plan']['tree'][1][1:])) for r in U)), masks={str(i): int(np.sum(lean['tree'][:, 4] == i)) for i in range(1, 15)}, costly=int(np.sum(pop[lean['tree'][:, 4]] > 1)))
    ceiling = dict(possible=int(seen.sum()), unsupported=int((~seen).sum()), viable_nonempty=int((seen & active).sum()), possible_multi=int((seen & multi).sum()), possible_novel=int((seen & novel).sum()), all_novel=int(novel.sum()))
    file = dict(conditions=graph, ceiling=ceiling, summary=stats, comparisons=compare)
    (D / 'summary.json').write_text(json.dumps(file, indent=1, ensure_ascii=False))
    print(graph, ceiling)
    for x, y in stats.items():
        print(x, ' '.join((str(y.get(k, '-')) for k in ['hit', 'nonempty', 'multi', 'false', 'calls', 'edges', 'net', 'new'])))
if __name__ == '__main__':
    collect()
