"""Check every saved forward node; square witnesses replace all root solves."""
from fractions import Fraction as F
import jvr_words as W
import jvr_model as M


def point_row(row, p, children, h, beta, audit, label):
    # Raw second moment is independent of the producer's centered point sum.
    mean = sum((a * b for a, b in zip(p, children)), F(0))
    variance = sum((a * b * b for a, b in zip(p, children)), F(0)) - mean * mean
    audit.check(variance >= 0, label + ': nonnegative exact raw-moment variance')
    rad = W.point(1 + variance / h)
    root = audit.root(row['sqrt'], rad, label)
    G = W.minus(W.point(mean + h * beta), W.scale(root, h * beta))
    expected = {'mean': W.rat(mean), 'variance': W.rat(variance),
                'radicand': W.pack(rad), 'sqrt': W.pack(root), 'G': W.pack(G)}
    audit.equal(row, expected, label + ': complete point-risk return')
    return G


def inspect(model, theta, trace, audit, label, central=False):
    audit.check(type(trace) is list and len(trace) == len(model['nodes']) and len(theta) == 3
                and all(abs(x) <= r for x, r in zip(theta, model['radii'])), label + ': complete registered point')
    values, risks = {}, {}
    for node, row in zip(model['nodes'], trace):
        key, kind, children = node['id'], node['kind'], node['children']
        name = label + '/' + key
        offset = M.at(node['offset'], theta)
        expected = {'id': key, 'kind': kind, 'offset': W.rat(offset)}
        if kind == 'leaf':
            value = W.point(offset)
        elif kind == 'reset':
            value = W.plus(values[children[0]], W.point(offset))
        elif kind == 'expectation':
            value = W.plus(W.total(W.scale(values[c], w) for c, w in zip(children, node['weights'])),
                           W.point(offset))
        else:
            p = tuple(M.at(x, theta) for x in node['p'])
            v = tuple(values[c] for c in children)
            audit.check(min(p) > 0 and sum(p) == 1, name + ': actual normalized positive law')
            lower = point_row(row['lower_point'], p, tuple(x[0] for x in v), node['h'], node['beta'],
                              audit, name + '/lower')
            upper = point_row(row['upper_point'], p, tuple(x[1] for x in v), node['h'], node['beta'],
                              audit, name + '/upper')
            value = W.plus(W.scale(W.interval(lower[0], upper[1]), node['gamma']), W.point(offset))
            mean = W.total(W.scale(x, w) for x, w in zip(v, p))
            variance = W.total(W.scale(W.square(W.minus(v[i], v[j])), p[i] * p[j])
                               for i in range(len(p)) for j in range(i + 1, len(p)))
            rad = W.plus(W.point(F(1)), W.scale(variance, F(1) / node['h']))
            root = audit.root(row['seed_sqrt'], rad, name + '/seed')
            q, g = [], []
            for i, (w, x) in enumerate(zip(p, v)):
                d = W.minus(x, mean)
                qi = W.scale(W.minus(W.point(F(1)), W.scale(W.quotient(d, root), node['beta'])), w)
                qi = W.intersection(qi, W.interval(w * (1 - node['beta'] * model['D']),
                                                    min(F(1), w * (1 + node['beta'] * model['D']))))
                gi = W.minus(x, W.scale(W.quotient(W.square(d), root), node['beta'] / 2))
                q.append(qi); g.append(gi)
            audit.check(W.total(q)[0] <= 1 <= W.total(q)[1], name + ': cash-additivity seed sum encloses one')
            expected.update(p=[W.rat(x) for x in p], lower_point=row['lower_point'], upper_point=row['upper_point'],
                seed_mean=W.pack(mean), seed_variance=W.pack(variance), seed_radicand=W.pack(rad),
                seed_sqrt=W.pack(root), q=[W.pack(x) for x in q], g=[W.pack(x) for x in g])
            risks[key] = {'q': tuple(q), 'g': tuple(g), 'p': p}
            if central and key == 'shared_continuation0':
                audit.equal(row['g'], [W.pack(x) for x in g], name + ': probability derivative g',
                            target='forward/shared_continuation0/g')
            if central and key == model['root']:
                audit.equal(row['q'], [W.pack(x) for x in q], name + ': initial-risk value seed q',
                            target='forward/fixed_mu_initial_risk/q')
        value = W.intersection(value, model['ranges'][key])
        expected['value'] = W.pack(value)
        audit.equal(row, expected, name + ': complete forward record')
        values[key] = value
    return values, risks
