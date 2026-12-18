"""Re-score the archived rankings after symbolic replay. No external inference."""
from summary import *
from closure import terminals

def check():
    test_overlap()
    assert len(F) == 20 and np.unique(g).size == 87
    table = json.loads((D / 'summary.json').read_text())
    z = np.load(D / 'routes.npz')
    assert np.array_equal(z['single'], z['fixed'])
    assert len(grammar) == 41
    # Replay action choices directly, with no access to training logits or candidate outcomes.

    def replay(m):
        assert np.array_equal(m[:, :4], evaluate(np.arange(N), np.eye(C)[m[:, 3]]))
    for m in z.values():
        replay(m)
    for f0 in ('dynamic', 'corrected', 'gate', 'cross'):
        for m in np.load(D / (f0 + '.npz')).values():
            replay(m)
    old = np.load(D / 'ceiling.npz')
    replay(old['posterior'])
    assert np.array_equal(np.load(D / 'closure.npz')['possible'][:, 0], old['possible'])
    logs = json.loads((D / 'terminal.json').read_text())
    base = np.load(D / 'corrected.npz')['1.0']
    all_tables = np.load(D / 'terminal.npz')
    for cost in range(3):
        corrections = {r: (typ, pos) for fold in logs for r, y, q, typ, pos in fold['chosen'][cost]}
        assert len(corrections) == sum((len(l['chosen'][cost]) for l in logs))
        expected = all_tables[f'extension{cost}']
        for row, plan in enumerate(base[:, 3]):
            if row == B[idx[row]]:
                state = {}
                dom = 'O' if d[row] == 'retail' else 'R'
            p = interp(grammar[plan], obs[row], dom, state)
            if row in corrections:
                typ, pos = corrections[row]
                more = interp(('p', 'h', 'c', 'L')[typ], obs[row], dom, state.copy())
                p += [more[:1], more, more[-1:], more[1:2], more[1:], more[::-1]][pos]
            assert [int(p == gold[row]), int(bool(p)), len(p)] == expected[row, :3].tolist()
    trees = json.loads((D / 'trees.json').read_text())
    panel = np.load(D / 'panel.npz')
    for m in z.files:
        if m.startswith('post') or m == 'pooled':
            continue
        a = z[m][:, 4]
        assert not np.any(a & srcbit)
        assert np.array_equal(panel['store'][a, np.arange(N)], z[m][:, :4])
    for (source, h, tr, te), v in zip(F, trees, strict=True):
        assert v['hold'] == source and v['fold'] == h
        plan = v['plan']['tree'][1]
        assigned = apply(plan, te)
        assert np.array_equal(z['tree'][te, 4], assigned)
        for j0, b in enumerate(bits[bits & v['available'] > 0]):
            arm = apply(v['remove'][str(b)]['tree'][1], te)
            assert not np.any(arm & b)
            assert np.array_equal(z['rewire' + str(j0)][te, 4], arm)
    assert np.array_equal(np.load(D / 'closure.npz')['novel'], novel)
    assert table['summary']['viable1.0']['hit'] == int(base[:, 0].sum())
    assert len({(g[a], k[a]) for a in B}) == 87
    print('PASS. Outer splits, symbolic replay, ablations, terminal prefixes and 80 graph assignments.')
if __name__ == '__main__':
    check()
