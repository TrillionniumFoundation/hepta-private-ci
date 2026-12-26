"""Exclusion with both arbitrary constant logit biases and a moving PRICE row."""
import json, sys
import row_bound
import certificate
from certificate import np, F, ceil, exp_bounds, PIN, UNIT, OUT, sha, save_json, ROOTS, split, product
from row_bound import STEP, RATIO, CROSS_PIN


def cases(step):
    wait, sides = row_bound.terms()
    def entry(rows):
        assert all(np.array_equal(v.distance, rows[0].distance) for v in rows)
        distance = int(rows[0].distance.max()) + 1
        ratio = ceil(RATIO / exp_bounds(-F(step * distance, STEP * 10**6))[0])
        return np.maximum.reduce([r.active for r in rows]), ratio
    required = [entry([r]) for r in wait]
    left, right = [[entry(s[i:i + 2]) for i in range(0, len(s), 2)] for s in sides]
    assert len(left) == len(right) == 3
    for call, put in product(left, right):
        matrices, ratio = zip(*required, call, put)
        yield np.stack(matrices), np.asarray(ratio, dtype=np.int64)


def margin(problem, vertices, terms):
    matrices, ratios = problem
    total = np.zeros((4, 7), dtype=object)
    mass = 0
    for i, weight in terms:
        assert type(i) is int and type(weight) is int and 0 <= i < len(ratios) and weight > 0
        at_vertex = vertices @ matrices[i].astype(object)
        # max(t, Rt) is increasing and convex. Mixtures of the vertex
        # bounds therefore upper-bound every interior choice, including
        # a different residual multiplier for every class and every row.
        total += weight * np.maximum(at_vertex * RATIO, at_vertex * int(ratios[i]))
        mass += weight
    worst = max(total.ravel())
    assert mass > 0 and type(worst) is int
    return F(-worst, mass * RATIO * UNIT * sum(vertices[0]))


def generate_tree(problem, vertices, depth=0):
    from scipy.optimize import linprog
    if depth > 38:
        raise RuntimeError('unresolved calibration domain')
    mats, ratios = problem
    f = vertices.astype(float) / sum(vertices[0])
    g = np.einsum('sj,rjd->rsd', f, mats.astype(float) / UNIT)
    relaxed = np.maximum(g, g * (ratios / RATIO)[:, None, None])
    n = len(mats)
    res = linprog(np.r_[np.zeros(n), 1.], A_ub=np.c_[relaxed.reshape(n, 28).T, -np.ones(28)],
                  b_ub=np.zeros(28), A_eq=np.r_[np.ones(n), 0.][None], b_eq=[1.],
                  bounds=[(0., None)] * n + [(None, None)], method='highs',
                  options={'primal_feasibility_tolerance': 1.e-9, 'dual_feasibility_tolerance': 1.e-9})
    assert res.success
    if res.fun < 0.:
        integer = np.rint(res.x[:-1] * 1.e12).astype(np.int64)
        proposed = [[int(i), int(integer[i])] for i in np.flatnonzero(integer > 0)]
        if margin(problem, vertices, proposed) > 0:
            return {'leaf': proposed}
    width = np.max(np.abs(relaxed[:, :, None] - relaxed[:, None, :]), axis=(0, 3))
    edge = sorted(map(int, np.unravel_index(np.argmax(width), (4, 4))))
    return {'edge': edge, 'children': [generate_tree(problem, v, depth + 1) for v in split(vertices, *edge)]}


def bindings():
    return dict(sample=PIN, cross=CROSS_PIN, source=sha(__file__), row_bound=sha(row_bound.__file__),
                certificate=sha(certificate.__file__))


def generate(path, step):
    proof = dict(bindings=bindings(), step=step, cases=[])
    for i, problem in enumerate(cases(step)):
        proof['cases'].append([generate_tree(problem, v) for v in ROOTS])
        print('pair', i, 'covered', flush=True)
    # Compact representation for private evidence bundles.
    path.write_text(json.dumps(proof, sort_keys=True, separators=(',', ':')) + '\n')


def verify(path):
    assert __debug__
    proof = json.loads(path.read_text())
    assert proof['bindings'] == bindings()
    step = proof['step']
    assert type(step) is int and 0 < step < STEP and len(proof['cases']) == 9
    stats = []
    for k, (pair, problem) in enumerate(zip(proof['cases'], cases(step), strict=True)):
        assert len(pair) == 2
        margins, depths = [], []
        def walk(node, v, level):
            assert level <= 64
            if 'leaf' in node:
                assert set(node) == {'leaf'}
                slack = margin(problem, v, node['leaf'])
                assert slack > 0
                margins.append(slack)
                depths.append(level)
            else:
                assert set(node) == {'edge', 'children'} and len(node['children']) == 2
                for child, s in zip(node['children'], split(v, *node['edge']), strict=True):
                    walk(child, s, level + 1)
        for root, v in zip(pair, ROOTS, strict=True):
            walk(root, v, 0)
        stats.append(dict(pair=k, leaves=len(margins), depth=max(depths), least_slack=float(min(margins))))
    result = dict(cases=len(stats), excluded_norm=step / STEP, least_slack=min(r['least_slack'] for r in stats),
                  leaves=sum(r['leaves'] for r in stats), max_depth=max(r['depth'] for r in stats),
                  proof_sha256=sha(path), distance_sha256=CROSS_PIN, details=stats)
    save_json(OUT / 'joint_summary.json', result)
    print({k: v for k, v in result.items() if k != 'details'}, flush=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    path = OUT / 'joint_proof.json'
    if sys.argv[1:]:
        assert sys.argv[1] == '--generate'
        generate(path, int(sys.argv[2]))
    verify(path)
