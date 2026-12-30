"""Independent saved checker for fixed-mu and shared A/B/C attribution.

Imports no constructor, optimizer or isqrt. Existing Points verifies saved
square inequalities without root search. Old A/C links reference consumed
records; only genuinely new links consume new records here.
"""
from fractions import Fraction as F
import td_contract as C
from td_exact import unpair, ends

KINDS = ('optimal', 'feasible_witness', 'original_own_policy', 'actor_policy')


def check_anchor(ep, anchor):
    C.need(set(anchor) == {'endpoint', 'W_sha256', 'initial_law_sequence',
        'initial_value_sequence', 'actual_nu', 'producer_saved_own_U', 'rows'}
        and anchor['endpoint'] == ep['endpoint']
        and anchor['initial_law_sequence'] == ep['initial_sequence']
        and anchor['initial_value_sequence'] == ep['saved_initial_value_sequence']
        and anchor['producer_saved_own_U'] == ep['saved_own_U']
        and tuple(unpair(x) for x in anchor['actual_nu']) == ep['nu']
        and len(anchor['rows']) == len(ep['rows']) == 2,
        'Complete exact endpoint/law/initial-value source anchor')
    fields = ('row', 'W_sha256', 'packet_identity', 'generation_index_sequence',
        'root_sequence', 'observed_packet_request_sequence', 'row_value_sequence')
    for i, (r, a) in enumerate(zip(ep['rows'], anchor['rows'])):
        C.need(set(a) == set(fields) | {'root_node_identity', 'fees'}
            and r['row'] == i and type(a['row']) is int and all(a[k] == r[k] for k in fields)
            and a['W_sha256'] == anchor['W_sha256']
            and a['root_node_identity'] == r['nodes']['root']['identity']
            and set(a['fees']) == set(r['fees'])
            and all(unpair(a['fees'][k]) == r['fees'][k] for k in r['fees']),
            'Every row/owner/packet/fee anchor matches the verified actual graph')


def check_diff(right, left, recorded):
    rlo, rhi = ends(right)
    llo, lhi = ends(left)
    expected = (rlo - lhi, rhi - llo)
    if expected[0] > 0:
        sign = 'STRICT_POSITIVE'
    elif expected[1] < 0:
        sign = 'STRICT_NEGATIVE'
    elif expected == (F(0), F(0)):
        sign = 'EXACT_ZERO'
    else:
        sign = 'UNRESOLVED_BY_INTERVAL'
    C.need(set(recorded) == {'interval', 'sign'}
        and ends(recorded['interval']) == expected and recorded['sign'] == sign,
        'Exact saved difference endpoints and rigorous sign classification')


def check_new_points(points, link, p, values, tag):
    for member, suffix in (('lower_point', ':lower'), ('upper_point', ':upper')):
        i = link[member]
        C.need(type(i) is int and 0 <= i < len(points.rows)
            and points.rows[i]['tag'] == tag + suffix,
            'Each new risk boundary has its exact declared role')
    return points.enclosure(link, p, values, C.INITIAL_H, C.INITIAL_BETA)


def check_old_aggregate(report, reused, label, points):
    C.need(set(reused) == {'reused_from', 'aggregate'}
        and reused['reused_from'] == label
        and reused['aggregate'] == report['original_own_initial'],
        'Reuse the full previously verified A/C aggregate without relabeling it')
    for i in reused['aggregate']['risk'].values():
        C.need(type(i) is int and i in points.used,
            'A/C reference already consumed original initial witnesses')


