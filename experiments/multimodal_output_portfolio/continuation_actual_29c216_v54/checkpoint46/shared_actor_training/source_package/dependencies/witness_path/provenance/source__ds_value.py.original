"""Finite-class envelopes and deployable selections have separate recursions."""
from fractions import Fraction as F
import gc_contract as G
import jw_exact as X
import jw_law_risk as risk
import ds_contract as C
import ds_budget as budget

CLASSES = ('static:U', 'static:TA', 'static:IV', 'dynamic', 'diagnostic')
MAX_ENCLOSURES = 160


class ValueWork:
    def __init__(self, gate):
        self.gate, self.enclosures = gate, 0

    def evaluate(self, probabilities, values, h, beta):
        self.gate()
        self.enclosures += 1
        C.need(self.enclosures <= MAX_ENCLOSURES, 'Whole two-row/class/outer-risk work cap')
        return risk.enclosure(probabilities, values, h, beta)


def diagnostic_share(signal):
    words = tuple(X.word(float(s.probability_plus[0])) for s in signal['signals'])
    values = tuple(X.from_word(w) for w in words)
    difference = X.bounded(values[0] + values[1] - values[2] - values[3])
    chosen = 'TA' if difference > 0 else 'IV' if difference < 0 else 'U'
    return chosen, {'probability_words_TAIV': words, 'difference': X.pair(difference),
                    'share_id': chosen, 'uses_targets': False}


def allowed_shares(row, node, class_name):
    available = budget.legal(node, row.fees)['shares']
    if not available:
        return (), None
    if node['key'] == 'root':
        C.need(available == ('U',), 'All policies use the same actual warm-up')
        return ('U',), None
    if class_name == 'dynamic':
        return available, None
    if class_name.startswith('static:'):
        chosen = class_name.split(':', 1)[1]
        C.need(chosen in available, 'Same fixed share at every legal post-warmup state')
        return (chosen,), None
    C.need(class_name == 'diagnostic', 'Fixed comparison class')
    chosen, record = diagnostic_share(row.signals[node['key']]['value'])
    C.need(chosen in available, 'Predeclared diagnostic share is actually available')
    return (chosen,), record


def candidate(row, node, action, hard, table, work):
    if action == 'stop':
        value = hard - row.fees['emit']
        return X.interval(value, value), None, ()
    if action == 'reset':
        child = node['children']['reset']
        lo, hi = X.ends(table[child]['value'])
        return X.interval(lo - C.P, hi - C.P), None, (child,)
    C.need(action.startswith('flow:'), 'One legal flow/share action')
    share_id = action.split(':', 1)[1]
    children = node['children']['flows'][share_id]
    C.need(len(children) == 16, 'Complete same-parent joint atom law')
    p = tuple(X.unpair(v) for v in row.signals[node['key']]['value']['law']['p'])
    record = work.evaluate(p, [table[k]['value'] for k in children], C.FLOW_H, C.FLOW_BETA)
    lo, hi = X.ends(record['value'])
    entry = F(0) if node['entry_paid'] else C.P
    return X.interval((lo - row.fees['flow']) / C.ALPHA - entry,
                      (hi - row.fees['flow']) / C.ALPHA - entry), record, children


def one_class(row, scores, class_name, retain, work):
    C.need(class_name in CLASSES and set(scores) == set(row.nodes), 'Complete same hard table for every class')
    optimal, own, refs, selections = {}, {}, {}, {}
    for key in reversed(tuple(row.nodes)):
        work.gate()
        node = row.nodes[key]
        hard_record = scores[key]['value']
        C.need(hard_record['node_identity'] == node['identity'], 'Hard return is from this current parent')
        hard = hard_record['hard']['joint']
        C.need(type(hard) is F and 0 <= hard <= 1, 'Exact same joint hard quality')
        legal = budget.legal(node, row.fees)
        shares, diagnostic = allowed_shares(row, node, class_name)
        actions = ('stop',) + tuple('flow:' + s for s in shares) + (('reset',) if legal['reset'] else ())
        q_values, all_risk, child_keys = {}, {}, {}
        for action in actions:
            q_values[action], all_risk[action], child_keys[action] = candidate(row, node, action, hard, optimal, work)
        ordered = tuple(a for a in C.ACTION_TIE if a in q_values)
        chosen = max(ordered, key=lambda a: X.ends(q_values[a])[0])
        d = C.P if node['remaining_flows'] else F(0)
        envelope = X.intersect_box(X.interval(max(X.ends(v)[0] for v in q_values.values()) - d,
                                              max(X.ends(v)[1] for v in q_values.values()) - d))
        optimal[key] = envelope
        # Evaluate the selected policy on its own children, never the optimal envelope.
        selected, selected_risk, selected_children = candidate(row, node, chosen, hard, own, work)
        lower, upper = X.ends(selected)
        policy = X.intersect_box(X.interval(lower - d, upper - d))
        own[key] = policy
        selections[key] = chosen
        record = {'schema': 'ndu.dynamic-share.class-node-value.v1', 'class': class_name,
            'row': row.index, 'key': key, 'node_identity': node['identity'],
            'hard_receipt': scores[key]['receipt'], 'legal': legal, 'allowed_shares': shares,
            'diagnostic_rule': diagnostic, 'decision_charge': X.pair(d), 'envelope_Q': q_values,
            'envelope_risk': all_risk, 'optimal_envelope': envelope,
            'choice': chosen, 'choice_tie_order': C.ACTION_TIE,
            'selected_Q_from_own_children': selected, 'selected_risk': selected_risk,
            'own_policy_value': policy, 'true_argmax_from_overlapping_intervals': False,
            'envelope_child_receipts': {a: tuple(refs[k] for k in child_keys[a]) for a in actions},
            'own_child_receipts': tuple(refs[k] for k in selected_children)}
        refs[key] = G.keep(retain, 'ds.complete_class_node_value', record)
    def after_root(value):
        a, b = X.ends(value['value'])
        return X.intersect_box(X.interval(a - row.fees['root'], b - row.fees['root']))
    result = {'schema': 'ndu.dynamic-share.class-row-value.v1', 'class': class_name, 'row': row.index,
        'root_identity': row.root.identity, 'root_node_identity': row.nodes['root']['identity'],
        'root_value_receipt': refs['root'], 'common_prefix_cost': X.pair(row.fees['root']),
        'optimal_envelope': after_root(optimal['root']), 'own_policy_value': after_root(own['root']),
        'all_node_count': len(row.nodes), 'chosen_policy': selections,
        'online_target_free_controller_claimed': False, 'weights_updated': False}
    return {'value': result, 'receipt': G.keep(retain, 'ds.complete_class_row_value', result),
            'nodes': {'optimal': optimal, 'own': own}, 'node_receipts': refs, 'chosen_policy': selections}


