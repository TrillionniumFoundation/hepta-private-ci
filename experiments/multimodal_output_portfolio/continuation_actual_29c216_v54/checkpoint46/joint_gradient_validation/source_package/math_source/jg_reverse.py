"""Finite affine-data graph reference; not a real 400-state/VJP adapter.

Local Jacobian rows are TOTAL derivatives of the affine data. Appending another
physical-state derivative would double count. No computation runs on import.
"""
from fractions import Fraction as F
import json
from hashlib import sha256
import jg_interval as I

SCHEMA = 'ndu.joint-gradient.affine-data.v1'


def affine(row, theta):
    return row[0] + sum((a * b for a, b in zip(row[1], theta)), F(0))


def parse_affine(x, dimension):
    I.need(type(x) is dict and set(x) == {'base', 'jac'}, 'Complete affine data')
    I.need(type(x['jac']) is list and len(x['jac']) == dimension, 'Exact Jacobian width')
    return I.rat(x['base']), tuple(I.rat(v) for v in x['jac'])


def parse(spec):
    I.need(type(spec) is dict and set(spec) == {'schema', 'theta_radius', 'K', 'nodes', 'root',
        'semantics'}, 'Closed prototype input')
    I.need(spec['schema'] == SCHEMA and spec['semantics'] == 'synthetic-affine-data-not-actual-model',
           'Explicit reference semantics')
    I.need(type(spec['theta_radius']) is list, 'Parameter radius array')
    radii = tuple(I.rat(x) for x in spec['theta_radius'])
    dimension = len(radii)
    I.need(1 <= dimension <= 8 and all(0 < r <= 1 for r in radii), 'Bounded shared parameter box')
    K = I.unpack(spec['K'])
    D = K[1] - K[0]
    I.need(F(0) < D <= 2, 'Finite cash/continuation interval')
    I.need(type(spec['nodes']) is list and 1 <= len(spec['nodes']) <= 64, 'Finite graph node cap')
    nodes, seen, depths, ranges = [], set(), {}, {}
    edges = 0
    for raw in spec['nodes']:
        I.need(type(raw) is dict and type(raw.get('id')) is str and 1 <= len(raw['id']) <= 48
               and raw['id'].isascii() and raw['id'] not in seen, 'Unique ASCII node identity')
        key, kind = raw['id'], raw.get('kind')
        base = {'id', 'kind', 'offset'}
        if kind == 'leaf':
            fields, children = base, ()
        else:
            I.need(type(raw.get('children')) is list, 'Exact child list')
            children = tuple(raw['children'])
            if kind == 'reset':
                fields = base | {'children'}
                I.need(len(children) == 1, 'One actual reset destination')
            elif kind == 'expectation':
                fields = base | {'children', 'weights'}
            elif kind == 'risk':
                fields = base | {'children', 'p', 'h', 'beta', 'gamma'}
            else:
                raise ValueError('Fixed leaf/reset/risk/expectation graph only; no hidden max')
        I.need(set(raw) == fields, 'Exact node fields')
        I.need(all(type(c) is str and c in seen for c in children), 'Child-before-parent DAG')
        I.need(kind in ('leaf', 'reset') or 2 <= len(children) <= 16, 'Finite complete support')
        depth = 0 if not children else 1 + max(depths[c] for c in children)
        I.need(depth <= 8, 'Finite dependency depth cap')
        edges += len(children)
        I.need(edges <= 1024, 'Finite edge cap')
        offset = parse_affine(raw['offset'], dimension)
        I.need(kind == 'leaf' or all(x == 0 for x in offset[1]), 'Fixed registered fees/offsets')
        I.need(kind == 'leaf' or offset[0] <= 0, 'Nonnegative net fixed cost')
        radius = sum((abs(a) * r for a, r in zip(offset[1], radii)), F(0))
        offset_range = I.iv(offset[0] - radius, offset[0] + radius)
        node = {'id': key, 'kind': kind, 'children': children, 'offset': offset}
        if kind == 'leaf':
            bound = offset_range
        elif kind == 'reset':
            I.need(offset[0] <= 0, 'Nonnegative reset fee, deducted once')
            bound = I.add(ranges[children[0]], offset_range)
        elif kind == 'expectation':
            I.need(type(raw['weights']) is list, 'Fixed measure words')
            weights = tuple(I.rat(x) for x in raw['weights'])
            I.need(len(weights) == len(children) and all(w >= 0 for w in weights)
                   and sum(weights, F(0)) == 1, 'Fixed external expectation measure')
            node['weights'] = weights
            bound = I.add(I.total(I.scale(ranges[c], w) for c, w in zip(children, weights)), offset_range)
        else:
            h, beta, gamma = I.rat(raw['h']), I.rat(raw['beta']), I.rat(raw['gamma'])
            I.need(F(1, 16) <= h <= 1 and beta >= 0 and beta * D < 1 and 0 < gamma <= 1,
                   'Strict whole-box monotonicity and fixed positive discount')
            I.need(type(raw['p']) is list, 'Complete probability affine array')
            probs = tuple(parse_affine(x, dimension) for x in raw['p'])
            I.need(len(probs) == len(children) and sum((a[0] for a in probs), F(0)) == 1,
                   'Normalized affine base law')
            I.need(all(sum((a[1][j] for a in probs), F(0)) == 0 for j in range(dimension)),
                   'Each probability Jacobian column is simplex tangent')
            for a, jac in probs:
                r = sum((abs(b) * t for b, t in zip(jac, radii)), F(0))
                I.need(0 < a - r and a + r <= 1, 'Strict law support throughout parameter box')
            node.update(p=probs, h=h, beta=beta, gamma=gamma)
            hull = I.iv(min(ranges[c][0] for c in children), max(ranges[c][1] for c in children))
            bound = I.add(I.scale(hull, gamma), offset_range)
        I.need(K[0] <= bound[0] <= bound[1] <= K[1], 'Full parameter-box value induction')
        seen.add(key); depths[key] = depth; ranges[key] = bound; nodes.append(node)
    I.need(type(spec['root']) is str and spec['root'] in seen, 'Actual root identity')
    return {'nodes': nodes, 'root': spec['root'], 'radii': radii, 'dimension': dimension,
            'K': K, 'ranges': ranges, 'edges': edges}