def verify(graphs, reports, record, points, common_source):
    names = [g['endpoint'] for g in graphs]
    C.need(names and names[0] == 'current'
        and names == [n for n in C.ENDPOINTS if n in names]
        and [r['endpoint'] for r in reports] == names
        and record['schema'] == C.PROFILE + '.fixed-mu-and-reweighting'
        and record['completed_endpoints'] == names
        and record['common_source'] == common_source
        and record['complete_parent_saved_admission_required'] is True
        and tuple(unpair(x) for x in record['fixed_mu']) == (F(1, 2), F(1, 2))
        and set(record['fixed_mu_by_endpoint']) == set(names)
        and set(record['cross_endpoint']) == set(names[1:]),
        'Exactly the admitted actual endpoints and prespecified external law')
    gmap = dict(zip(names, graphs))
    rmap = dict(zip(names, reports))
    used_before = set(points.used)
    C.need(used_before == set(range(len(used_before)))
        and len(used_before) <= C.MAX_BASE_POINTS,
        'The complete original diagnostic was independently checked first')
    fixed_count = 0
    gap_operations = 0
    cross_operations = 0
    for name in names:
        ep, answer = gmap[name], rmap[name]
        fixed = record['fixed_mu_by_endpoint'][name]
        C.need(set(fixed) == {'source', 'categories', 'optimality_gap_uppers',
            'optimal_upper_scope', 'posthoc_fixed_mu_gradient_training_performed', 'actor_evaluated'},
            'Whole fixed-mu endpoint record')
        check_anchor(ep, fixed['source'])
        C.need(set(fixed['categories']) == set(KINDS), 'All four requested categories are explicit')
        for kind in KINDS:
            passes = [row[kind] for row in answer['rows']]
            item = fixed['categories'][kind]
            if kind == 'actor_policy' and passes == [None, None]:
                C.need(item is None, 'No fixed-mu actor without the admitted complete predictor')
                continue
            values = [x['root'] for x in passes]
            C.need(set(item) == {'value', 'risk', 'row_values', 'row_value_kind', 'mu', 'law_kind',
                'law_is_actual_endpoint_law', 'downstream_endpoint_laws_and_policies_modified', 'population_claimed'}
                and item['row_values'] == values and item['row_value_kind'] == kind
                and tuple(unpair(x) for x in item['mu']) == (F(1, 2), F(1, 2))
                and item['law_kind'] == 'prespecified_external_fixed_mu'
                and item['law_is_actual_endpoint_law'] is False
                and item['downstream_endpoint_laws_and_policies_modified'] is False
                and item['population_claimed'] is False,
                'Same verified row bounds; only the declared initial law changes')
            expected = check_new_points(points, item['risk'], (F(1, 2), F(1, 2)),
                values, name + ':fixed-mu:' + kind + ':initial')
            C.need(ends(item['value']) == expected, 'Independent fixed-mu interval join')
            fixed_count += 2
        values = fixed['categories']
        optimal = ends(values['optimal']['value'])
        witness = ends(values['feasible_witness']['value'])
        own = ends(values['original_own_policy']['value'])
        gaps = fixed['optimality_gap_uppers']
        C.need(set(gaps) == {'witness', 'original_own_policy', 'actor_policy'}
            and optimal[0] == witness[0]
            and unpair(gaps['witness']) == optimal[1] - witness[0] >= 0
            and unpair(gaps['original_own_policy']) == optimal[1] - own[0] >= 0,
            'A feasible lower is compared with the full optimal upper')
        actor = values['actor_policy']
        gap_operations += 2 + int(actor is not None)
        if actor is None:
            C.need(gaps['actor_policy'] is None and fixed['actor_evaluated'] is False,
                'Unavailable actor remains unavailable')
        else:
            C.need(unpair(gaps['actor_policy']) == optimal[1] - ends(actor['value'])[0] >= 0
                and fixed['actor_evaluated'] is True, 'Actor gap uses its own children')
        C.need(fixed['optimal_upper_scope'] == 'same_actual_endpoint_complete_legal_action_graph'
            and fixed['posthoc_fixed_mu_gradient_training_performed'] is False,
            'Scope is saved graph analysis, not new fixed-mu training')
    for name in names[1:]:
        current, trial = gmap['current'], gmap[name]
        row = record['cross_endpoint'][name]
        cross_operations += 8 + 2 * sum(
            record['fixed_mu_by_endpoint'][name]['categories'][kind] is not None for kind in KINDS)
        check_anchor(current, row['current_source'])
        check_anchor(trial, row['trial_source'])
        for c, t in zip(current['rows'], trial['rows']):
            C.need(c['row'] == t['row'] and c['packet_identity'] == t['packet_identity']
                and c['fees'] == t['fees'] and set(c['nodes']) == set(t['nodes']),
                'The same complete reference cohort and costs')
            for key in c['nodes']:
                C.need(all(c['nodes'][key][k] == t['nodes'][key][k] for k in
                    ('rank', 'remaining_flows', 'remaining_resets', 'cash', 'entry_paid',
                     'physical_ticks', 'history', 'legal', 'children')),
                    'Matched legal histories without equating their changed physical values')
        check_old_aggregate(rmap['current'], row['A'], 'current.original_own_initial', points)
        check_old_aggregate(rmap[name], row['C'], name + '.original_own_initial', points)
        middle = row['B']
        children = [x['original_own_policy']['root'] for x in rmap[name]['rows']]
        C.need(middle['row_values'] == children
            and tuple(unpair(x) for x in middle['nu']) == current['nu']
            and middle['law_source_endpoint'] == 'current'
            and middle['row_value_source_endpoint'] == name
            and middle['interpretation'] == 'posthoc_current_law_on_actual_trial_own_row_values'
            and middle['new_model_or_mixed_state_endpoint_evaluated'] is False,
            'The shared middle combines one actual old law with both actual trial row bounds')
        C.need(ends(middle['value']) == check_new_points(points, middle['risk'],
            current['nu'], children, name + ':cross-current-nu:original-own:initial'),
            'Complete two-point middle enclosure')
        A, B, V = row['A']['aggregate']['value'], middle['value'], row['C']['aggregate']['value']
        check_diff(B, A, row['downstream_at_current_nu_B_minus_A'])
        check_diff(V, B, row['law_reweighting_at_trial_rows_C_minus_B'])
        check_diff(V, A, row['total_original_nu_C_minus_A'])
        dl, du = ends(row['downstream_at_current_nu_B_minus_A']['interval'])
        rl, ru = ends(row['law_reweighting_at_trial_rows_C_minus_B']['interval'])
        C.need(ends(row['sum_of_term_enclosures']) == (dl + rl, du + ru)
            and row['the_same_exact_B_is_shared_and_cancels'] is True
            and row['direct_total_not_an_independent_sum_of_term_intervals'] is True,
            'Exact shared-B telescoping is distinct from adding interval hulls')
        C.need(set(row['fixed_mu_trial_minus_current']) == set(KINDS),
            'Every requested fixed-mu contrast is explicit')
        for kind in KINDS:
            a = record['fixed_mu_by_endpoint']['current']['categories'][kind]
            b = record['fixed_mu_by_endpoint'][name]['categories'][kind]
            if a is None or b is None:
                C.need(a is b is None and row['fixed_mu_trial_minus_current'][kind] is None,
                    'No partial actor contrast')
            else:
                check_diff(b['value'], a['value'], row['fixed_mu_trial_minus_current'][kind])
        C.need(row['producer_acceptance_owner_and_original_J_U_unchanged'] is True
            and row['downstream_term_is_not_pure_output_quality_or_a_gradient_effect'] is True
            and row['population_or_causal_identification_claimed'] is False,
            'No altered acceptance or unsupported causal interpretation')
    added = set(points.used) - used_before
    total = len(used_before) + fixed_count + 2 * (len(names) - 1)
    accounting = record['point_accounting']
    C.need(type(accounting) is dict and all(type(accounting.get(k)) is int for k in
        ('base_points', 'fixed_mu_points', 'cross_B_points', 'extension_points', 'total_points'))
        and type(accounting.get('new_point_ids')) is list
        and all(type(i) is int for i in accounting['new_point_ids'])
        and accounting == {'base_points': len(used_before), 'fixed_mu_points': fixed_count,
        'cross_B_points': 2 * (len(names) - 1), 'extension_points': len(added),
        'total_points': total, 'new_point_ids': list(range(len(used_before), total))}
        and added == set(accounting['new_point_ids']) and fixed_count <= 24
        and len(added) <= C.MAX_EXTENSION_POINTS and total <= C.MAX_STRUCTURAL_POINTS
        and points.used == set(range(total)),
        'Every added fixed-mu/middle witness is consumed once; no old point is recounted')
    C.need(record['fixed_mu_registered_only_as_a_saved_value_diagnostic'] is True
        and type(record['new_model_native_codec_target_calls']) is int
        and record['new_model_native_codec_target_calls'] == 0
        and record['new_weight_or_policy_optimization_run'] is False
        and record['new_fixed_mu_gradient_training'] is False
        and record['original_paid_J_U_acceptance_or_owner_modified'] is False
        and record['external_adoption'] is False,
        'Explicit saved-only interpretation and unchanged original owner')
    expected_operations = 25 * len(added) + gap_operations + cross_operations
    C.need(type(record['accounted_extension_arithmetic_operations']) is int
        and record['accounted_extension_arithmetic_operations'] == expected_operations
        and expected_operations <= C.MAX_EXTENSION_ARITHMETIC
        and record['arithmetic_counter_scope'] == 'original_Arithmetic.bump_units_not_all_Python_or_verifier_operations',
        'Independent structural count of 25 counter units per two-atom point and all added differences')
    return {'fixed_mu_points_checked': fixed_count,
        'cross_B_points_checked': 2 * (len(names) - 1),
        'A_C_references_reused_not_recomputed': 2 * (len(names) - 1),
        'all_extension_records_consumed_once': True,
        'accounted_extension_operations_checked': expected_operations,
        'square_roots_recomputed_by_this_verifier': 0}
