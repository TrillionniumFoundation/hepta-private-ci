"""Actual saved39 callback trial -> literal5. No numerical kernel is imported.

The caller runs the original pinned independent reader's complete archive,
typed, native, output/target and objective joins first. This mapping consumes
that SAME Retained object and keeps original labels, phases and full pins.
"""
from fractions import Fraction
from inert_json import parse_json
from reader_io import pin, same
from literal_words import need, sha, f64, native_word, array_words, scalar, encoded, cell
import extract_contract as C

COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
KEYS = (('stop',),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
NAMES = ('stop',) + tuple('paid:' + str(m) + ':' + s for m in range(4) for s in ('-', '+'))
A_DEFINITION = 'rn64_one_plus_rho'


def definitions(kind, provider, law):
    # Original natural400_common.seal(domain, ()) hashes domain plus one NUL.
    # This is metadata identity only, never a terminal/score re-evaluation.
    return tuple(sha(('gc-hard:' + kind + ':' + c + ':' + provider + ':' + law).encode('ascii') + b'\0')
                 for c in COLUMNS)


def map_trial(ret, data, arm, original, point, baseline, rows, nodes, hard,
              verified_pin, normal_report, baseline_raw, baseline_map_raw, provider_sha):
    need(arm['name'] == 'jpriority' and arm['source'] == C.TRIAL_SOURCE
         and data['result'] == C.TRIAL_RESULT_PIN
         and ret.checked_graphs == len(ret.entries), 'Complete original fixed J-priority typed pass')
    need(pin(baseline_raw) == C.BASELINE_LITERAL_PIN and pin(baseline_map_raw) == C.BASELINE_MAPPING_PIN,
         'Exact already generated joint82 literal and complete source map')
    old_input, old_map = parse_json(baseline_raw), parse_json(baseline_map_raw)
    selected = {}

    def one(label, count=1, index=0, phase=None):
        seqs = ret.series(label, count); seq = seqs[index]; e = ret.entries[seq]
        need(phase is None or e['phase'] == phase, 'Actual saved phase: ' + label)
        selected[seq] = dict(e)
        return e, ret.value(seq)

    def ack(value, label, phase=None):
        seq = ret.check_ack(value, label, phase); selected[seq] = dict(ret.entries[seq])
        return dict(ret.entries[seq])

    graph_e, graph = one('gc.complete_scalar_graph_index', phase='trial_objective')
    result = original['result']
    obj_e = ack(result['actual_objective_receipt'], 'sw.trial.complete_actual_objective', 'trial_objective')
    objective = ret.value(obj_e['sequence'])
    need(graph['identity'] == objective['graph_identity'] and graph['LINEARIZE'] == 8
         and graph['VJP'] == 0 and graph['provider_source_sha256'] == provider_sha
         and same(graph['values'], result['after_values']), 'Actual new saved five-column scalar graph')
    point_e, point_orig = one('sw.baseline.RESULT.original')
    need(pin(point_orig['raw']) == C.POINT_RESULT_PIN
         and same(parse_json(point_orig['raw']), point), 'Exact original58b6 baseline result')
    target_law = point['objective']['target_law_identity']
    need(objective['target_law_identity'] == target_law, 'Same actual old target law')
    old_defs = definitions('fresh-F-hard-conditional', provider_sha, target_law)
    new_defs = definitions('cached-W-hard-endpoint', provider_sha, target_law)
    need(same(point['objective']['definitions'], old_defs) and same(graph['definitions'], new_defs)
         and same(objective['definitions'], new_defs),
         'Distinct original namespace ids, same source-bound hard scoring definition')
    need(old_input['binding']['producer_manifest_sha256'] == C.POINT_SOURCE
         and old_input['binding']['source_mapping_sha256'] == sha(baseline_map_raw)
         and old_input['binding']['complete_endpoint_sha256'] == old_map['objective_entry']['sha256']
         and old_map['producer_manifest_sha256'] == C.POINT_SOURCE
         and old_map['kernel_manifest_sha256'] == C.KERNEL_SOURCE
         and [r['row_id'] for r in old_input['rows']] == list(point['objective']['row_identities']),
         'Actual baseline literal maps the same complete original point')
    for i, column in enumerate(COLUMNS):
        need(old_map['saved_F64_columns'][column]['saved_value_f64_le'] == f64(point['objective']['values'][i]),
             'Baseline literal source contains the actual saved baseline words')
    seal_e, seal = one('gh.complete_generation_seal', phase='before_closed')
    need(seal['identity'] == objective['generation_identity']
         and seal['value']['source_manifest_sha256'] == C.TRIAL_SOURCE
         and seal['value']['bundles'] == 18 and seal['value']['payloads'] == 72
         and seal['value']['full_typed_readback_passed'] is True,
         'Actual complete trial18/72 generation seal')
    ack(objective['generation_receipt'], 'gh.complete_generation_seal', 'before_closed')
    pre_e = ack(seal['value']['full_readback_receipt'], 'gh.pre_target_full_readback', 'before_closed')
    release_e = ack(objective['target_release_receipt'], 'gh.target_cache.return', 'before_closed')
    release_qe, _ = one('gh.target_cache.request', phase='before_closed')
    need(pre_e['sequence'] < seal_e['sequence'] < release_qe['sequence'] < release_e['sequence'],
         'Actual complete generation/readback precedes original target release')
    forwards = [one('gc.' + c + '.complete_scalar_forward', phase='trial_objective') for c in COLUMNS]
    context_logs = array_words(graph['context_logs'], 2)
    need(context_logs == old_input['context_log_f64_le'], 'Same original context log words')
    scalar_requests = []; scalar_returns = []
    for seq in ret.series('gc.native_callback', 39):
        v = ret.value(seq)
        if v['operation'] == 'native_c0_scalar':
            selected[seq] = dict(ret.entries[seq])
            (scalar_requests if v['phase'] == 'request' else scalar_returns).append((ret.entries[seq], v))
    need(len(scalar_requests) == len(scalar_returns) == 8, 'Eight complete actual scalar C0 pairs')
    row_out = []; row_map = []
    for i, row in enumerate(rows):
        ret.check()
        row_e, saved_row = one('gc.complete_row_index', 2, i, 'trial_row' + str(i))
        need(same(saved_row, row) and row['identity'] == graph['row_identities'][i]
             and row['packet_identity'] == old_input['rows'][i]['packet_id'], 'Ordered actual old/new N2 observations')
        fee_e, fee_record = one('gc.fixed_fee_contract', 2, i, 'trial_row' + str(i))
        fees = baseline['fees'][i]
        need(same(fee_record['original']['fees'], fees), 'Identical actual fee row')
        out_fees = {'source_sha256': fee_e['sha256'], 'stop': scalar(fees['static_total'][15]),
            'terminal': [scalar(x) for x in fees['terminal']], 'current': [scalar(x) for x in fees['current']],
            'dynamic_root': scalar(fees['dynamic_root']), 'critic': scalar(fees['critic'])}
        need({k:v for k,v in out_fees.items() if k != 'source_sha256'} ==
             {k:v for k,v in old_input['rows'][i]['fees'].items() if k != 'source_sha256'},
             'Every mathematical cash value and placement is unchanged')
        policy_e, policy = one('gc.visible_policy:return', 2, i, 'trial_row' + str(i))
        need(policy['identity'] == row['policy_identity'] and policy['allowed'] == (True,) * 5
             and f64(policy['inverse_temperature']) == f64(4.0) and policy['routing_floor'] == 0,
             'Actual complete five-action routing with original temperature')
        logs = array_words(policy['log_policy'], 5)
        locals_ = [v['rows'][i] for _, v in forwards]; actions = []
        for c, local in enumerate(locals_):
            ls, diagnostic = cell(local['action'], 5, c != 0)
            need(local['row_identity'] == row['identity'] and ls == logs,
                 'All saved columns use this row and identical action log words')
            actions.append(diagnostic)
        terminals = []; terminal_map = []
        for j, key in enumerate(KEYS):
            terminal_e, terminal = one('gc.terminal.' + str(i) + '.' + repr(key) + '.return', phase='trial_objective')
            hard_e, actual = one('gh.bound_hard_return', 18, 9 * i + j, 'before_score_row' + str(i))
            join_e, join = one('gh.hard_provider.source_join', 18, 9 * i + j, 'trial_objective')
            emitted = seal['value']['entries'][9 * i + j]
            values = (actual['hard_return']['joint'], *actual['hard_return']['per_modality'])
            need(same(actual, hard[(i, key)]) and terminal['node_identity'] == nodes[(i, key)]['identity']
                 and same(terminal['values'], values) and same(terminal['definitions'], new_defs)
                 and terminal['provider_source_sha256'] == provider_sha
                 and terminal['derivatives'] == (None,) * 5
                 and terminal['kinds'] == ('retained_hard_constant',) * 5
                 and all(type(x) is Fraction for x in values), 'Actual exact five hard atoms with no derivative')
            need(ack(join['hard_receipt'], 'gh.bound_hard_return')['sequence'] == hard_e['sequence']
                 and same(actual['bundle_receipt'], emitted['receipt'])
                 and same(actual['target_release_receipt'], objective['target_release_receipt'])
                 and actual['target_law_identity'] == target_law, 'Each terminal belongs to actual sealed output and old target')
            bundle_e = ack(emitted['receipt'], 'gh.complete_bundle', 'before_emit_row' + str(i))
            need(bundle_e['sequence'] < seal_e['sequence'] < release_e['sequence'] < hard_e['sequence']
                 < join_e['sequence'] < terminal_e['sequence'], 'Original source order, never a relabelled baseline')
            terminals.append({'key': NAMES[j], 'source_sha256': terminal_e['sha256'],
                              'values': [scalar(x) for x in values]})
            terminal_map.append({'terminal': terminal_e, 'hard': hard_e, 'provider_join': join_e,
                'bundle_entry': bundle_e, 'node_identity': terminal['node_identity'],
                'output_identity': actual['output_identity'], 'payload_pins': emitted['payload_pins']})
        events = []; event_map = []; state_words = state_sha = None
        for m in range(4):
            q_e, q = one('gc.native.' + str(m) + '.request', 2, i, 'trial_objective')
            n_e, native = scalar_requests[4 * i + m]; r_e, returned = scalar_returns[4 * i + m]
            cond = native['conditioning']; step = returned['step']
            need(q['actual_row'] == cond['tree_identity'] == row['identity']
                 and cond['node_identity'] == nodes[(i, ('stop',))]['identity']
                 and cond['action'] == m + 1 and cond['row'] == 0 and cond['path'] == ()
                 and same(native['coefficients'], step['coefficients'])
                 and native['conditioning_digest'] == step['conditioning_digest'], 'Original state-conditioned native request')
            words = [native_word(w) for w in cond['full_state_words']]
            need(len(words) == 400, 'Complete original preference state')
            if state_words is None:
                state_words, state_sha = words, q['state_words_identity']
            need(words == state_words and state_sha == q['state_words_identity'], 'Same400 state across this row four actions')
            event_e, event = one('gc.event_log_words.' + str(i) + '.' + str(m) + '.return', phase='trial_objective')
            event_logs = array_words(event, 2)
            for local in locals_[1:]:
                ls, _ = cell(local['events'][m]['cell'], 2, True)
                need(ls == event_logs, 'H uses actual event-log words, not a renormalized replacement law')
            rho, kappa, amplitude = native['coefficients']
            events.append({'mode': m, 'source_sha256': n_e['sha256'],
                'raw_weight_f64_le': [native_word(x) for x in cond['raw_weight_words']],
                'increment_f64_le': [native_word(x) for x in cond['increment_words']],
                'quality_log_f64_le': event_logs, 'rho_f64_le': f64(rho),
                'kappa_f64_le': f64(kappa), 'amplitude_f64_le': f64(amplitude)})
            event_map.append({'gc_request': q_e, 'native_request': n_e, 'native_return': r_e,
                'event_log_return': event_e, 'conditioning_digest': native['conditioning_digest'],
                'original_native_child_words': cond['child_words'], 'original_native_step': step,
                'current_fee_F64': cond['current_fee_word'], 'preference_feature_words': cond['feature_words']})
        row_out.append({'row_id': row['identity'], 'packet_id': row['packet_identity'],
            'state_sha256': state_sha, 'policy_log_f64_le': logs,
            'fees': out_fees, 'events': events, 'terminals': terminals})
        row_map.append({'row_entry': row_e, 'policy_entry': policy_e, 'fee_entry': fee_e,
            'state_word_f64_le': state_words, 'actions': actions,
            'terminals': terminal_map, 'events': event_map})
    context_map = {}
    for c, (entry, value) in enumerate(forwards):
        logs, diagnostic = cell(value['context'], 2, c != 0)
        need(logs == context_logs and f64(value['value']) == f64(result['after_values'][c]),
             'Saved final column word to actual two-row context')
        context_map[COLUMNS[c]] = {'entry': entry, 'context': diagnostic, 'saved_value_f64_le': f64(value['value'])}
    root_e, root_review = one('sw.root_review.original')
    need(pin(root_review['raw']) == {k:root_review['source'][k] for k in ('bytes','sha256')}, 'Complete actual root review')
    mapping = {'schema': 'ndu.shared-W.trial-literal-source.v1', 'producer_source': C.TRIAL_SOURCE,
        'reused_reader_source': C.READER_SOURCE, 'new_kernel_definition_source': C.KERNEL_SOURCE,
        'original_archive': data['archive'], 'original_result': data['result'], 'actual_normal': normal_report,
        'same_pass_full_typed_and_causal_readback': verified_pin,
        'baseline_literal': pin(baseline_raw), 'baseline_literal_mapping': pin(baseline_map_raw),
        'original_point_result_entry': point_e, 'root_review_entry': root_e,
        'graph_entry': graph_e, 'objective_entry': obj_e, 'generation_seal': seal_e,
        'pre_target_readback': pre_e, 'target_request': release_qe, 'target_release': release_e,
        'rows': row_map, 'saved_F64_columns': context_map,
        'actual_target_law_identity': target_law, 'provider_source_sha256': provider_sha,
        'old_terminal_namespace': 'fresh-F-hard-conditional', 'new_terminal_namespace': 'cached-W-hard-endpoint',
        'old_definitions': old_defs, 'new_definitions': new_defs,
        'opaque_definition_ids_forced_equal': False, 'same_source_and_target_hard_scoring_semantics_checked': True,
        'selected_entries': [selected[k] for k in sorted(selected)],
        'new_model_codec_target_loader_native_or_interval_calls': 0,
        'saved_old_exposed_target_bodies_revalidated_by_inherited_reader': True,
        'this_mapping_is_not_a_new_endpoint_or_old_producer_receipt': True}
    fee_id = sha(encoded(tuple(row['fees'] for row in row_out)))
    utility = {'source': C.TRIAL_SOURCE, 'definitions': list(new_defs), 'kernel': C.KERNEL_SOURCE,
        'eta': 4, 'a': A_DEFINITION, 'J': 'raw action/context log law; normalized C0 raw weight words',
        'H': 'normalized event/action/context gross-quality CE; zero cash/C0'}
    definition = sha(encoded({'terminal': 'original hard Fraction atoms', 'law': 'saved F64 words'}))
    need(definition == old_input['binding']['data_definition_sha256'], 'Same exact digital data definition')
    family = {'utility': utility, 'fees': fee_id, 'cohort': point['public_cohort'],
        'target_law': target_law, 'terminal_mode': 'literal5'}
    strict = {'schema': 'ndu.finite-n2.saved-digital-real-interval.v1',
        'candidate_id': graph['identity'], 'comparison_family_sha256': sha(encoded(family)),
        'a_definition': A_DEFINITION, 'terminal_mode': 'literal5', 'support_size': 1,
        'payoff_semantics': 'retained_numeric_atoms', 'context_log_f64_le': context_logs,
        'rows': row_out, 'binding': {'producer_manifest_sha256': C.TRIAL_SOURCE,
            'producer_archive_sha256': data['archive']['sha256'],
            'producer_normal_sha256': sha(encoded(normal_report)),
            'saved_reader_result_sha256': verified_pin['sha256'],
            'root_origin_admission_sha256': sha(root_review['raw']),
            'source_mapping_sha256': sha(encoded(mapping)), 'complete_endpoint_sha256': obj_e['sha256'],
            'utility_definition_sha256': sha(encoded(utility)), 'data_definition_sha256': definition,
            'fee_definition_sha256': fee_id, 'cohort_sha256': point['public_cohort'],
            'target_release_sha256': release_e['sha256']}}
    out, mapped = encoded(strict), encoded(mapping)
    need(len(out) <= C.LITERAL_CAP and len(mapped) <= C.MAPPING_CAP, 'Complete finite literal/map byte envelopes')
    return out, mapped
