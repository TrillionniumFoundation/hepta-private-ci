"""Fixed-law finite NDU control with all-action own-child Bellman bounds.

Only standard-library rational arithmetic. No model, codec or native runtime.
A maximum lower endpoint is never identified with an exact argmax.
"""
from fractions import Fraction as F
from math import isqrt

K = (F(-1, 16), F(1))
P, GAMMA = F(1, 2000), F(4, 5)
FLOW_H, FLOW_BETA = F(1, 4), F(1, 2)
INITIAL_H, INITIAL_BETA = F(1, 2), F(1, 4)
TIE = ('stop', 'flow:U', 'flow:TA', 'flow:IV', 'reset')
BITS = 128


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(type(value) is F and max(abs(value.numerator).bit_length(),
                                   value.denominator.bit_length()) <= 8192,
            'Bounded exact Fraction required')
    return value


def in_box(interval):
    require(type(interval) is tuple and len(interval) == 2, 'Outward rational interval')
    lo, hi = (rational(x) for x in interval)
    require(K[0] <= lo <= hi <= K[1], 'Whole value interval in K')
    return interval


def root_enclosure(radical):
    radical = rational(radical)
    require(radical >= 0, 'Nonnegative radical')
    grid = 1 << BITS
    n = isqrt((radical.numerator << (2 * BITS)) // radical.denominator)
    low = F(n, grid)
    high = low if low * low == radical else F(n + 1, grid)
    require(low * low <= radical <= high * high, 'Exact squared enclosure')
    return low, high


def point_risk(p, values, h, beta):
    require(len(p) == len(values) and len(p) in (2, 16), 'Full finite law')
    require(all(rational(x) > 0 for x in p) and sum(p, F(0)) == 1,
            'Strictly positive normalized law')
    require(all(K[0] <= rational(x) <= K[1] for x in values), 'Full child domain')
    require((h, beta) in ((FLOW_H, FLOW_BETA), (INITIAL_H, INITIAL_BETA)),
            'Frozen NDU parameters')
    mean = sum((a * b for a, b in zip(p, values)), F(0))
    variance = sum((a * (b - mean) ** 2 for a, b in zip(p, values)), F(0))
    radical = 1 + variance / h
    square = root_enclosure(radical)
    interval = (mean - h * beta * (square[1] - 1),
                mean - h * beta * (square[0] - 1))
    return {'p': p, 'values': values, 'h': h, 'beta': beta, 'mean': mean,
            'variance': variance, 'radical': radical, 'square_root': square,
            'value': interval}


def box_risk(p, boxes, h, beta):
    for box in boxes:
        in_box(box)
    low = point_risk(p, tuple(x[0] for x in boxes), h, beta)
    high = point_risk(p, tuple(x[1] for x in boxes), h, beta)
    interval = (low['value'][0], high['value'][1])
    in_box(interval)
    return {'children': boxes, 'low_point': low, 'high_point': high,
            'value': interval, 'monotonicity_domain': K}


def validate(graph):
    require(type(graph) is dict and set(graph) == {'schema', 'nodes', 'roots',
            'prefix_costs', 'policy', 'case'}, 'Complete graph fields')
    require(graph['schema'] == 'ndu.finite-bellman.input.v1', 'Graph schema')
    nodes = graph['nodes']
    require(type(nodes) is dict and 2 <= len(nodes) <= 422, 'Complete finite node map')
    order = {name: index for index, name in enumerate(nodes)}
    require(all(type(name) is str and 1 <= len(name) <= 80 for name in nodes), 'Node identifiers')
    require(type(graph['roots']) is tuple and len(graph['roots']) == 2
            and len(set(graph['roots'])) == 2 and all(x in nodes for x in graph['roots']),
            'Two distinct request roots')
    require(type(graph['prefix_costs']) is tuple and len(graph['prefix_costs']) == 2
            and all(0 <= rational(x) <= F(1, 16) for x in graph['prefix_costs']), 'Fixed root prefix costs')
    require(type(graph['policy']) is dict and set(graph['policy']) == set(nodes), 'Complete current policy')
    for key, node in nodes.items():
        require(type(node) is dict and set(node) == {'hard', 'emit', 'decision',
                'entry', 'features', 'actions'}, 'Whole fixed-state record')
        require(0 <= rational(node['hard']) <= 1, 'Hard value in [0,1]')
        require(0 <= rational(node['emit']) <= F(1,16)
                and type(node['decision']) is F and node['decision'] in (F(0), P)
                and type(node['entry']) is F and node['entry'] in (F(0), P), 'Exact fees')
        require(type(node['features']) is tuple and len(node['features']) == 9
                and all(type(x) is F for x in node['features']), 'Nine exact features')
        acts = node['actions']
        require(type(acts) is dict and 'stop' in acts and set(acts) <= set(TIE), 'Legal actions')
        require(tuple(acts) == tuple(a for a in TIE if a in acts), 'Stable action order')
        require(acts['stop'] == {} and graph['policy'][key] in acts, 'Legal current action')
        for action, spec in acts.items():
            require(type(spec) is dict, 'Action descriptor')
            if action == 'stop':
                continue
            if action == 'reset':
                require(set(spec) == {'child'}, 'One reset successor')
                kids = (spec['child'],)
            else:
                require(set(spec) == {'children', 'probabilities', 'fee'}, 'Complete flow descriptor')
                kids, ps = spec['children'], spec['probabilities']
                require(type(kids) is tuple and len(kids) == len(set(kids)) == 16, 'Sixteen distinct atom successors')
                require(type(ps) is tuple and len(ps) == 16 and all(rational(x) > 0 for x in ps)
                        and sum(ps, F(0)) == 1, 'Full-support exact flow law')
                require(0 <= rational(spec['fee']) <= F(1,16), 'Nonnegative flow tariff')
            require(all(x in nodes and order[x] > order[key] for x in kids), 'Complete finite DAG')
    return nodes


def backup(node, action, table):
    d = node['decision']
    if action == 'stop':
        v = node['hard'] - node['emit'] - d
        return {'value': (v, v), 'risk': None, 'children': ()}
    spec = node['actions'][action]
    if action == 'reset':
        box = table[spec['child']]
        return {'value': (box[0] - P - d, box[1] - P - d), 'risk': None, 'children': (spec['child'],)}
    kids = spec['children']
    risk = box_risk(spec['probabilities'], tuple(table[x] for x in kids), FLOW_H, FLOW_BETA)
    interval = tuple(GAMMA * (x - spec['fee']) - node['entry'] - d for x in risk['value'])
    return {'value': interval, 'risk': risk, 'children': kids}


def evaluate(graph, policy, *, all_policies=False):
    nodes = validate(graph)
    require(policy is None or (type(policy) is dict and set(policy) == set(nodes)
            and all(policy[x] in nodes[x]['actions'] for x in nodes)), 'Full legal supplied policy')
    require(not all_policies or policy is None, 'Whole-policy domain is not a selected policy')
    values, actions = {}, {}
    for key in reversed(tuple(nodes)):
        qs = {a: backup(nodes[key], a, values) for a in nodes[key]['actions']}
        for q in qs.values():
            in_box(q['value'])
        actions[key] = qs
        if policy is not None:
            values[key] = qs[policy[key]]['value']
        else:
            lows, highs = [q['value'][0] for q in qs.values()], [q['value'][1] for q in qs.values()]
            values[key] = ((min(lows) if all_policies else max(lows)), max(highs))
        in_box(values[key])
    roots = tuple(tuple(v - fee for v in values[key])
                  for key, fee in zip(graph['roots'], graph['prefix_costs']))
    for interval in roots:
        in_box(interval)
    initial = box_risk((F(1,2), F(1,2)), roots, INITIAL_H, INITIAL_BETA)
    return {'values': values, 'actions': actions, 'root_values_after_prefix': roots, 'initial': initial}


def probability_bound(p, errors):
    require(len(p) == len(errors) == 16 and all(rational(x) > 0 for x in p)
            and sum(p, F(0)) == 1 and all(rational(x) >= 0 for x in errors), 'Full LP vectors')
    lower = tuple(F(15,32) * x for x in p)
    upper = tuple(min(F(1), F(49,32) * x) for x in p)
    weights = list(lower)
    remaining = 1 - sum(weights, F(0))
    for i in sorted(range(16), key=lambda j: (-errors[j], j)):
        take = min(remaining, upper[i] - weights[i])
        weights[i] += take
        remaining -= take
    require(remaining == 0 and sum(weights, F(0)) == 1, 'All LP mass assigned')
    value = sum((q * e for q, e in zip(weights, errors)), F(0))
    require(value <= max(errors), 'Probability bound no looser than maximum')
    return {'p': p, 'errors': errors, 'lower': lower, 'upper': upper,
            'weights': tuple(weights), 'value': value}


def analyze(graph):
    nodes = validate(graph)
    whole = evaluate(graph, None, all_policies=True)
    own, optimum = evaluate(graph, graph['policy']), evaluate(graph, None)
    residuals, errors, continuation = {}, {}, {}
    for key in reversed(tuple(nodes)):
        qs, current = own['actions'][key], own['values'][key]
        low = max(F(0), max(v['value'][0] for v in qs.values()) - current[1])
        high = max(v['value'][1] for v in qs.values()) - current[0]
        require(0 <= low <= high, 'Consistent same-own-child residual, no silent repair')
        residuals[key] = low, high
        edges = {}
        for action, spec in nodes[key]['actions'].items():
            if action == 'stop':
                edges[action] = {'value': F(0), 'lp': None}
            elif action == 'reset':
                edges[action] = {'value': errors[spec['child']], 'lp': None}
            else:
                lp = probability_bound(spec['probabilities'], tuple(errors[x] for x in spec['children']))
                edges[action] = {'value': GAMMA * lp['value'], 'lp': lp}
        continuation[key] = edges
        errors[key] = high + max(x['value'] for x in edges.values())
    er = tuple(errors[x] for x in graph['roots'])
    propagated = (81 * max(er) + 47 * min(er)) / 128
    uo, up = optimum['initial']['value'], own['initial']['value']
    direct, lower = max(F(0), uo[1] - up[0]), max(F(0), uo[0] - up[1])
    upper = min(propagated, direct)
    require(lower <= upper, 'Propagated bound covers the direct lower gap')
    improved, strict = dict(graph['policy']), []
    for key, node in nodes.items():
        best = max(node['actions'], key=lambda a: own['actions'][key][a]['value'][0])
        if own['actions'][key][best]['value'][0] > own['values'][key][1]:
            improved[key] = best
            strict.append(key)
    improvement = evaluate(graph, improved)
    groups, aliases = {}, []
    for key, node in nodes.items():
        groups.setdefault((node['features'], tuple(node['actions'])), []).append(key)
    for keys in groups.values():
        if len(keys) < 2:
            continue
        regrets = {}
        for action in nodes[keys[0]]['actions']:
            lo = max(max(F(0), optimum['values'][k][0] - optimum['actions'][k][action]['value'][1]) for k in keys)
            hi = max(optimum['values'][k][1] - optimum['actions'][k][action]['value'][0] for k in keys)
            regrets[action] = lo, hi
        eta = min(v[0] for v in regrets.values()), min(v[1] for v in regrets.values())
        aliases.append({'nodes': tuple(keys), 'regrets': regrets, 'eta': eta,
                        'strict_no_common_optimal_action': eta[0] > 0})
    return {'schema': 'ndu.finite-bellman.analysis.v1', 'case': graph['case'],
            'whole_policy_domain': whole, 'own': own, 'optimal': optimum,
            'residuals_from_all_own_children': residuals, 'continuation_bounds': continuation,
            'node_error_bounds': errors, 'propagated_initial_upper': propagated,
            'direct_initial_upper': direct, 'initial_gap_interval': (lower, upper),
            'interval_safe_policy': improved, 'strict_local_changes': tuple(strict),
            'improved': improvement, 'feature_aliases': tuple(aliases),
            'full_graph_optimum_is_offline': True, 'continuous_parameter_optimum_claimed': False,
            'linear_actor_representability_claimed': False, 'real_media_run_claimed': False}
