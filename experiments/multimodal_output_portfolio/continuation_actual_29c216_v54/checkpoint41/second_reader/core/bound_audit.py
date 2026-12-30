"""Independent saved full-tree interval relations; no generated missing trajectory."""
from fractions import Fraction as F
from functools import cmp_to_key
from exact_relations import (P, BOX, FLOW_FACTOR, ORDER, Audit,
    number, interval, clipped, fees, geometry, compare_geometry, check_point, limited)


class SquareRecords:
    def __init__(self, document, audit):
        self.audit = audit
        audit.require(document['schema'] == 'ndu.four-modal.saved-frontier-enclosure.v1.square-witnesses', 'New risk document schema')
        self.points = document['points']
        audit.require(type(self.points) is list and len(self.points) <= 256 and document['actual_saved_arithmetic_calls'] == len(self.points) and document['new_scientific_calls'] == 0, 'Finite square record count and no science')
        self.by_tag = {}
        for i, point in enumerate(self.points):
            tag = tuple(point['tag'])
            audit.require(point['id'] == i and tag not in self.by_tag, 'Contiguous unique square identities and tags')
            self.by_tag[tag] = i
        self.used = set()

    def use(self, tag, p, values, h, beta):
        audit = self.audit
        audit.require(tuple(tag) in self.by_tag, 'Every endpoint/row/history/layer has its original point')
        i = self.by_tag[tuple(tag)]
        audit.require(i not in self.used, 'No square witness alias across evaluations')
        self.used.add(i)
        point = self.points[i]
        value = check_point(point, p, values, h, beta, audit)
        return i, value, interval(point['raw_value'])


