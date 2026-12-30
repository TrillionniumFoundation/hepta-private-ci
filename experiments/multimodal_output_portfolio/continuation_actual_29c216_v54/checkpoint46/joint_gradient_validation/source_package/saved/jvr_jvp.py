"""Saved raw-moment JVP replay by rational relations, with no root search."""
from fractions import Fraction as F
import jvr_words as W
import jvr_model as M


def inspect(model, reference, originals, root_words, gradient, audit):
    audit.check(type(originals) is dict and set(originals) == {'schema', 'passes'} and
                originals['schema'] == 'ndu.joint-validation.jvp-originals.v1' and
                type(originals['passes']) is list and len(originals['passes']) == 4,
                'Four independent original directional returns')
    audit.check(type(root_words) is dict and set(root_words) == {'schema', 'records', 'observer_semantics'} and
                root_words['schema'] == 'ndu.joint-validation.jvp-root-observer.v1' and
                root_words['observer_semantics'] == 'call_original_once_save_original_return_no_new_root' and
                type(root_words['records']) is list and len(root_words['records']) == 40,
                'All forty observed original scalar root returns')
    cursor, comparisons = 0, []
    for pass_index, (direction, saved) in enumerate(zip(model['directions'], originals['passes'])):
        audit.check(type(saved) is dict and set(saved) == {'direction', 'result'}, 'Exact JVP pass envelope')
        audit.equal(saved['direction'], reference['directions'][pass_index], 'JVP declared direction ' + str(pass_index))
        result = saved['result']
        values, slopes, rows = {}, {}, []
        local_index = 0
        for n in model['nodes']:
            key, kind, cs = n['id'], n['kind'], n['children']
            off = M.at(n['offset'], model['theta'])
            offprime = M.dot(n['offset'][1], direction)
            if kind == 'leaf':
                value, slope = W.point(off), W.point(offprime)
            elif kind == 'reset':
                value = W.plus(values[cs[0]], W.point(off))
                slope = W.plus(slopes[cs[0]], W.point(offprime))
            elif kind == 'expectation':
                value = W.plus(W.total(W.scale(values[c], w) for c, w in zip(cs, n['weights'])), W.point(off))
                slope = W.plus(W.total(W.scale(slopes[c], w) for c, w in zip(cs, n['weights'])), W.point(offprime))
            else:
                p = tuple(M.at(x, model['theta']) for x in n['p'])
                dp = tuple(M.dot(x[1], direction) for x in n['p'])
                v, dv = tuple(values[c] for c in cs), tuple(slopes[c] for c in cs)
                mean = W.total(W.scale(x, w) for x, w in zip(v, p))
                moment2 = W.total(W.scale(W.square(x), w) for x, w in zip(v, p))
                variance = W.intersection(W.minus(moment2, W.square(mean)), W.interval(F(0), model['D'] ** 2 / 4))
                rad = W.plus(W.point(F(1)), W.scale(variance, F(1) / n['h']))
                endpoints = []
                for endpoint in rad:
                    savedroot = root_words['records'][cursor]
                    audit.check(type(savedroot) is dict and set(savedroot) ==
                                {'index', 'jvp_index', 'local_index', 'radicand', 'root'}, 'Complete root observer row')
                    audit.equal([savedroot['index'], savedroot['jvp_index'], savedroot['local_index']],
                                [cursor, pass_index, local_index], 'Original root call order ' + str(cursor))
                    audit.equal(savedroot['radicand'], W.rat(endpoint), 'Original JVP root input ' + str(cursor))
                    audit.check(1 <= endpoint <= 65, 'Original JVP root admitted range')
                    endpoints.append(audit.root(savedroot['root'], W.point(endpoint), 'JVP root ' + str(cursor)))
                    cursor += 1; local_index += 1
                root = W.interval(endpoints[0][0], endpoints[1][1])
                dm = W.total(W.plus(W.scale(x, dw), W.scale(dx, w)) for x, dx, w, dw in zip(v, dv, p, dp))
                dm2 = W.total(W.plus(W.scale(W.square(x), dw), W.scale(W.product(x, dx), 2 * w))
                              for x, dx, w, dw in zip(v, dv, p, dp))
                dvar = W.minus(dm2, W.scale(W.product(mean, dm), F(2)))
                G = W.minus(mean, W.scale(W.minus(root, W.point(F(1))), n['h'] * n['beta']))
                dG = W.minus(dm, W.scale(W.quotient(dvar, root), n['beta'] / 2))
                value = W.plus(W.scale(G, n['gamma']), W.point(off))
                slope = W.plus(W.scale(dG, n['gamma']), W.point(offprime))
            values[key], slopes[key] = W.intersection(value, model['ranges'][key]), slope
            rows.append({'id': key, 'value': W.pack(values[key]), 'directional_derivative': W.pack(slope)})
        expected = {'schema': 'ndu.joint-gradient.raw-moment-jvp.v1', 'root': model['root'],
            'value': W.pack(values[model['root']]), 'directional_derivative': W.pack(slopes[model['root']]),
            'trace': rows, 'uses_reverse_q_or_g': False, 'imports_producer': False,
            'actual_model_gradient_qualified': False}
        audit.equal(result, expected, 'Complete independent raw-moment JVP pass ' + str(pass_index))
        audit.check(local_index == 10, 'Exactly two original roots per five risk nodes')
        reverse_dot = W.total(W.scale(g, d) for g, d in zip(gradient, direction))
        jvp = slopes[model['root']]
        intersects = max(reverse_dot[0], jvp[0]) <= min(reverse_dot[1], jvp[1])
        audit.check(intersects, 'Necessary raw-moment versus reverse directional overlap ' + str(pass_index))
        comparisons.append({'direction': reference['directions'][pass_index], 'reverse': W.pack(reverse_dot),
                            'raw_moment': W.pack(jvp), 'necessary_overlap': intersects,
                            'overlap_alone_proves_gradient': False})
    audit.check(cursor == 40 and audit.roots == 295, 'All original scalar root witnesses consumed exactly once')
    return comparisons
