"""Independent edge-accumulation adjoint and uniform finite-difference joins."""
from fractions import Fraction as F
import hashlib
import jvr_words as W
import jvr_model as M
import jvr_forward as V


def reverse(model, result, risks, audit):
    trace = result['reverse']
    audit.check(type(trace) is list and len(trace) == 10, 'One complete ten-node reverse trace')
    incoming = {n['id']: [] for n in model['nodes']}
    incoming[model['root']].append(W.point(F(1)))
    contributions = [[] for _ in range(3)]
    edge_count = 0
    for node, row in zip(reversed(model['nodes']), trace):
        key, kind, children = node['id'], node['kind'], node['children']
        upstream = W.total(incoming[key])
        expected = {'id': key, 'upstream': W.pack(upstream), 'child_seeds': [], 'probability_seeds': []}
        for j, a in enumerate(node['offset'][1]):
            contributions[j].append(W.scale(upstream, a))
        if kind == 'leaf':
            terms = ()
        elif kind == 'reset':
            terms = (upstream,)
        elif kind == 'expectation':
            terms = tuple(W.scale(upstream, a) for a in node['weights'])
        else:
            local = risks[key]
            terms = tuple(W.scale(W.product(upstream, q), node['gamma']) for q in local['q'])
            for data, g in zip(node['p'], local['g']):
                pseed = W.scale(W.product(upstream, g), node['gamma'])
                expected['probability_seeds'].append(W.pack(pseed))
                for j, a in enumerate(data[1]):
                    contributions[j].append(W.scale(pseed, a))
        for child, seed in zip(children, terms):
            incoming[child].append(seed)
            expected['child_seeds'].append({'child': child, 'seed': W.pack(seed)})
            edge_count += 1
        if key == 'leaf0':
            audit.equal(row['upstream'], W.pack(upstream), 'Complete shared value path to leaf0',
                        target='reverse/leaf0/upstream')
        if key == 'shared_continuation0':
            audit.check(len(incoming[key]) == 2, 'Direct and reset-mediated edges both exist')
            audit.equal(row['upstream'], W.pack(upstream), 'Shared cotangent is sum of both incoming edges',
                        target='reverse/shared_continuation0/upstream')
        if key == 'reset_to_shared_continuation0':
            audit.equal(row['child_seeds'][0]['seed'], W.pack(upstream), 'Reset coefficient exactly one',
                        target='reverse/reset_to_shared_continuation0/child_seed')
        audit.equal(row, expected, 'Complete reverse record ' + key)
    gradient = tuple(W.total(x) for x in contributions)
    audit.check(edge_count == 11, 'Every complete reverse edge counted once')
    audit.equal(result['gradient'], [W.pack(x) for x in gradient], 'All shared-parameter contributions summed')
    audit.equal(result['gradient'][0], W.pack(gradient[0]), 'Total affine theta0 derivative counted once',
                target='gradient/0')
    return gradient


def curvature(model, direction):
    first, second, rows = {}, {}, []
    D = model['D']
    for n in model['nodes']:
        off = abs(M.dot(n['offset'][1], direction))
        kind, cs = n['kind'], n['children']
        if kind == 'leaf':
            a, b = off, F(0)
        elif kind == 'reset':
            a, b = first[cs[0]] + off, second[cs[0]]
        elif kind == 'expectation':
            a = sum((w * first[c] for c, w in zip(cs, n['weights'])), F(0)) + off
            b = sum((w * second[c] for c, w in zip(cs, n['weights'])), F(0))
        else:
            p1 = sum((abs(M.dot(jac, direction)) for _, jac in n['p']), F(0))
            v1, v2 = max(first[c] for c in cs), max(second[c] for c in cs)
            mean2 = 2 * p1 * v1 + v2
            var1 = 3 * p1 * D ** 2 + 4 * D * v1
            var2 = 8 * p1 * D * v1 + 4 * D * v2 + 2 * v1 ** 2 + 2 * (p1 * D + v1) ** 2
            a = n['gamma'] * (v1 + (D + n['beta'] * D ** 2 / 2) * p1 / 2) + off
            b = n['gamma'] * (mean2 + n['beta'] * var2 / 2 + n['beta'] * var1 ** 2 / (4 * n['h']))
        first[n['id']], second[n['id']] = W.bounded(a), W.bounded(b)
        rows.append({'id': n['id'], 'first_bound': W.rat(a), 'second_bound': W.rat(b)})
    return second[model['root']], rows


def fd(model, reference, result, gradient, audit):
    records = result['finite_differences']
    audit.check(type(records) is list and len(records) == 8, 'All two-step/four-direction FD records')
    observer = [{'index': 0, 'theta': reference['theta'],
                 'forward_sha256': hashlib.sha256(W.canonical(result['forward'])).hexdigest()}]
    counter = 0
    overlaps = []
    for dindex, direction in enumerate(model['directions']):
        B2, boundrows = curvature(model, direction)
        reverse_dot = W.total(W.scale(g, d) for g, d in zip(gradient, direction))
        for delta in (F(1, 256), F(1, 4096)):
            row = records[counter]
            minus = tuple(a - delta * d for a, d in zip(model['theta'], direction))
            plus = tuple(a + delta * d for a, d in zip(model['theta'], direction))
            label = 'FD' + str(counter)
            vm, _ = V.inspect(model, minus, row['minus_forward'], audit, label + '/minus')
            vp, _ = V.inspect(model, plus, row['plus_forward'], audit, label + '/plus')
            for theta, trace in ((minus, row['minus_forward']), (plus, row['plus_forward'])):
                observer.append({'index': len(observer), 'theta': [W.rat(x) for x in theta],
                    'forward_sha256': hashlib.sha256(W.canonical(trace)).hexdigest()})
            central = W.scale(W.minus(vp[model['root']], vm[model['root']]), F(1) / (2 * delta))
            error = B2 * delta / 2
            enclosure = W.plus(central, W.interval(-error, error))
            overlap = max(reverse_dot[0], enclosure[0]) <= min(reverse_dot[1], enclosure[1])
            expected = {'direction': reference['directions'][dindex], 'delta': W.rat(delta),
                'minus_forward': row['minus_forward'], 'plus_forward': row['plus_forward'],
                'curvature': boundrows, 'central_difference': W.pack(central),
                'derivative_error_bound': W.rat(error), 'certified_derivative_interval': W.pack(enclosure),
                'reverse_direction_interval': W.pack(reverse_dot), 'necessary_interval_overlap': overlap}
            audit.equal(row, expected, label + ': exact central difference and uniform Taylor remainder')
            audit.check(overlap, label + ': necessary interval intersection only')
            overlaps.append(overlap); counter += 1
    audit.check(len(observer) == 17 and audit.roots == 255, 'Seventeen forwards and 255 directed root witnesses')
    return observer, overlaps