def row_check(original, saved, endpoint, squares, audit):
    """Original must separately be joined to the complete parent selected graphs."""
    f = fees(original['fees'])
    full, sparse = geometry(f, False), geometry(f, True)
    observed = {n['summary']['key']: n for n in original['nodes']}
    audit.require(len(observed) == len(original['nodes']) and list(observed) == list(sparse), 'Exact observed sparse histories')
    audit.require(saved['row'] == original['row'] and saved['W_sha256'] == original['W_sha256'] and saved['packet_identity'] == original['packet_identity'] and saved['fees'] == original['fees'], 'Same original row/W/input/tariff')
    records = {n['geometry']['key']: n for n in saved['full_node_records']}
    audit.require(len(records) == len(saved['full_node_records']) and list(records) == list(full), 'Exact full cash-legal node order and coverage')
    values, options = {}, {}
    for key in reversed(tuple(full)):
        n, r = full[key], records[key]
        compare_geometry(r['geometry'], n, audit)
        old = observed.get(key)
        audit.require(r['observed_actual'] is (old is not None) and r['actual_state_or_law_for_unknown_nodes'] is None, 'Known observation versus symbolic unknown state')
        audit.require(r['actual_node_identity'] == (None if old is None else old['summary']['identity']), 'Exact actual node identity')
        quality = (F(0), F(1)) if old is None else (number(old['hard_joint']),) * 2
        audit.require(0 <= quality[0] <= quality[1] <= 1 and interval(r['hard_interval']) == quality, 'Known hard quality or universal unknown bound')
        decision = P if n['remaining_flows'] else F(0)
        entry = F(0) if n['entry_paid'] else P
        qs = {'stop': (quality[0]-f['emit'], quality[1]-f['emit'])}
        widths = {'stop': quality[1]-quality[0]}
        known = None if old is None or old['known_flow_p'] is None else [number(x) for x in old['known_flow_p']]
        rr = r['risk_and_width_records']
        audit.require(set(rr) == ({'flow'} if n['legal']['flow'] else set()), 'No added or omitted risk branch')
        if n['legal']['flow']:
            children = [values[c] for c in n['children']['flow']]
            child_widths = [hi-lo for lo, hi in children]
            flow = rr['flow']
            if known is None:
                lower, upper = min(lo for lo, _ in children), max(hi for _, hi in children)
                widths['flow'] = FLOW_FACTOR * (upper-lower)
                audit.require(set(flow) == {'law_kind', 'p', 'risk_point_ids', 'min_child_lower', 'max_child_upper', 'unknown_law_and_child_width', 'weighted_49_over32_claimed_without_actual_p'}, 'Complete unknown-law fields')
                audit.require(flow['law_kind'] == 'unobserved_conditional_law_only_normalization_assumed' and flow['p'] is None and flow['risk_point_ids'] == [], 'No borrowed probabilities at unknown law')
                audit.require(number(flow['min_child_lower']) == lower and number(flow['max_child_upper']) == upper and number(flow['unknown_law_and_child_width']) == upper-lower and flow['weighted_49_over32_claimed_without_actual_p'] is False, 'Unknown-law width retained for exact unequal children')
            else:
                lid, left, left_raw = squares.use([endpoint, original['row'], key, 'full-lower'], known, [x[0] for x in children], F(1, 4), F(1, 2))
                rid, right, right_raw = squares.use([endpoint, original['row'], key, 'full-upper'], known, [x[1] for x in children], F(1, 4), F(1, 2))
                lower, upper = left[0], right[1]
                analytic = min(max(child_widths), limited(F(49, 32) * sum((p*w for p, w in zip(known, child_widths)), F(0))))
                rounding = left_raw[1]-left_raw[0] + right_raw[1]-right_raw[0]
                widths['flow'] = FLOW_FACTOR * (analytic+rounding)
                audit.require(set(flow) == {'law_kind', 'p', 'risk_point_ids', 'child_widths', 'flow_q_ratio_upper', 'analytic_risk_width', 'separate_outward_risk_width'}, 'Complete known-law fields')
                audit.require(flow['law_kind'] == 'same_actual_saved_conditional_16_atom_law' and [number(x) for x in flow['p']] == known and flow['risk_point_ids'] == [lid, rid], 'Original law and independently bound square records')
                audit.require([number(x) for x in flow['child_widths']] == child_widths and number(flow['flow_q_ratio_upper']) == F(49, 32) and number(flow['analytic_risk_width']) == analytic and number(flow['separate_outward_risk_width']) == rounding, 'Flow49/32, child widths and separate rounding')
            qs['flow'] = (FLOW_FACTOR*(lower-f['flow'])-entry, FLOW_FACTOR*(upper-f['flow'])-entry)
        else:
            audit.require(known is None, 'Unavailable flow has no inferred law')
        if n['legal']['reset']:
            lo, hi = values[n['children']['reset']]
            qs['reset'], widths['reset'] = (lo-P, hi-P), hi-lo
        audit.require(set(qs) == set(r['all_full_legal_Q']) == {a for a in ORDER if n['legal'][a]}, 'Every and only legal Stop/Flow/Reset option')
        for action, q in qs.items():
            audit.require(interval(r['all_full_legal_Q'][action]) == q and q[1]-q[0] <= widths[action], 'Paid option and uncertainty width: ' + action)
        raw = max(v[0] for v in qs.values())-decision, max(v[1] for v in qs.values())-decision
        value = clipped(raw, (-n['cash'], F(1)))
        audit.require(interval(r['unclipped_full_rectangular_interval']) == raw and interval(r['full_rectangular_value_interval']) == value, 'Full max and nonempty cash clipping')
        audit.require([number(x) for x in r['cash_box']] == [-n['cash'], F(1)] and number(r['controller_fee']) == decision, 'Cash box and controller fee location')
        audit.require({a: number(w) for a, w in r['option_width_bounds'].items()} == widths and number(r['max_option_width_bound']) == max(widths.values()) and value[1]-value[0] <= max(widths.values()), 'Full max width bound')
        audit.require(r['source_own_upper_is_not_restricted_or_full_optimal_upper'] is True and r['source_own_policy_value'] == (None if old is None else old['source_own_value']) and r['source_own_policy_action'] == (None if old is None else old['action']), 'Own policy retained as its own object')
        if old is not None:
            audit.require(interval(old['cash_own_value'])[0] <= value[1], 'Own lower below full rectangular upper')
        values[key], options[key] = value, qs
    root = values['root']
    row_value = clipped((root[0]-f['root'], root[1]-f['root']), BOX)
    audit.require(interval(saved['full_rectangular_row_value_interval']) == row_value and number(saved['common_root_fee']) == f['root'] and saved['source_own_row_value'] == original['row_value']['value'], 'Root fee outside row value and original row identity')
    audit.require(saved['registered_sparse_max'] == 83 and saved['actual_observed_nodes'] == len(sparse) and saved['full_cash_legal_nodes'] == len(full) and saved['full_structural_max'] == 818 and saved['symbolic_only_unknown_nodes'] == len(full)-len(sparse), 'Observed83 versus symbolic818 counts')
    audit.require(saved['full_flow_decisions'] == sum(n['legal']['flow'] for n in full.values()) and saved['full_reset_decisions'] == sum(n['legal']['reset'] for n in full.values()), 'Full action counters')
    audit.require(saved['full_unknown_numeric_success_admitted'] is False and saved['shared_actor_mask_realizability_admitted'] is False, 'No unobserved execution or actor admission')
    return finish_groups(original, saved, observed, full, options, row_value, audit)