def point_risk(p, v, h, beta):
    m = sum((a * b for a, b in zip(p, v)), F(0))
    variance = sum((a * (b - m) ** 2 for a, b in zip(p, v)), F(0))
    radicand = I.iv(1 + variance / h)
    root = I.sqrt_enclosure(radicand)
    value = I.sub(I.iv(m + h * beta), I.scale(root, h * beta))
    record = {'mean': I.pair(m), 'variance': I.pair(variance),
              'radicand': I.pack(radicand), 'sqrt': I.pack(root), 'G': I.pack(value)}
    return value, record


def forward(model, theta):
    I.need(len(theta) == model['dimension'] and all(type(x) is F and abs(x) <= r
           for x, r in zip(theta, model['radii'])), 'Point inside registered parameter box')
    values, risks, trace = {}, {}, []
    D = model['K'][1] - model['K'][0]
    for node in model['nodes']:
        key, kind, children = node['id'], node['kind'], node['children']
        offset = affine(node['offset'], theta)
        row = {'id': key, 'kind': kind, 'offset': I.pair(offset)}
        if kind == 'leaf':
            value = I.iv(offset)
        elif kind == 'reset':
            value = I.add(values[children[0]], I.iv(offset))
        elif kind == 'expectation':
            value = I.add(I.total(I.scale(values[c], w) for c, w in zip(children, node['weights'])), I.iv(offset))
        else:
            p = tuple(affine(x, theta) for x in node['p'])
            v = tuple(values[c] for c in children)
            lower, lr = point_risk(p, tuple(x[0] for x in v), node['h'], node['beta'])
            upper, ur = point_risk(p, tuple(x[1] for x in v), node['h'], node['beta'])
            raw = I.iv(lower[0], upper[1])
            value = I.add(I.scale(raw, node['gamma']), I.iv(offset))
            mean = I.total(I.scale(x, w) for w, x in zip(p, v))
            variance = I.total(I.scale(I.square(I.sub(v[i], v[j])), p[i] * p[j])
                              for i in range(len(p)) for j in range(i + 1, len(p)))
            radicand = I.add(I.iv(F(1)), I.scale(variance, 1 / node['h']))
            root = I.sqrt_enclosure(radicand)
            q, g = [], []
            for w, x in zip(p, v):
                d = I.sub(x, mean)
                qi = I.scale(I.sub(I.iv(F(1)), I.scale(I.div(d, root), node['beta'])), w)
                qi = I.meet(qi, I.iv(w * (1 - node['beta'] * D), min(F(1), w * (1 + node['beta'] * D))))
                gi = I.sub(x, I.scale(I.div(I.square(d), root), node['beta'] / 2))
                q.append(qi); g.append(gi)
            risks[key] = (tuple(q), tuple(g))
            row.update(p=[I.pair(x) for x in p], lower_point=lr, upper_point=ur,
                seed_mean=I.pack(mean), seed_variance=I.pack(variance), seed_radicand=I.pack(radicand),
                seed_sqrt=I.pack(root), q=[I.pack(x) for x in q], g=[I.pack(x) for x in g])
        value = I.meet(value, model['ranges'][key])
        values[key] = value
        row['value'] = I.pack(value)
        trace.append(row)
    return values, risks, trace


def reverse(model, theta, values, risks):
    zero = I.iv(F(0))
    seeds = {node['id']: zero for node in model['nodes']}
    seeds[model['root']] = I.iv(F(1))
    gradient, trace = [zero] * model['dimension'], []
    for node in reversed(model['nodes']):
        key, kind, children = node['id'], node['kind'], node['children']
        upstream = seeds[key]
        row = {'id': key, 'upstream': I.pack(upstream), 'child_seeds': [], 'probability_seeds': []}
        for j, a in enumerate(node['offset'][1]):
            gradient[j] = I.add(gradient[j], I.scale(upstream, a))
        if kind == 'reset':
            terms = (upstream,)
        elif kind == 'expectation':
            terms = tuple(I.scale(upstream, w) for w in node['weights'])
        elif kind == 'risk':
            q, g = risks[key]
            terms = tuple(I.scale(I.mul(upstream, x), node['gamma']) for x in q)
            for (_, jac), x in zip(node['p'], g):
                seed = I.scale(I.mul(upstream, x), node['gamma'])
                row['probability_seeds'].append(I.pack(seed))
                for j, a in enumerate(jac):
                    gradient[j] = I.add(gradient[j], I.scale(seed, a))
        else:
            terms = ()
        for child, seed in zip(children, terms):
            seeds[child] = I.add(seeds[child], seed)
            row['child_seeds'].append({'child': child, 'seed': I.pack(seed)})
        trace.append(row)
    return tuple(gradient), trace


