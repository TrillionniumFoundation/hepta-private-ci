"""Norm exclusion around the entire line of effective PRICE row scalings."""
from scale_bound import enclosure, np, product, UNIT, F, ceil, SAMPLE, PIN, sha, OUT, save_json
import scale_bound, row_bound, archive
from row_bound import panels, exp_bounds, STEP, RATIO, CROSS_PIN
import sys, json


class Edge(scale_bound.Edge):
    def __init__(self, term, x, sign, step):
        super().__init__(term, [sign * row_bound.q(t) for t in x.z[term.i]])
        self.forward = self.h[0] <= self.h[-1]
        assert sorted(self.h, reverse=not self.forward) == self.h
        self.factor = []
        for cross in x.distance[term.i]:
            radius = F(step * (int(cross) + 1), STEP * 10**6)
            self.factor.append(ceil(RATIO / exp_bounds(-radius)[0]))

    def bound(self, lo, hi):
        low = [enclosure(x, hi)[0] for x in self.gap]
        high = [enclosure(x, lo)[1] for x in self.gap]
        # For the split at the unknown attained mean, the state-dependent
        # perturbation can amplify the upper group relative to the lower
        # group by no more than the cross-distance factor. The original
        # exponential weights can in turn take box endpoints for that cut.
        best = -8 * UNIT
        for j, cap in enumerate(self.factor, start=1):
            weights = [cap * high[k] if (k >= j) == self.forward else RATIO * low[k] for k in range(7)]
            top = sum(c * w for c, w in zip(self.h, weights))
            best = max(best, -((-top) // sum(weights)))
        return [best, *self.prior]


class System(scale_bound.System):
    def __init__(self, sign, step):
        self.wait, self.sides, self.memo = [], [], {}
        for x in panels():
            required, sides = archive.conditions(x)
            self.wait.extend(Edge(r, x, sign, step) for r in required)
            self.sides.extend([[Edge(r, x, sign, step) for r in slots] for slots in sides])
        assert len(self.sides) == 2 and all(len(v) == 6 for v in self.sides)


def cover(system, pair, lo, hi, depth=0):
    if depth > 18:
        raise RuntimeError(f'unresolved ordered line for pair {pair}')
    A = system.matrix(pair, lo, hi)
    support = row_bound.propose(A)
    if support is not None:
        return {'leaf': support}
    middle = (lo + hi) / 2
    return {'children': [cover(system, pair, lo, middle, depth+1),
                         cover(system, pair, middle, hi, depth+1)]}


def run(path, steps):
    assert __debug__
    generate = steps is not None
    dependencies = dict(main=sha(__file__), scale=scale_bound.bindings(), cross=CROSS_PIN)
    if generate:
        doc = dict(dependencies=dependencies, steps=steps, signs={})
    else:
        doc = json.loads(path.read_text())
        assert doc['dependencies'] == dependencies
        steps = doc['steps']
    assert len(steps) == 2 and all(type(n) is int and 0 < n < STEP for n in steps)
    results = []
    for sign, step in zip((1, -1), steps):
        system = System(sign, step)
        pairs = list(product(range(6), repeat=2))
        if generate:
            doc['signs'][str(sign)] = [cover(system, p, F(0), F(1)) for p in pairs]
        gaps, levels = [], []
        for pair, tree in zip(pairs, doc['signs'][str(sign)], strict=True):
            def walk(node, lo, hi, depth=0):
                assert depth <= 24
                if 'leaf' in node:
                    assert set(node) == {'leaf'}
                    margin = row_bound.slack(system.matrix(pair, lo, hi), node['leaf'])
                    assert margin > 0
                    gaps.append(margin)
                    levels.append(depth)
                else:
                    assert set(node) == {'children'} and len(node['children']) == 2
                    middle = (lo + hi) / 2
                    walk(node['children'][0], lo, middle, depth + 1)
                    walk(node['children'][1], middle, hi, depth + 1)
            walk(tree, F(0), F(1))
        results.append(dict(sign=sign, excluded_norm=step / STEP, cases=len(pairs), leaves=len(gaps),
                            depth=max(levels), least_slack=float(min(gaps))))
        print('row radius',step/STEP,results[-1],flush=True)
    if generate:
        path.write_text(json.dumps(doc, separators=(',', ':'), sort_keys=True) + '\n')
    summary = path.with_name('scale_residual_summary.json')
    save_json(summary, dict(proof_sha256=sha(path), details=results))


if __name__ == '__main__':
    run(OUT / 'scale_residual_proof.json', list(map(int, sys.argv[2:])) if sys.argv[1:2] == ['--generate'] else None)