def finish_groups(original, saved, observed, full, options, row_value, audit):
    frontier = [key for key, n in full.items() if key not in observed and n['parent_key'] in observed]
    audit.require(saved['frontier_antichain'] == frontier, 'Exact first-unknown antichain')
    expected_pairs = [(key, action) for key, n in full.items() if key in observed for action in ('flow', 'reset') if n['legal'][action] and not observed[key]['children'][action]]
    groups = saved['frontier_groups']
    audit.require([(g['parent_key'], g['action']) for g in groups] == expected_pairs, 'Every omitted complete action group')
    influence = {'root': F(1)}
    for key, n in full.items():
        if key not in observed:
            continue
        probabilities = observed[key]['known_flow_p']
        for i, ck in enumerate(n['children']['flow']):
            local = F(1) if probabilities is None else min(F(1), F(49, 32)*number(probabilities[i]))
            influence[ck] = influence[key] * FLOW_FACTOR * local
        if n['children']['reset'] is not None:
            influence[n['children']['reset']] = influence[key]
    covered, derived = set(), []
    for group in groups:
        parent, action = group['parent_key'], group['action']
        roots = full[parent]['children']['flow'] if action == 'flow' else [full[parent]['children']['reset']]
        audit.require(group['frontier_roots'] == roots and all(k in frontier for k in roots), 'Complete frontier roots of omitted action')
        descendants, pending = [], list(roots)
        while pending:
            key = pending.pop()
            audit.require(key not in covered and key not in observed, 'Disjoint unknown-subtree cover')
            covered.add(key); descendants.append(key)
            pending.extend(full[key]['children']['flow'])
            if full[key]['children']['reset'] is not None:
                pending.append(full[key]['children']['reset'])
        nf = sum(full[k]['legal']['flow'] for k in descendants) + int(action == 'flow')
        nr = sum(full[k]['legal']['reset'] for k in descendants) + int(action == 'reset')
        proxy = 1 + (256+64+4)*nf + nr
        audit.require(group['all_unknown_descendants'] == sorted(descendants) and group['hypothetical_new_nodes'] == len(descendants) and group['hypothetical_flow_decisions'] == nf and group['hypothetical_reset_events'] == nr, 'Full descendants and hypothetical action counts')
        audit.require(group['hypothetical_q_steps'] == 256*nf and group['hypothetical_active_candidates'] == 64*nf and group['hypothetical_kernel_calls'] == 4*nf and group['positive_ranking_work_proxy'] == proxy, 'Hypothetical work proxy, not executed cost')
        q = options[parent][action]
        numerator = limited(influence[parent] * (q[1]-q[0]))
        audit.require(interval(group['full_omitted_action_interval']) == q and number(group['row_action_sensitivity_weight']) == influence[parent] and number(group['row_uncertainty_priority_numerator']) == numerator, 'Pre-target uncertainty ranking numerator')
        audit.require(group['new_generation_authorized'] is False and group['priority_uses_unknown_hard_values'] is False and group['strict_gap_reduction_guaranteed'] is False, 'No expansion authority or guaranteed gain')
        derived.append((original['row'], parent, action, numerator, proxy))
    audit.require(covered == set(full)-set(observed), 'All unknown nodes covered, retaining root Reset')
    return row_value, derived, len(full)


