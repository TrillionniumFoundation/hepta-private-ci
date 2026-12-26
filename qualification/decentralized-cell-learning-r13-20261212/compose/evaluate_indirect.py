"""Black-box prediction audit and edge co-occurrence checks for the stricter deletion experiments."""
from support import *
from indirect import scenarios, names, flags, idn, item, transit, prior, links, ranks, reduced, inner_choices

def load_case(n):
    logs, out = json.loads(gzip.decompress((ROOT / ('indirect_' + n + '.gz')).read_bytes()))
    assert len(logs) == len(F) and list(out) == list(names)
    chosen = {c: [None] * N for c in inner_choices}
    pair_counts = np.zeros((R, R), int)
    training = []
    for no, (s, h, tr, te) in enumerate(F):
        rec = logs[no]
        ix, gone = reduced(tr, n)
        assert len(ix) == rec['train'] and gone == rec['removed']
        if n in ('block', 'dialogue'):
            assert not any(idn[ix] & item[ix])
        if n == 'dialogue':
            assert not set(dialog[ix[idn[ix]]]) & set(dialog[ix[item[ix]]])
        detail = rec['details']
        x = detail['data']
        cnt = prior[ix].sum(0)
        gains = links[ix].sum(0)
        assert np.array_equal(x['earlier'], cnt) and np.array_equal(x['makes_visible'], gains)
        if n in ('block', 'dialogue'):
            assert (cnt + cnt.T)[1:3, 4:6].sum() == 0
        graph = (gains >= 3) & (cnt > cnt.T)
        reach = transit((None, None, None, graph, x))
        assert np.array_equal(reach, detail['inferred'])
        pair_counts += reach
        training.append(dict(fold=no, removed=gone, kept=len(ix), selected=rec['chosen'], inferred=int(reach.sum()), co_evidence=int((cnt + cnt.T)[1:3, 4:6].sum())))
        for rule in inner_choices:
            valid = rec['valid']
            pick = max(valid, key=lambda k: ranks(valid[k], rule))
            assert pick == rec['chosen'][rule] and (not pick.startswith('invert'))
            for r in te:
                chosen[rule][r] = out[pick][r]
    if n in ('intact', 'identity_item'):
        _, ref = json.loads(gzip.decompress((ROOT / ('flow_' + n + '.gz')).read_bytes()))
        for th in (15, 25, 40, 55):
            assert ref['skip' + str(th)] == out['global' + str(th)]
    for p in out.values():
        rowcheck(p)
    return (out | chosen, training, pair_counts.tolist())

def detail(x):
    proposed = np.array([edge(a) for a in x])
    hit = stats_matrix(x)
    ok = hit[:, 0] == 1
    calls = hit[:, 1]
    edge_mask = flags['identity_item']
    assert np.all(proposed[ok & edge_mask])
    prior_ids = np.flatnonzero(ok & new)
    matched = np.flatnonzero(ok & edge_mask)

    def counts(m):
        return [int(m.sum()), len(set(g[m])), len(set(q[m])), len(set((patterns[r] for r in np.flatnonzero(m)))), [int(sum(t[m] == s)) for s in teachers]]
    return (hit, dict(hit=int(ok.sum()), active=int((ok & active).sum()), multi=int((ok & multi).sum()), false=int((~active & (calls > 0)).sum()), calls=int(calls.sum()), net=float(ok.sum() - calls.sum() / 16), novel=counts(ok & new), edge=counts(ok & edge_mask), overlap=counts(ok & edge_mask & new), co_block=counts(ok & flags['block']), proposed=int(proposed.sum()), wrong_edge=int((proposed & ~edge_mask).sum()), edge_wrong_program=int((proposed & edge_mask & ~ok).sum()), novel_ids=prior_ids.tolist(), edge_ids=matched.tolist()))

def examine(n, k, possible):
    policies, training, inferred = load_case(n)
    mat = {}
    data = {}
    examples = set()
    for nm, p in policies.items():
        z, a = detail(p)
        assert np.all(possible[z[:, 0] == 1])
        mat[nm] = z
        data[nm] = a
        examples.update(a['novel_ids'])
    # Comparisons fixed by method and matched threshold. Do not select a per-row winner.
    controls = {}
    for x, y in [('path25', 'global25'), ('path25', 'local25'), ('path25', 'noskip25'), ('path25', 'invert25'), ('path40', 'global40'), ('selected', 'global55')]:
        controls[x + '-' + y] = compare(mat[x], mat[y])
    return dict(training=training, implied=inferred, all=data, diffs=controls, diagnostics=describe(sorted(examples), k))

def main():
    _, possible = json.loads(gzip.decompress((ROOT / 'bound.gz').read_bytes()))
    possible = np.array(possible, bool)
    k = support()
    report = {}
    for n in scenarios:
        a = examine(n, k, possible)
        report[n] = a
        print(n, flush=True)
        for name, p in a['all'].items():
            print(name, p['hit'], p['calls'], p['proposed'], p['edge'][0], p['edge'][1], p['novel'][0], p['overlap'][0], flush=True)
    z = flags['block']
    base = dict(same_block=groups(z), same_block_possible=groups(z & possible), same_block_previous_novel=groups(z & new))
    (ROOT / 'indirect.json').write_text(json.dumps(dict(population=base, results=report), separators=(',', ':')))
if __name__ == '__main__':
    main()
