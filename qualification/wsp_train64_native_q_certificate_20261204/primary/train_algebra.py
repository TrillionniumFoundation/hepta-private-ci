"""Exact rational finite-graph analysis for the original TRAIN64 domain."""
from collections import defaultdict
from fractions import Fraction as F
import json
import struct


def floats(encoded):
    raw = bytes.fromhex(encoded)
    assert len(raw) % 8 == 0
    return list(struct.unpack('<' + 'd' * (len(raw) // 8), raw))


def words(encoded):
    return [F.from_float(x) for x in floats(encoded)]


def band(value):
    return {'lo': str(value[0]), 'hi': str(value[1]), 'display': [float(value[0]), float(value[1])]}


def expectation(probabilities, values, maximize):
    assert len(probabilities) == len(values) and probabilities
    assert all(0 <= lo <= hi <= 1 for lo, hi in probabilities)
    mass = [p[0] for p in probabilities]
    left = 1 - sum(mass)
    assert 0 <= left <= sum(hi-lo for lo, hi in probabilities)
    for i in sorted(range(len(values)), key=lambda i: (values[i], -i), reverse=maximize):
        add = min(left, probabilities[i][1] - mass[i])
        mass[i] += add; left -= add
    assert left == 0 and sum(mass) == 1
    return sum(p*v for p, v in zip(mass, values))


def expectation_band(edges, values, cancel_fee=False):
    probabilities = [e['probability'] for e in edges]
    low = [values[e['next']][0] - (0 if cancel_fee else e['fee']) for e in edges]
    high = [values[e['next']][1] - (0 if cancel_fee else e['fee']) for e in edges]
    return expectation(probabilities, low, False), expectation(probabilities, high, True)


def parse_rows(rows):
    out = []
    for i, row in enumerate(rows):
        assert row['native_state_index'] == i and row['feature_scores_bit_identical_to_native_node']
        scores = words(row['baseline_scores_f64_le_hex'])
        endpoint = words(row['reference_endpoint_f64_le_hex'])
        assert 0 <= endpoint[0] <= endpoint[1] <= 1
        edges = defaultdict(list)
        for edge in row['branches']:
            child = edge['next_native_state_index']
            assert rows[child]['state']['tick'] > row['state']['tick']
            fee, = words(edge['fee_f64_le_hex'])
            edges[edge['action']].append({'next': child, 'probability': tuple(words(edge['normalized_probability_f64_le_hex'])), 'fee': fee})
        terminal = max((a for a in (0,4,5) if row['legal'][a]), key=lambda a: (scores[a], -a))
        out.append({'state': row['state'], 'legal': row['legal'], 'scores': scores, 'terminal': terminal,
                    'endpoint': endpoint, 'edges': dict(edges), 'baseline': row['baseline_action']})
    return out


def q_values(row, values):
    lo, hi = row['endpoint']
    q = {0: (F(0),F(0)), 4: (1-2*hi,1-2*lo), 5: (2*lo-1,2*hi-1)}
    for action, edges in row['edges'].items():
        q[action] = expectation_band(edges, values)
    return {a: value for a, value in q.items() if row['legal'][a]}


def dynamic_program(rows, restricted):
    n = len(rows); values = [None]*n; chosen = [None]*n; ambiguities = []
    order = sorted(range(n), key=lambda i: (rows[i]['state']['tick'],i), reverse=True)
    for i in order:
        q = q_values(rows[i], values)
        if restricted:
            q = {a:v for a,v in q.items() if a in (1,2,3) or a == rows[i]['terminal']}
        choice = max(q, key=lambda a: (q[a][0],-a))
        chosen[i] = choice
        values[i] = max(v[0] for v in q.values()), max(v[1] for v in q.values())
        uncertain = [a for a,v in q.items() if a != choice and v[1] >= q[choice][0]]
        if uncertain:
            ambiguities.append({'native_state_index': i, 'selected': choice, 'overlapping_competitors': uncertain})
    actual = evaluate(rows, chosen)
    return {'selected': chosen, 'optimal_value_bounds': values, 'selected_policy_value': actual, 'ambiguities': ambiguities}


def evaluate(rows, actions):
    values = [None]*len(rows)
    for i in sorted(range(len(rows)), key=lambda i: (rows[i]['state']['tick'],i), reverse=True):
        values[i] = q_values(rows[i],values)[actions[i]]
    return values


def difference(rows, before, after, before_values, after_values):
    result = [None]*len(rows)
    for i in sorted(range(len(rows)), key=lambda i: (rows[i]['state']['tick'],i), reverse=True):
        independent = (after_values[i][0]-before_values[i][1], after_values[i][1]-before_values[i][0])
        if before[i] == after[i]:
            coupled = (F(0),F(0)) if before[i] in (0,4,5) else expectation_band(rows[i]['edges'][before[i]],result,True)
            result[i] = max(independent[0],coupled[0]),min(independent[1],coupled[1])
        else:
            result[i] = independent
        assert result[i][0] <= result[i][1]
    return result


def counts(bands):
    return {'total': len(bands), 'nonnegative': sum(lo>=0 for lo,hi in bands),
            'strict_negative': sum(hi<0 for lo,hi in bands), 'unresolved': sum(lo<0<=hi for lo,hi in bands),
            'exact_zero': sum(lo==hi==0 for lo,hi in bands)}


def charge_quotient(native, rows, free_values):
    by_key = {}; groups = []; membership = []
    for row in rows:
        state = dict(row['state']); state.pop('charges')
        key = json.dumps(state, sort_keys=True, separators=(',',':'))
        if key not in by_key:
            by_key[key] = len(groups); groups.append([])
        group = by_key[key]; groups[group].append(len(membership)); membership.append(group)
    bounds = [None]*len(groups); details = []; mismatches = []
    for g in sorted(range(len(groups)), key=lambda g: (rows[groups[g][0]]['state']['tick'],g), reverse=True):
        members = groups[g]; first = rows[members[0]]; maximum = F(0); edge_spreads = []
        for member in members:
            assert rows[member]['legal'] == first['legal'] and rows[member]['endpoint'] == first['endpoint']
        for action in first['edges']:
            variants = []
            for member in members:
                variants.append(sorted(rows[member]['edges'][action], key=lambda e: (membership[e['next']],e['probability'])))
            shape = [(membership[e['next']],e['probability']) for e in variants[0]]
            assert all([(membership[e['next']],e['probability']) for e in variant] == shape for variant in variants)
            spreads = [max(v[j]['fee'] for v in variants)-min(v[j]['fee'] for v in variants) for j in range(len(shape))]
            continuation = [spread+bounds[child] for spread,(child,probability) in zip(spreads,shape)]
            maximum = max(maximum,expectation([p for child,p in shape],continuation,True))
            edge_spreads.extend(spreads)
        bounds[g] = maximum
        # If all intervals are correct, optimum variation cannot exceed the fee bound.
        lo = max(free_values[i][0] for i in members)
        hi = min(free_values[i][1] for i in members)
        assert lo-hi <= maximum
        if len(members)>1:
            actions = sorted({rows[i]['baseline'] for i in members})
            terminals = sorted({rows[i]['terminal'] for i in members})
            hidden_words = {native[i]['feature_hidden_f64_le_hex'] for i in members}
            details.append({'members':members,'baseline_actions':actions,'terminal_winners':terminals,
                'distinct_hidden_vectors':len(hidden_words),'future_fee_spread_bound':str(maximum),
                'maximum_edge_fee_spread':str(max(edge_spreads,default=F(0)))})
            if len(actions)>1:
                mismatches.append(len(details)-1)
    return {'groups':len(groups),'charge_variant_groups':len(details),'action_inconsistent_groups':len(mismatches),
            'terminal_inconsistent_groups':sum(len(x['terminal_winners'])>1 for x in details),
            'maximum_fee_rounding_variation':str(max(bounds,default=F(0))),
            'maximum_fee_rounding_variation_display':float(max(bounds,default=F(0))),
            'all_topology_and_reference_probability_words_match':True,
            'unrestricted_value_variation_consistent_with_bound':True,'details':details}


def controls():
    assert expectation([(F(1,4),F(3,4)),(F(1,4),F(3,4))],[F(-2),F(4)],False)==F(-1,2)
    assert expectation([(F(1,4),F(3,4)),(F(1,4),F(3,4))],[F(-2),F(4)],True)==F(5,2)
    # A nonzero stationarity residual cannot be dropped in a contradiction proof.
    assert F(1)-16*abs(F(1)) < 0
    # A repeated identical feature with incompatible margins has a strict witness.
    assert -((F(-1)*F(1,2))+(F(-1)*F(1,2)))-16*abs(F(1,2)-F(1,2)) == 1
    return ['simplex_box_min','simplex_box_max','stationarity_residual_penalty','conflicting_identical_feature_targets']