def audit_bounds(extracted, reports, square_document, result, audit=None):
    audit = audit or Audit()
    original = extracted['endpoints']
    audit.require(extracted['schema'] == 'ndu.four-modal.saved-frontier-enclosure.v1.extracted' and extracted['parent_source_manifest_sha256'] == '9e731129c35b742e47ba71fda401d5ec81ca6f5f69192d2525d32bf5d42a806b' and extracted['full_saved_reader_actual_bound'] is True and extracted['all_arrays_or_source_dynamics_recomputed'] is False, 'Extraction identity and bounded scope')
    names = [name for name in ('current', 'trial0', 'trial1') if name in original]
    audit.require(names and names[0] == 'current' and set(names) == set(original) == set(reports) == set(result['endpoints']), 'Complete evaluated endpoints, no invented trial')
    squares = SquareRecords(square_document, audit)
    total_nodes = 0
    for endpoint in names:
        data, report = original[endpoint], reports[endpoint]
        audit.require(data['endpoint'] == report['endpoint'] == endpoint and data['W_sha256'] == report['W_sha256'] and data['nu'] == report['same_initial_nu'], 'Endpoint same W and initial law')
        audit.require([r['row'] for r in data['rows']] == [0, 1] and [r['row'] for r in report['rows']] == [0, 1], 'Two original ordered input rows')
        p = [number(x) for x in data['nu']]
        audit.require(sum(p, F(0)) == 1 and all(F(3, 8) <= x <= F(5, 8) for x in p), 'Initial-law normalization and range')
        rows, groups = [], []
        for source_row, saved_row in zip(data['rows'], report['rows']):
            value, local_groups, count = row_check(source_row, saved_row, endpoint, squares, audit)
            rows.append(value); groups.extend(local_groups); total_nodes += count
        lid, low, low_raw = squares.use([endpoint, 'initial-full-lower'], p, [v[0] for v in rows], F(1, 2), F(1, 4))
        rid, high, high_raw = squares.use([endpoint, 'initial-full-upper'], p, [v[1] for v in rows], F(1, 2), F(1, 4))
        full_u = clipped((low[0], high[1]), BOX)
        own = interval(data['source_own_U'])
        gap = max(F(0), full_u[0]-own[1]), full_u[1]-own[0]
        audit.require(gap[0] <= gap[1] and gap[1] >= 0, 'Feasible own lower and full optimum gap order')
        audit.require(report['own_policy_interval'] == data['source_own_U'] and number(report['own_policy_lower']) == own[0], 'Own policy interval unchanged')
        audit.require(interval(report['full_rectangular_optimal_interval']) == full_u and number(report['full_rectangular_optimal_upper']) == full_u[1], 'Independent full rectangular initial bound')
        audit.require(interval(report['full_optimal_minus_actual_own_policy_interval']) == gap and interval(report['full_optimal_minus_restricted83_optimal_interval']) == (F(0), gap[1]) and number(report['conditional_gap_upper']) == gap[1], 'Own and restricted-optimum gap identities')
        epsilon = F(1, 1000)
        decision = 'EPSILON_CONDITIONAL_RECTANGULAR_BOUND' if gap[1] <= epsilon else 'BUDGET_HOLD'
        audit.require(number(report['epsilon']) == epsilon and report['decision'] == decision and report['restricted83_rectangular_optimal_upper'] is None, 'Fixed epsilon and HOLD branch; absent83 upper')
        widths = [v[1]-v[0] for v in rows]
        analytic = min(max(widths), limited(F(81, 64)*sum((a*b for a, b in zip(p, widths)), F(0))))
        rounding = low_raw[1]-low_raw[0] + high_raw[1]-high_raw[0]
        audit.require(report['initial_point_ids'] == [lid, rid] and number(report['initial_q_ratio_upper']) == F(81, 64) and number(report['initial_analytic_width_bound']) == analytic and number(report['initial_separate_outward_width']) == rounding and full_u[1]-full_u[0] <= analytic+rounding, 'Initial81/64 and separate numerical width')
        for flag in ('shared_actor_mask_realizability_admitted', 'full_unobserved_physical_success_claimed', 'root_reset_dominance_claimed', 'full_tree_evaluated', 'all_W_global_optimum_claimed', 'world_encoder_sufficiency_claimed', 'hard_or_quality_update_gate_changed'):
            audit.require(report[flag] is False, 'Unproved claim stays false: ' + flag)
        audit.require(report['shared_actor_feasible_lower'] is None and report['shared_actor_regret_bound'] is None and report['rectangular_upper_also_bounds_any_contained_actor_class'] is True and report['new_physical_expansion_budget'] == 0, 'No actor lower; contained-class upper only')
        audit.require(report['own_policy_class'] == 'same actual9e731129 offline hard-oracle table, extended by Stop off its reachable mask', 'Own finite table class remains explicit')
        priorities = []
        for row, parent, action, numerator, work in groups:
            score = limited(min(F(1), F(81, 64)*p[row]) * numerator)
            priorities.append((score, work, (row, parent, action)))
        def compare(a, b):
            left, right = a[0]*b[1], b[0]*a[1]
            if left != right:
                return -1 if left > right else 1
            return (a[2] > b[2]) - (a[2] < b[2])
        priorities.sort(key=cmp_to_key(compare))
        audit.require(len(report['future_pre_target_expansion_ranking']) == len(priorities), 'Complete ranking coverage')
        for r, (score, work, key) in zip(report['future_pre_target_expansion_ranking'], priorities):
            audit.require((r['row'], r['parent_key'], r['action']) == key and r['tie_key'] == list(key) and number(r['numerator']) == score and r['positive_work_proxy'] == work and number(r['ratio']) == score/work, 'Cross-product ranking and deterministic tie')
            audit.require(r['uses_only_saved_pre_target_law_nu_fees_geometry_and_universal_unknown_quality'] is True and r['not_authorization_to_generate_after_target_release'] is True, 'Ranking scope and no post-target authorization')
        fields = ('W_sha256', 'decision', 'own_policy_interval', 'own_policy_lower', 'full_rectangular_optimal_interval', 'full_rectangular_optimal_upper', 'conditional_gap_upper', 'epsilon', 'full_optimal_minus_restricted83_optimal_interval', 'shared_actor_feasible_lower', 'shared_actor_regret_bound')
        audit.require(result['endpoints'][endpoint] == {k: report[k] for k in fields}, 'Result exact projection of endpoint report')
    audit.require(total_nodes <= 4908 and result['symbolic_nodes'] == total_nodes and result['directed_square_roots'] == len(squares.points) and squares.used == set(range(len(squares.points))), 'All square records consumed and complete geometry cap')
    audit.require(result['schema'] == 'ndu.four-modal.saved-frontier-enclosure.v1.result' and result['passed'] is True and result['parent_source_manifest_sha256'] == extracted['parent_source_manifest_sha256'] and result['theorem_source_manifest_sha256'] == '93b459d4c978f0b4881c16ed6819d6417c7b8bb3393cd48fdc6cfc8fade77dc6', 'Result schema and pinned parent/theory')
    audit.require(all(result[k] == 0 for k in ('new_physical_nodes', 'new_original_law_or_model_calls', 'new_target_reads')) and result['global_W_optimality'] is False and result['shared_actor_implementation_qualified'] is False and result['process_success_distinct_from_epsilon_and_paid_J_improvement'] is True and result['source_only_default_does_not_mean_actual_qualification'] is True, 'Actual and optimality boundaries retained')
    return {'arithmetic_relations_passed': True, 'checks': audit.count,
            'transcript_sha256': audit.digest.hexdigest(), 'square_records': len(squares.points),
            'symbolic_nodes_checked': total_nodes, 'new_scientific_calls': 0,
            'parent_original_joins_required_separately': True,
            'outer_process_and_source_admission_required_separately': True}
