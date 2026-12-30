"""Independent finite input/topology and full parameter-box admission."""
from fractions import Fraction as F
import jvr_words as W


def affine(raw, dimension):
    W.require(type(raw) is dict and set(raw) == {'base', 'jac'} and
              type(raw['jac']) is list and len(raw['jac']) == dimension, 'Complete affine input')
    return W.ratio(raw['base']), tuple(W.ratio(x) for x in raw['jac'])


def at(data, theta):
    return data[0] + sum((a * b for a, b in zip(data[1], theta)), F(0))


def dot(a, b):
    W.require(len(a) == len(b), 'Exact dot-product width')
    return sum((x * y for x, y in zip(a, b)), F(0))


def admit(reference, audit):
    audit.equal(set(reference) == {'schema', 'actual', 'root_review_passed', 'theta', 'directions', 'model'},
                True, 'Complete original reference input fields')
    audit.check(reference['schema'] == 'ndu.joint-gradient.reference-input.v1' and
                reference['actual'] is None and reference['root_review_passed'] is False,
                'Original input remains a source definition, not root approval')
    theta = tuple(W.ratio(x) for x in reference['theta'])
    directions = tuple(tuple(W.ratio(x) for x in d) for d in reference['directions'])
    audit.equal(reference['theta'], [['0', '1']] * 3, 'Fixed central parameter point')
    audit.equal(reference['directions'], [
        [['1', '1'], ['0', '1'], ['0', '1']],
        [['0', '1'], ['1', '1'], ['0', '1']],
        [['0', '1'], ['0', '1'], ['1', '1']],
        [['1', '1'], ['-1', '1'], ['1', '1']]], 'All four fixed shared directions')
    s = reference['model']
    audit.check(type(s) is dict and set(s) == {'schema', 'theta_radius', 'K', 'nodes', 'root', 'semantics'}
                and s['schema'] == 'ndu.joint-gradient.affine-data.v1'
                and s['semantics'] == 'synthetic-affine-data-not-actual-model', 'Fixed affine-data semantics')
    radii = tuple(W.ratio(x) for x in s['theta_radius'])
    K = W.unpack(s['K'])
    audit.check(radii == (F(1, 16),) * 3 and K == (F(-1, 16), F(1)), 'Registered full parameter/cash box')
    audit.check(type(s['nodes']) is list and len(s['nodes']) == 10, 'Exactly ten complete nodes')
    ranges, depths, nodes, ids, edges = {}, {}, [], set(), 0
    counts = {'leaf': 0, 'reset': 0, 'risk': 0, 'expectation': 0}
    D = K[1] - K[0]
    for ordinal, raw in enumerate(s['nodes']):
        key, kind = raw.get('id'), raw.get('kind')
        audit.check(type(key) is str and 1 <= len(key) <= 48 and key.isascii() and key not in ids
                    and kind in counts, 'Input unique node ' + str(ordinal))
        children = () if kind == 'leaf' else tuple(raw['children'])
        expected = {'id', 'kind', 'offset'}
        if kind != 'leaf': expected.add('children')
        if kind == 'risk': expected |= {'p', 'h', 'beta', 'gamma'}
        if kind == 'expectation': expected.add('weights')
        audit.check(set(raw) == expected and all(type(c) is str and c in ids for c in children),
                    'Full child-before-parent fields ' + key)
        audit.check((not children if kind == 'leaf' else len(children) == 1 if kind == 'reset'
                     else 2 <= len(children) <= 16), 'Registered arity ' + key)
        offset = affine(raw['offset'], 3)
        r = sum((abs(x) * a for x, a in zip(offset[1], radii)), F(0))
        offrange = W.interval(offset[0] - r, offset[0] + r)
        audit.check(kind == 'leaf' or (all(x == 0 for x in offset[1]) and offset[0] <= 0),
                    'Fixed nonrefunded costs ' + key)
        node = {'id': key, 'kind': kind, 'offset': offset, 'children': children}
        if kind == 'leaf':
            bound = offrange
        elif kind == 'reset':
            bound = W.plus(ranges[children[0]], offrange)
        elif kind == 'expectation':
            weights = tuple(W.ratio(x) for x in raw['weights'])
            audit.check(len(weights) == len(children) and min(weights) >= 0 and sum(weights) == 1,
                        'Fixed normalized external expectation ' + key)
            node['weights'] = weights
            bound = W.plus(W.total(W.scale(ranges[c], w) for c, w in zip(children, weights)), offrange)
        else:
            h, beta, gamma = (W.ratio(raw[x]) for x in ('h', 'beta', 'gamma'))
            probs = tuple(affine(x, 3) for x in raw['p'])
            audit.check(F(1, 16) <= h <= 1 and beta >= 0 and beta * D < 1 and 0 < gamma <= 1,
                        'Whole-box strict risk monotonicity ' + key)
            audit.check(len(probs) == len(children) and sum(x[0] for x in probs) == 1 and
                        all(sum(x[1][j] for x in probs) == 0 for j in range(3)),
                        'Probability normalization and all simplex tangent columns ' + key)
            for j, (a, jac) in enumerate(probs):
                radius = sum((abs(x) * r for x, r in zip(jac, radii)), F(0))
                audit.check(0 < a - radius and a + radius <= 1, 'Full-box positive atom ' + key + '/' + str(j))
            hull = (min(ranges[c][0] for c in children), max(ranges[c][1] for c in children))
            bound = W.plus(W.scale(hull, gamma), offrange)
            node.update(h=h, beta=beta, gamma=gamma, p=probs)
        audit.check(K[0] <= bound[0] <= bound[1] <= K[1], 'Whole-box value induction ' + key)
        ids.add(key); ranges[key] = bound; nodes.append(node); counts[kind] += 1; edges += len(children)
        depths[key] = 0 if not children else 1 + max(depths[c] for c in children)
        audit.check(depths[key] <= 8, 'Finite DAG depth ' + key)
    audit.equal(counts, {'leaf': 4, 'reset': 1, 'risk': 5, 'expectation': 0}, 'Fixed node-type counts')
    audit.check(edges == 11 and s['root'] == 'fixed_mu_initial_risk' and nodes[-1]['id'] == s['root'],
                'Fixed root and complete eleven directed edges')
    audit.check(nodes[-1]['p'] == ((F(1, 2), (F(0),) * 3),) * 2 and
                (nodes[-1]['h'], nodes[-1]['beta'], nodes[-1]['gamma']) == (F(1, 2), F(1, 4), F(1)),
                'Fixed request measure and distinct initial risk clock')
    return {'nodes': nodes, 'ranges': ranges, 'K': K, 'D': D, 'root': s['root'],
            'radii': radii, 'theta': theta, 'directions': directions, 'edges': edges, 'spec': s}