def evaluate(rows, scores, embedding, retain, gate):
    C.need(len(rows) == len(scores) == len(embedding) == 2, 'Two fixed requests, no request reweighting')
    work = ValueWork(gate)
    profiles = tuple({name: one_class(row, score, name, retain, work) for name in CLASSES}
                     for row, score in zip(rows, scores))
    frozen_parent_law = risk.initial_law(X.word(float(embedding[0][0, 0, 0])),
                                       X.word(float(embedding[1][0, 0, 0])))
    measures = {'mu': C.EXTERNAL_MU, 'parent_nu': tuple(X.unpair(v) for v in frozen_parent_law['nu'])}
    def aggregate(label, names):
        chosen = tuple(profiles[i][names[i]] for i in range(2))
        output = {}
        for measure, p in measures.items():
            output[measure] = {}
            for kind in ('optimal_envelope', 'own_policy_value'):
                output[measure][kind] = work.evaluate(p, [v['value'][kind]['value'] for v in chosen],
                                                     C.INITIAL_H, C.INITIAL_BETA)
        record = {'schema': 'ndu.dynamic-share.two-request-value.v1', 'candidate': label,
            'row_classes': names, 'row_value_receipts': tuple(v['receipt'] for v in chosen),
            'row_values': tuple(v['value'] for v in chosen), 'measures': output,
            'external_mu': tuple(X.pair(x) for x in C.EXTERNAL_MU),
            'parent_nu_frozen': frozen_parent_law, 'outer_risk_is_explicit_static_request_risk': True}
        return {'value': record, 'receipt': G.keep(retain, 'ds.complete_candidate_value', record)}
    static = {}
    for left in C.SHARE_IDS:
        for right in C.SHARE_IDS:
            label = left + '_' + right
            static[label] = aggregate(label, ('static:' + left, 'static:' + right))
    dynamic = aggregate('dynamic', ('dynamic', 'dynamic'))
    diagnostic = aggregate('diagnostic', ('diagnostic', 'diagnostic'))
    dynamic_value = dynamic['value']['measures']['mu']['own_policy_value']['value']
    dynamic_lower, dynamic_upper = X.ends(dynamic_value)
    largest_static_upper = max(X.ends(v['value']['measures']['mu']['optimal_envelope']['value'])[1]
                               for v in static.values())
    gaps = {k: X.pair(dynamic_lower - X.ends(v['value']['measures']['mu']['optimal_envelope']['value'])[1])
            for k, v in static.items()}
    static_advantages = {k: X.pair(X.ends(v['value']['measures']['mu']['own_policy_value']['value'])[0] - dynamic_upper)
                         for k, v in static.items()}
    strict_static = tuple(k for k, v in static_advantages.items() if X.unpair(v) > 0)
    C.need(not (dynamic_lower > largest_static_upper and strict_static), 'Mutually exclusive strict own-policy comparisons')
    result = {'schema': 'ndu.dynamic-share.all-comparison-values.v1', 'static_pairs': static,
        'uniform_alias': 'U_U', 'global_static_aliases': ('U_U', 'TA_TA', 'IV_IV'),
        'dynamic': dynamic, 'diagnostic': diagnostic,
        'dynamic_own_lower_minus_each_static_upper': gaps,
        'strict_value_separation': dynamic_lower > largest_static_upper,
        'static_own_lower_minus_dynamic_own_upper': static_advantages,
        'strict_static_policy_advantage': strict_static,
        'maximum_static_upper': X.pair(largest_static_upper),
        'dynamic_own_interval': dynamic_value,
        'witness_required_before_strict_dynamic_gain': True,
        'value_enclosures': work.enclosures, 'square_root_constructions': 2 * work.enclosures,
        'maximum_value_enclosures': MAX_ENCLOSURES,
        'new_model_calls_during_valuation': 0, 'new_hard_target_releases': 0,
        'grid_continuous_simplex_optimum_claimed': False}
    return {'value': result, 'receipt': G.keep(retain, 'ds.complete_comparison_values', result),
            'profiles': profiles, 'work': work}
