"""Additional saved-value comparisons, with no new endpoint or policy search.

Old endpoint-law results are inputs and are never modified. Fixed mu changes
only the initial aggregation. Downstream laws, fees, children and original
policy actions remain at their actual endpoint values.
"""
from fractions import Fraction as F
import td_contract as C
from td_exact import pair, ends, interval, wire

CATEGORIES = ('optimal', 'feasible_witness', 'original_own_policy', 'actor_policy')
MU = (F(1, 2), F(1, 2))


def source_anchor(ep):
    rows = ep['rows']
    C.need([r['row'] for r in rows] == [0, 1]
        and rows[0]['W_sha256'] == rows[1]['W_sha256'],
        'Both actual fixed-reference rows use this endpoint owner')
    return {'endpoint': ep['endpoint'], 'W_sha256': rows[0]['W_sha256'],
        'initial_law_sequence': ep['initial_sequence'],
        'initial_value_sequence': ep['saved_initial_value_sequence'],
        'actual_nu': [pair(x) for x in ep['nu']],
        'producer_saved_own_U': ep['saved_own_U'],
        'rows': [{k: row[k] for k in ('row', 'W_sha256', 'packet_identity',
            'generation_index_sequence', 'root_sequence',
            'observed_packet_request_sequence', 'row_value_sequence')}
            | {'root_node_identity': row['nodes']['root']['identity'],
               'fees': wire(row['fees'])} for row in rows]}


def sign_of(lo, hi):
    if lo > 0:
        return 'STRICT_POSITIVE'
    if hi < 0:
        return 'STRICT_NEGATIVE'
    if lo == hi == 0:
        return 'EXACT_ZERO'
    return 'UNRESOLVED_BY_INTERVAL'


def difference(right, left, arithmetic):
    a, b = ends(right)
    c, d = ends(left)
    lo, hi = arithmetic.sub(a, d), arithmetic.sub(b, c)
    return {'interval': interval(lo, hi), 'sign': sign_of(lo, hi)}


def fixed_initial(ep, report, arithmetic):
    out = {}
    for kind in CATEGORIES:
        passes = [row[kind] for row in report['rows']]
        if kind == 'actor_policy' and passes == [None, None]:
            out[kind] = None
            continue
        C.need(all(type(x) is dict for x in passes),
            'A category uses both complete row policies or is unavailable')
        values = [x['root'] for x in passes]
        value, risk = arithmetic.enclose(MU, values, C.INITIAL_H,
            C.INITIAL_BETA, ep['endpoint'] + ':fixed-mu:' + kind + ':initial')
        out[kind] = {'value': value, 'risk': risk, 'row_values': values,
            'row_value_kind': kind, 'mu': [pair(x) for x in MU],
            'law_kind': 'prespecified_external_fixed_mu',
            'law_is_actual_endpoint_law': False,
            'downstream_endpoint_laws_and_policies_modified': False,
            'population_claimed': False}
    upper = ends(out['optimal']['value'])[1]
    witness = ends(out['feasible_witness']['value'])[0]
    own = ends(out['original_own_policy']['value'])[0]
    C.need(ends(out['optimal']['value'])[0] == witness,
        'Fixed-mu optimal lower belongs to its own complete feasible witness')
    gaps = {'witness': pair(arithmetic.sub(upper, witness)),
        'original_own_policy': pair(arithmetic.sub(upper, own)), 'actor_policy': None}
    if out['actor_policy'] is not None:
        gaps['actor_policy'] = pair(arithmetic.sub(upper,
            ends(out['actor_policy']['value'])[0]))
    C.need(all(x is None or int(x['n']) >= 0 for x in gaps.values()),
        'A feasible lower cannot exceed the complete optimal upper')
    return {'source': source_anchor(ep), 'categories': out,
        'optimality_gap_uppers': gaps,
        'optimal_upper_scope': 'same_actual_endpoint_complete_legal_action_graph',
        'posthoc_fixed_mu_gradient_training_performed': False,
        'actor_evaluated': out['actor_policy'] is not None}


def compatible(current, trial):
    C.need([r['row'] for r in current['rows']] == [r['row'] for r in trial['rows']] == [0, 1],
        'Both endpoints contain the same ordered two-reference cohort')
    for a, b in zip(current['rows'], trial['rows']):
        C.need(a['packet_identity'] == b['packet_identity'] and a['fees'] == b['fees']
            and set(a['nodes']) == set(b['nodes']),
            'Same observed packet, fee contract and complete fixed history keys')
        for key in a['nodes']:
            x, y = a['nodes'][key], b['nodes'][key]
            C.need(all(x[k] == y[k] for k in ('rank', 'remaining_flows',
                'remaining_resets', 'cash', 'entry_paid', 'physical_ticks',
                'history', 'legal', 'children')),
                'Same feasible history and accounts, without equating different W/state values')


