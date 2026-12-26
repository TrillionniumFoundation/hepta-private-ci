"""Tests on archived trajectories including an independent short-horizon path enumeration."""
from bound import *

def short_search(state, r):
    # Enumerate every short admissible next operation, terminal moves included.
    frontier = [(state, [])]
    steps = {state: 0}

    def collect():
        next_layer = []
        for node, prefix in frontier:
            m = thaw(node)
            options = induced(m, r)
            for j, slots in enumerate(options):
                tool = T[symbols[j]] if j else None
                for v in slots:
                    raw = list(v) if isinstance(v, tuple) else v
                    if [tool, raw] in prefix:
                        continue
                    x = m.copy()
                    execute(x, r, j, v)
                    u = freeze(x)
                    steps.setdefault(u, len(prefix) + 1)
                    next_layer.append((u, prefix + [[tool, raw]]))
                    break
        return next_layer
    target = gold[r]
    attainable = not target
    for step in range(3):
        frontier = collect()
        attainable |= any((p == target for _, p in frontier))
    v, _ = effects(state, r)
    assert {k: len(p) for k, p in v.items() if len(p) <= 3} == steps
    if len(target) <= 3:
        assert attainable == (follow(state, r, target) is not None)

def verify_decisions():
    d = json.loads((ROOT / 'choices.json').read_text())
    assert d['data'] == build()[3]
    names = list(d['splits'][0]['stats'])

    def load(name):
        return json.loads(gzip.decompress((ROOT / (name + '.json.gz')).read_bytes()))
    trajectories = {k: load(k) for k in names + ['best', 'budget']}
    for no, (s, h, tr, te) in enumerate(F):
        o = d['splits'][no]
        a = o['stats']
        assert o['test_teacher'] == s and o['test_fold'] == h
        ix = tr[(K[tr] != o['inner_test_fold']) & (t[tr] != o['inner_test_teacher'])]
        ev = tr[(K[tr] == o['inner_test_fold']) & (t[tr] == o['inner_test_teacher'])]
        assert len(ix) == o['inner'] and len(ev) == o['validation']
        for key in (g, q, t):
            assert not set(key[ix]) & set(key[ev])
        assert o['best'] == max(names, key=lambda z: (a[z][0], -a[z][4]))
        assert o['budget'] == max(names, key=lambda z: (16 * a[z][0] - a[z][4], a[z][0]))
        for choice in ['best', 'budget']:
            assert all((trajectories[choice][r] == trajectories[o[choice]][r] for r in te))
    print('Verified inner choices for', len(F), 'folds')

def check():
    verify_decisions()
    opt, possible = json.loads(gzip.decompress((ROOT / 'bound.gz').read_bytes()))
    b = json.loads((ROOT / 'bound.json').read_text())
    assert b['possible'] == sum(possible) and b['novel_possible'] == np.dot(new, possible)
    n = 0
    for e in ep:
        m = ()
        for r in range(e[5], e[5] + e[6]):
            if r % 17 == 0:
                short_search(m, r)
                n += 1
            m = follow(m, r, opt[r])
            assert m is not None
            if opt[r] == gold[r]:
                assert possible[r]
    print('Verified all first three actions from', n, 'sampled states')
if __name__ == '__main__':
    check()