def directional_curvature(model, direction):
    """Uniform |U'|, |U''| for this affine-data model, not a sampled Hessian."""
    I.need(len(direction) == model['dimension'] and all(type(x) is F for x in direction), 'Exact direction')
    first, second, rows = {}, {}, []
    D = model['K'][1] - model['K'][0]
    for n in model['nodes']:
        off = abs(sum((a * b for a, b in zip(n['offset'][1], direction)), F(0)))
        if n['kind'] == 'leaf':
            b1, b2 = off, F(0)
        elif n['kind'] == 'reset':
            b1, b2 = first[n['children'][0]] + off, second[n['children'][0]]
        elif n['kind'] == 'expectation':
            b1 = sum((w * first[c] for c, w in zip(n['children'], n['weights'])), F(0)) + off
            b2 = sum((w * second[c] for c, w in zip(n['children'], n['weights'])), F(0))
        else:
            v1, v2 = max(first[c] for c in n['children']), max(second[c] for c in n['children'])
            p1 = sum((abs(sum((a * b for a, b in zip(jac, direction)), F(0))) for _, jac in n['p']), F(0))
            m2 = 2 * p1 * v1 + v2
            r1 = 3 * p1 * D * D + 4 * D * v1
            r2 = 8 * p1 * D * v1 + 4 * D * v2 + 2 * v1 * v1 + 2 * (p1 * D + v1) ** 2
            b1 = n['gamma'] * (v1 + (D + n['beta'] * D * D / 2) * p1 / 2) + off
            b2 = n['gamma'] * (m2 + n['beta'] * r2 / 2 + n['beta'] * r1 * r1 / (4 * n['h']))
        first[n['id']], second[n['id']] = I.bounded(b1), I.bounded(b2)
        rows.append({'id': n['id'], 'first_bound': I.pair(b1), 'second_bound': I.pair(b2)})
    return first[model['root']], second[model['root']], rows


def produce(spec, theta_words, directions):
    """Callable reference only. No H, model, target, native or file I/O."""
    model = parse(spec)
    I.need(type(theta_words) is list, 'Exact theta words')
    theta = tuple(I.rat(x) for x in theta_words)
    I.need(type(directions) is list and 1 <= len(directions) <= 4, 'At most four declared directions')
    values, risks, forward_trace = forward(model, theta)
    gradient, reverse_trace = reverse(model, theta, values, risks)
    comparisons = []
    for words in directions:
        I.need(type(words) is list, 'Exact direction words')
        direction = tuple(I.rat(x) for x in words)
        I.need(any(x != 0 for x in direction), 'Nonzero declared direction')
        _, second, curvature = directional_curvature(model, direction)
        backward_dot = I.total(I.scale(x, d) for x, d in zip(gradient, direction))
        for delta in (F(1, 256), F(1, 4096)):
            minus = tuple(a - delta * b for a, b in zip(theta, direction))
            plus = tuple(a + delta * b for a, b in zip(theta, direction))
            vm, _, tm = forward(model, minus)
            vp, _, tp = forward(model, plus)
            central = I.scale(I.sub(vp[model['root']], vm[model['root']]), 1 / (2 * delta))
            error = second * delta / 2
            certified = I.add(central, I.iv(-error, error))
            overlap = max(backward_dot[0], certified[0]) <= min(backward_dot[1], certified[1])
            comparisons.append({'direction': words, 'delta': I.pair(delta),
                'minus_forward': tm, 'plus_forward': tp, 'curvature': curvature,
                'central_difference': I.pack(central), 'derivative_error_bound': I.pair(error),
                'certified_derivative_interval': I.pack(certified),
                'reverse_direction_interval': I.pack(backward_dot),
                'necessary_interval_overlap': overlap})
    encoded = json.dumps(spec, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
    return {'schema': 'ndu.joint-gradient.reference-result.v1',
        'input_canonical_sha256': sha256(encoded).hexdigest(), 'theta': theta_words,
        'root': model['root'], 'value': I.pack(values[model['root']]),
        'gradient': [I.pack(x) for x in gradient], 'forward': forward_trace,
        'reverse': reverse_trace, 'finite_differences': comparisons,
        'nodes': len(model['nodes']), 'edges': model['edges'],
        'gradient_semantics': 'exact-real-affine-data-interval',
        'actual_model_gradient_qualified': False, 'root_admission': None,
        'new_training_actual': None, 'same_target_endpoint_acceptance': None}