def construct(graphs, reports, arithmetic, common_source):
    names = [x['endpoint'] for x in graphs]
    C.need(names == [name for name in C.ENDPOINTS if name in names]
        and names and names[0] == 'current'
        and [r['endpoint'] for r in reports] == names,
        'Exactly the completed original current/trial endpoints in original order')
    start = len(arithmetic.points)
    operations_before = arithmetic.operations
    C.need(start <= C.MAX_BASE_POINTS, 'Original finite diagnostic point bound')
    by_name = dict(zip(names, graphs))
    by_report = dict(zip(names, reports))
    fixed = {name: fixed_initial(by_name[name], by_report[name], arithmetic) for name in names}
    fixed_end = len(arithmetic.points)
    current = by_name['current']
    A = by_report['current']['original_own_initial']
    comparisons = {}
    for name in names[1:]:
        trial, report = by_name[name], by_report[name]
        compatible(current, trial)
        values = [row['original_own_policy']['root'] for row in report['rows']]
        middle, link = arithmetic.enclose(current['nu'], values,
            C.INITIAL_H, C.INITIAL_BETA, name + ':cross-current-nu:original-own:initial')
        Cvalue = report['original_own_initial']
        B = {'value': middle, 'risk': link, 'row_values': values,
            'nu': [pair(x) for x in current['nu']],
            'law_source_endpoint': 'current', 'row_value_source_endpoint': name,
            'interpretation': 'posthoc_current_law_on_actual_trial_own_row_values',
            'new_model_or_mixed_state_endpoint_evaluated': False}
        downstream = difference(B['value'], A['value'], arithmetic)
        reweighting = difference(Cvalue['value'], B['value'], arithmetic)
        total = difference(Cvalue['value'], A['value'], arithmetic)
        dl, du = ends(downstream['interval'])
        rl, ru = ends(reweighting['interval'])
        summed = interval(arithmetic.add(dl, rl), arithmetic.add(du, ru))
        comparisons[name] = {
            'current_source': source_anchor(current), 'trial_source': source_anchor(trial),
            'A': {'reused_from': 'current.original_own_initial', 'aggregate': A},
            'B': B,
            'C': {'reused_from': name + '.original_own_initial', 'aggregate': Cvalue},
            'downstream_at_current_nu_B_minus_A': downstream,
            'law_reweighting_at_trial_rows_C_minus_B': reweighting,
            'total_original_nu_C_minus_A': total,
            'sum_of_term_enclosures': summed,
            'the_same_exact_B_is_shared_and_cancels': True,
            'direct_total_not_an_independent_sum_of_term_intervals': True,
            'fixed_mu_trial_minus_current': {
                kind: None if fixed[name]['categories'][kind] is None else
                difference(fixed[name]['categories'][kind]['value'],
                    fixed['current']['categories'][kind]['value'], arithmetic)
                for kind in CATEGORIES},
            'producer_acceptance_owner_and_original_J_U_unchanged': True,
            'downstream_term_is_not_pure_output_quality_or_a_gradient_effect': True,
            'population_or_causal_identification_claimed': False,
        }
    end = len(arithmetic.points)
    C.need(fixed_end - start <= 24 and end - fixed_end <= 4
        and end - start <= C.MAX_EXTENSION_POINTS and end <= C.MAX_STRUCTURAL_POINTS,
        'At most 24 fixed-mu and four shared-middle point witnesses')
    added_operations = arithmetic.operations - operations_before
    C.need(added_operations <= C.MAX_EXTENSION_ARITHMETIC,
        'Bounded fixed-mu and shared-middle arithmetic counter')
    return {'schema': C.PROFILE + '.fixed-mu-and-reweighting',
        'common_source': common_source, 'complete_parent_saved_admission_required': True,
        'completed_endpoints': names, 'fixed_mu': [pair(x) for x in MU],
        'fixed_mu_by_endpoint': fixed, 'cross_endpoint': comparisons,
        'point_accounting': {'base_points': start,
            'fixed_mu_points': fixed_end - start, 'cross_B_points': end - fixed_end,
            'extension_points': end - start, 'total_points': end,
            'new_point_ids': list(range(start, end))},
        'accounted_extension_arithmetic_operations': added_operations,
        'arithmetic_counter_scope': 'original_Arithmetic.bump_units_not_all_Python_or_verifier_operations',
        'fixed_mu_registered_only_as_a_saved_value_diagnostic': True,
        'new_model_native_codec_target_calls': 0,
        'new_weight_or_policy_optimization_run': False,
        'new_fixed_mu_gradient_training': False,
        'original_paid_J_U_acceptance_or_owner_modified': False,
        'external_adoption': False}
