"""One full original Actor sweep, then conditionally 98 exact candidate DAG passes.

The old33 and already exposed Fresh5 worlds are fixed inputs. Baseline values
are checked by substitution, never constructed by another baseline DP.
"""
from fractions import Fraction as F
from bound_io import need
from load_saved_inputs import LAWS


def compare(values, baseline, root):
    need(len(values) == len(baseline) and values, 'complete comparison extent')
    delta = [a-b for a, b in zip(values, baseline)]
    return {'positive': sum(x > 0 for x in delta), 'zero': sum(x == 0 for x in delta),
            'negative': sum(x < 0 for x in delta), 'minimum_exact': str(min(delta)),
            'maximum_exact': str(max(delta)), 'root_delta_exact': str(delta[root])}


def aggregate(rows):
    need(rows, 'nonempty fixed reporting stratum')
    roots = [F(r['root_delta_exact']) for r in rows]
    return {'state_law_positive': sum(r['positive'] for r in rows),
            'state_law_zero': sum(r['zero'] for r in rows),
            'state_law_negative': sum(r['negative'] for r in rows),
            'minimum_state_delta_exact': str(min(F(r['minimum_exact']) for r in rows)),
            'maximum_state_delta_exact': str(max(F(r['maximum_exact']) for r in rows)),
            'root_positive': sum(x > 0 for x in roots), 'root_zero': sum(x == 0 for x in roots),
            'root_negative': sum(x < 0 for x in roots), 'root_mean_exact': str(sum(roots, F(0))/len(roots)),
            'root_worst_exact': str(min(roots)), 'world_law_rows': len(rows),
            'laws_are_not_independent_world_samples': True}


def packed_fraction(row):
    return F(int(row['numerator_hex'], 16), int(row['denominator_hex'], 16))


def build_old_membership(centers):
    group, safe = [None]*13452, [None]*13452
    for c in centers:
        for j in c['members']:
            need(type(j) is int and 0 <= j < 13452 and group[j] is None, 'old centers partition states')
            group[j], safe[j] = int(c['group']), set(c['safe'])
    need(all(x is not None for x in group), 'all old states assigned original safety group')
    return group, safe


