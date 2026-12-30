"""Cover every real multiplier of the shared PRICE row with free calibration."""
from functools import lru_cache
import json, sys
import archive, row_bound, certificate
from certificate import F, q, ceil, exp_bounds, np, UNIT, SAMPLE, PIN, read, product, sha, OUT, save_json


@lru_cache(maxsize=160000)
def enclosure(gap, y):
    if not gap or not y:
        return UNIT, UNIT
    if y == 1:
        return 0, 0
    x = gap * y / (1 - y)
    assert x >= 0
    if x >= 32:
        assert exp_bounds(F(-8))[1]**4 * UNIT < 1
        return 0, 1
    lo, hi = exp_bounds(-x / 4)
    return (lo**4 * UNIT).__floor__(), ceil(hi**4 * UNIT)


class Edge:
    def __init__(self, term, scores):
        self.h = [ceil(v * UNIT) for v in term.h]
        self.rank = sorted(range(7), key=lambda i: self.h[i], reverse=True)
        self.prior = term.prior
        self.gap = [max(scores) - s for s in scores]

    def bound(self, lo, hi):
        # Over a box of positive weights, a maximum weighted average
        # gives the largest weights to entries above its attained mean.
        a = [enclosure(x, hi)[0] for x in self.gap]
        b = [enclosure(x, lo)[1] for x in self.gap]
        total = sum(a)
        top = sum(c * v for c, v in zip(self.h, a))
        assert total >= UNIT
        best = -((-top) // total)
        for i in self.rank:
            total += b[i] - a[i]
            top += self.h[i] * (b[i] - a[i])
            best = max(best, -((-top) // total))
        return [best, *self.prior]


class System:
    def __init__(self, sign):
        self.wait, self.sides = [], []
        assert sha(SAMPLE) == PIN
        with np.load(SAMPLE, allow_pickle=False) as source:
            for k in ('N', 'D'):
                x = read(source, k, source)
                wait, possible = archive.conditions(x)
                def lift(edge):
                    return Edge(edge, [sign * q(t) for t in x.z[edge.i]])
                self.wait += [lift(w) for w in wait]
                self.sides += [[lift(e) for e in s] for s in possible]
        assert len(self.sides) == 2 and all(len(s) == 6 for s in self.sides)
        self.memo = {}

    def matrix(self, pair, lower, upper):
        if (lower, upper) not in self.memo:
            self.memo[lower, upper] = [w.bound(lower, upper) for w in self.wait]
        left, right = pair
        return np.asarray([*self.memo[lower, upper], self.sides[0][left].bound(lower, upper),
                           self.sides[1][right].bound(lower, upper)], dtype=np.int64)


def propose(system, pair, lo, hi, depth=0):
    if depth > 32:
        raise RuntimeError('unresolved multiplier interval')
    A = system.matrix(pair, lo, hi)
    support = row_bound.propose(A)
    if support is not None:
        return {'leaf': support}
    mid = (lo + hi) / 2
    return {'children': [propose(system, pair, lo, mid, depth+1),
                         propose(system, pair, mid, hi, depth+1)]}


def bindings():
    return dict(sample=PIN, program=sha(__file__), archive=sha(archive.__file__),
                row_bound=sha(row_bound.__file__), certificate=sha(certificate.__file__))


def run(path, generate):
    assert __debug__
    details = []
    if generate:
        doc = dict(bindings=bindings(), signs={})
    else:
        doc = json.loads(path.read_text())
        assert doc['bindings'] == bindings() and set(doc['signs']) == {'1', '-1'}
    for sign in (1, -1):
        system = System(sign)
        pairs = list(product(range(6), repeat=2))
        if generate:
            doc['signs'][str(sign)] = [propose(system, p, F(0), F(1)) for p in pairs]
        margins, depths = [], []
        for pair, tree in zip(pairs, doc['signs'][str(sign)], strict=True):
            def walk(node, lo, hi, depth=0):
                assert depth <= 36
                if 'leaf' in node:
                    assert set(node) == {'leaf'}
                    gap = row_bound.slack(system.matrix(pair, lo, hi), node['leaf'])
                    assert gap > 0
                    margins.append(gap)
                    depths.append(depth)
                else:
                    assert set(node) == {'children'} and len(node['children']) == 2
                    mid = (lo + hi) / 2
                    walk(node['children'][0], lo, mid, depth + 1)
                    walk(node['children'][1], mid, hi, depth + 1)
            walk(tree, F(0), F(1))
        details.append(dict(sign=sign, pairs=len(pairs), leaves=len(margins), depth=max(depths),
                            least_slack=float(min(margins))))
        print(details[-1], flush=True)
    if generate:
        path.write_text(json.dumps(doc, separators=(',', ':'), sort_keys=True) + '\n')
    save_json(OUT / 'scale_bound_summary.json', dict(details=details, proof_sha256=sha(path)))


if __name__ == '__main__':
    run(OUT / 'scale_bound_proof.json', '--generate' in sys.argv)