def evaluate_once(np, context, saved, compiled, candidate, private, cost):
    from original import load_context
    from frozen_value_core import prepare_law, verify_baseline, evaluate
    from event_io import write_json, save_npz
    need(cost['Actor_calls'] == cost['fresh_value_passes'] == cost['fresh_value_updates'] == 0,
         'one candidate-only Actor/value event')
    _, Actor, *_ = load_context(np, saved['original_source_root'], {n: {k: pin[k] for k in ('bytes', 'sha256')} for n, pin in saved['original_source_pins'].items()}, cost)
    actor = Actor(candidate)
    cost['candidate_Actor_instances'] += 1
    old_group, old_safe = build_old_membership(context['problem']['centers'])
    old_choice = context['selected']['selected']
    old_protected = {int(g): int(a) for g, a in old_choice['protected_group_winners']}
    forced_new = {g: d['forced'] for g, d in compiled['groups'].items() if d['forced'] is not None}
    worlds = saved['old']+saved['fresh']
    out = private/'replay'
    out.mkdir(exist_ok=False)
    violations = {k: [] for k in ('old_unsafe', 'old_target', 'old_protected',
                                  'fresh_unsafe', 'fresh_forced_target_or_path')}
    fixed_changed = {k: 0 for k in ('belief', 'logit', 'mass', 'bank', 'terminal_q')}
    forward_reports = []
    offset = 0
    # All49 candidate forward sets and structural gates precede every new value DP.
    for rec in worlds:
        n, raw, masks = rec['n'], rec['raw'], rec['masks']
        predictions = []
        write_json(out/(rec['name']+'_BEFORE_FORWARD.private.json'),
                   {'domain': rec['domain'], 'world': rec['world'], 'states': n,
                    'first_Actor_call_index': cost['Actor_calls'], 'baseline_forward_recomputed': False})
        for state in raw['states']:
            need(cost['Actor_calls'] < 20592, 'fixed20592 original Actor call cap')
            cost['Actor_calls'] += 1
            predictions.append(actor.predict(raw['public'], state))
        q = np.asarray([r['q'] for r in predictions], dtype=np.float64)
        need(q.shape == (n, 6) and np.isfinite(q).all(), 'actual complete finite original q')
        actions = np.where(masks, q, -np.inf).argmax(1).astype(np.int64)
        channels = {k: np.asarray([r[k] for r in predictions], dtype=np.float64)
                    for k in ('belief', 'logit', 'mass', 'bank')}
        for key, a in channels.items():
            b = rec['baseline'][key]
            need(a.shape == b.shape and np.isfinite(a).all(), 'actual unchanged channel extent: '+key)
            fixed_changed[key] += int(np.count_nonzero(a.view(np.uint64) != b.view(np.uint64)))
            cost['fixed_output_word_comparisons'] += a.size
        qt, bt = q[:, [0, 4, 5]], rec['baseline']['q'][:, [0, 4, 5]]
        fixed_changed['terminal_q'] += int(np.count_nonzero(qt.view(np.uint64) != bt.view(np.uint64)))
        cost['fixed_output_word_comparisons'] += qt.size
        for i, action in enumerate(map(int, actions)):
            if rec['domain'] == 'old33':
                j, gid = offset+i, old_group[offset+i]
                if action not in old_safe[j]:
                    violations['old_unsafe'].append([rec['world'], i, gid, action])
                if gid == int(old_choice['group']) and action != int(old_choice['action']):
                    violations['old_target'].append([rec['world'], i, action])
                if gid in old_protected and action != old_protected[gid]:
                    violations['old_protected'].append([rec['world'], i, gid, action])
            else:
                gid = compiled['membership'][(rec['world'], i)]
                if action not in compiled['groups'][gid]['safe']:
                    violations['fresh_unsafe'].append([rec['world'], i, gid, action])
                if gid in forced_new and action != forced_new[gid]:
                    violations['fresh_forced_target_or_path'].append([rec['world'], i, gid, action])
        rec['candidate_actions'] = list(map(int, actions))
        rec['candidate_forward'] = save_npz(np, out/(rec['name']+'_forward.private.npz'),
                                            q=q, actions=actions, legal_masks=masks, **channels)
        forward_reports.append({'domain': rec['domain'], 'world': rec['world'], 'states': n,
            'changed_actions_vs_R3': int(np.count_nonzero(actions != rec['baseline']['actions'])),
            'changed_actions_vs_576': int(np.count_nonzero(actions != rec['f32_baseline']['actions']))})
        if rec['domain'] == 'old33':
            offset += n
        del predictions, q, channels
    need(offset == 13452 and cost['Actor_calls'] == 20592, 'all old and exposed new states evaluated once')
    actor_gates = {'all_old_original_safe_actions': not violations['old_unsafe'],
        'old_target_actions_retained': not violations['old_target'],
        'old_protected_group_actions_retained': not violations['old_protected'],
        'all_fresh_whole_alias_group_safe_actions': not violations['fresh_unsafe'],
        'fresh_fixed_target_and_path_actions': not violations['fresh_forced_target_or_path'],
        'all_fixed_Belief_upstream_terminal_output_words_identical_R3': all(v == 0 for v in fixed_changed.values())}
    write_json(private/'ALL_ACTOR_STRUCTURAL_GATES.private.json',
               {'gates': actor_gates, 'violations': violations, 'changed_fixed_words': fixed_changed,
                'forward_reports': forward_reports, 'candidate_DAG_calls_before_this_gate': cost['fresh_value_passes']})
    if not all(actor_gates.values()):
        need(cost['fresh_value_passes'] == cost['fresh_value_updates'] == 0, 'Actor rejection forbids new DP')
        return {'all_gates_pass': False, 'rejected_at': 'actual_Actor_structural_gate',
                'gates': actor_gates, 'fixed_output_changed_words': fixed_changed,
                'violation_counts': {k: len(v) for k, v in violations.items()}, 'forward_reports': forward_reports}
    # Validate unchanged raw laws and both saved policy/value baselines first.
    # verify_baseline is a direct equality substitution, not a value recurrence.
    laws, path_checks = {}, []
    old_witness = old_choice['first_entry_witness']
    for wi, rec in enumerate(worlds):
        for name in LAWS:
            law = prepare_law(rec['raw']['raw_laws'][name], rec['raw']['states'], rec['raw']['masks'], cost)
            verify_baseline(law, list(map(int, rec['baseline']['actions'])), rec['values'][name]['r3'], cost)
            verify_baseline(law, list(map(int, rec['f32_baseline']['actions'])), rec['values'][name]['f32_576'], cost)
            laws[(wi, name)] = law
            if rec['domain'] == 'old33' and rec['world'] == int(old_witness['world']) and name == old_witness['law']:
                for edge in old_choice['path']:
                    state, action, index = int(edge['state']), int(edge['action']), int(edge['edge_index'])
                    actual = law['edges'][state][action][index]
                    need(actual == (F(edge['probability']), int(edge['child']), F(edge['fee']))
                         and actual[0] > 0, 'original selected positive path edge unchanged')
                    path_checks.append({'domain': 'old33', 'world': rec['world'], 'law': name,
                        'state': state, 'action': action, 'retained': rec['candidate_actions'][state] == action})
                    cost['retained_path_edge_identity_checks'] += 1
            if rec['domain'] == 'fresh5_exposed16' and rec['world'] == 1:
                product = F(1)
                for edge in saved['target']['laws'][name]['path_to_preserve']:
                    state, action, child = edge['state'], edge['action'], edge['child']
                    probability = packed_fraction(edge['probability'])
                    need(probability > 0 and any(p == probability and ch == child
                         for p, ch, _ in law['edges'][state][action]), 'saved fresh positive edge is present unchanged')
                    product *= probability
                    path_checks.append({'domain': 'fresh5_exposed16', 'world': 1, 'law': name,
                        'state': state, 'action': action, 'child': child, 'probability_exact': str(probability),
                        'retained': rec['candidate_actions'][state] == action})
                    cost['retained_path_edge_identity_checks'] += 1
                need(product == packed_fraction(saved['target']['laws'][name]['one_path_probability']),
                     'saved path product identity, no occupancy DP')
    need(cost['law_graphs_validated'] == 98 and cost['baseline_residual_rows'] == 82368,
         'all98 saved laws and82368 two-baseline substitutions')
    path_ok = len(path_checks) == len(old_choice['path'])+8 and all(r['retained'] for r in path_checks)
    write_json(private/'PATH_AND_BASELINE_CHECKS.private.json',
               {'paths': path_checks, 'all_paths_retained': path_ok,
                'saved_baseline_Bellman_substitutions': cost['baseline_residual_rows'],
                'baseline_DAG_passes': 0, 'candidate_DAG_passes': cost['fresh_value_passes']})
    if not path_ok:
        return {'all_gates_pass': False, 'rejected_at': 'retained_path_gate',
                'gates': dict(actor_gates, all_original_selected_paths_retained=False)}
    summaries = []
    for wi, rec in enumerate(worlds):
        bylaw, values_out = {}, {}
        for name in LAWS:
            value = evaluate(laws[(wi, name)], rec['candidate_actions'], cost, 98, 41184)
            comparisons = {base: compare(value, old, rec['root'])
                           for base, old in rec['values'][name].items()}
            cost['saved_value_difference_rows'] += rec['n']*len(comparisons)
            bylaw[name] = comparisons
            values_out[name] = {'candidate': value, 'baselines': rec['values'][name]}
        write_json(out/(rec['name']+'_ALL_EXACT_VALUES.private.json.gz'), values_out, True)
        summary = {'domain': rec['domain'], 'world': rec['world'], 'states': rec['n'],
                   'split_or_phase': rec.get('split', rec.get('phase')), 'root': rec['root'], 'laws': bylaw}
        summaries.append(summary)
        write_json(out/(rec['name']+'_VALUE_SUMMARY.private.json'), summary)
    need(cost['fresh_value_passes'] == 98 and cost['fresh_value_updates'] == 41184,
         'one complete98 law candidate sweep')
    hard576 = all(s['laws'][law]['f32_576']['negative'] == 0 for s in summaries for law in LAWS)
    safe_r3 = all(s['laws'][law]['r3']['negative'] == 0 for s in summaries for law in LAWS)
    old_reference_safe = all(s['laws'][law]['reference']['negative'] == 0
                             for s in summaries[:33] for law in LAWS)
    old_delta = F(summaries[int(old_witness['world'])]['laws'][old_witness['law']]['r3']['root_delta_exact'])
    target_summary = summaries[34]
    need(target_summary['domain'] == 'fresh5_exposed16' and target_summary['world'] == 1, 'selected world index mapping')
    selected_deltas = {law: {base: target_summary['laws'][law][base]['root_delta_exact']
                             for base in ('r3', 'f32_576')} for law in LAWS}
    fresh_strict = all(F(v) > 0 for row in selected_deltas.values() for v in row.values())
    gates = dict(actor_gates, all_original_selected_paths_retained=path_ok,
        all49_worlds_both_laws_all_states_nondecreasing_vs576=hard576,
        all49_worlds_both_laws_all_states_nondecreasing_vsR3=safe_r3,
        old33_original_reference_value_gate=old_reference_safe,
        original_old_selected_root_law_strict_improvement=old_delta > 0,
        fixed_fresh_world1_root_both_laws_strict_vsR3_and576=fresh_strict)
    reports = {}
    for domain, labels in (('old33', ('old', 'train', 'validation')),
                           ('fresh5_exposed16', ('iid', 'ood'))):
        for label in labels:
            selected_rows = [s for s in summaries if s['domain'] == domain and s['split_or_phase'] == label]
            for law in LAWS:
                for base in selected_rows[0]['laws'][law]:
                    reports[f'{domain}/{label}/{law}/vs_{base}'] = aggregate([s['laws'][law][base] for s in selected_rows])
    full_576 = aggregate([s['laws'][law]['f32_576'] for s in summaries for law in LAWS])
    conditional_bounds = {law: {'saved_conditional_bound_exact': str(packed_fraction(saved['target']['laws'][law]['conditional_root_gain_lower_bound'])),
        'observed_root_delta_vs_R3_exact': selected_deltas[law]['r3'],
        'observed_bound_holds': F(selected_deltas[law]['r3']) >= packed_fraction(saved['target']['laws'][law]['conditional_root_gain_lower_bound'])}
        for law in LAWS}
    return {'all_gates_pass': all(gates.values()), 'gates': gates,
        'selected_fresh_root_deltas': selected_deltas, 'original_old_selected_root_delta_exact': str(old_delta),
        'selected_conditional_bounds_diagnostic': conditional_bounds, 'hard576_complete_aggregate': full_576,
        'stratified_comparisons': reports, 'world_summaries': summaries, 'forward_reports': forward_reports,
        'fixed_output_changed_words': fixed_changed, 'violation_counts': {k: len(v) for k, v in violations.items()},
        'fixed_endpoint_law_scope_only': True, 'continuous_law_guarantee_claimed': False,
        'new_fresh_worlds_or_independent_samples_claimed': False}
