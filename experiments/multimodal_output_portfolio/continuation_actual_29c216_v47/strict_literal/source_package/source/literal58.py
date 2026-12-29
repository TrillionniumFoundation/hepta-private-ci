"""Map one successful 58b6 point's selected originals to a new literal5 problem.

No producer, codec, target loader, reference evaluator or mathematical kernel is
imported. The inherited SelectedEvidence supplies validated immutable values.
"""
from fractions import Fraction
from literal_words import need, sha, f64, native_word, array_words, scalar, encoded, same, cell

POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
KERNEL_SHA = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
ARCHIVE_SHA = 'b4fc078cf17a2722508d60fbb348aa6ef3edba90497e5fa2eb47ba436b262bda'
ARCHIVE_BYTES = 99597944
COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
KEYS = (('stop',),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
NODE_NAMES = ('stop',) + tuple('paid:' + str(m) + ':' + s for m in range(4) for s in ('-', '+'))
A_DEFINITION = 'rn64_one_plus_rho'


def _row(i, row_e, row, fee_item, forwards, reqs, rets, hard_rows, join_rows,
         sealed_entries, objective, release_e, graph, one, many, ack):
    need(row_e['phase'] == 'fresh_f_row' + str(i)
         and row['identity'] == objective['row_identities'][i]
         and tuple(k for k, _, _ in row['node_returns']) == KEYS,
         'Original row order and every generated terminal')
    nodes = {k: (identity, receipt) for k, identity, receipt in row['node_returns']}
    locals_ = [v['rows'][i] for _, v in forwards]
    need(all(v['row_identity'] == row['identity'] for v in locals_), 'All scalar columns use the same row')
    policy_e, policy = many('gc.visible_policy:return', 2)[i]
    need(policy_e['phase'] == row_e['phase'] and policy['identity'] == row['policy_identity'],
         'Actual visible policy of this generated row')
    need(policy['allowed'] == (True,) * 5 and f64(policy['inverse_temperature']) == f64(4.0)
         and policy['routing_floor'] == 0, 'Original complete fixed five-action routing support')
    policy_logs = array_words(policy['log_policy'], 5)
    actions = []
    for c, local in enumerate(locals_):
        logs, diag = cell(local['action'], 5, c != 0)
        need(logs == policy_logs, 'All five columns use exact same actual action log words')
        actions.append(diag)
    fee_e, fee_record = fee_item
    fees = locals_[0]['fees']
    need(fee_e['phase'] == row_e['phase'] and fee_record['original']['fee_identity'] == row['fee_identity'],
         'This actual original fee record')
    same(fees, fee_record['original']['fees'], 'No transformed or relocated cash definition')
    need(type(fees['static_total']) is tuple and len(fees['static_total']) == 16
         and type(fees['terminal']) is tuple and len(fees['terminal']) == 4
         and type(fees['current']) is tuple and len(fees['current']) == 4,
         'Complete original per-row fee vectors')
    out_fees = {'source_sha256': fee_e['sha256'], 'stop': scalar(fees['static_total'][15]),
        'terminal': [scalar(x) for x in fees['terminal']],
        'current': [scalar(x) for x in fees['current']],
        'dynamic_root': scalar(fees['dynamic_root']), 'critic': scalar(fees['critic'])}
    terminals = []; terminal_map = []
    for j, key in enumerate(KEYS):
        terminal_e, terminal = one('gc.terminal.' + str(i) + '.' + repr(key) + '.return')
        hard_e, hard = hard_rows[9 * i + j]
        join_e, join = join_rows[9 * i + j]
        emitted = sealed_entries[9 * i + j]
        need(hard['row'] == join['row'] == emitted['row'] == i
             and hard['key'] == join['key'] == emitted['key'] == key,
             'Every original terminal joins its own actual output/reward')
        node_id = nodes[key][0]
        need(terminal['node_identity'] == hard['node_identity'] == join['node_identity']
             == emitted['node_identity'] == node_id
             and hard['output_identity'] == join['output_identity'] == emitted['output_identity'],
             'Actual generated node and emitted output identities')
        same(ack(join['hard_receipt'], 'gh.bound_hard_return'), hard_e, 'Hard provider original ACK')
        same(hard['target_release_receipt'], objective['target_release_receipt'], 'Actual target-release ACK')
        same(hard['generation_receipt'], objective['generation_receipt'], 'Actual full72 seal ACK')
        need(hard['generation_identity'] == objective['generation_identity']
             and hard['target_law_identity'] == objective['target_law_identity'], 'Original output/target law')
        same(hard['bundle_receipt'], emitted['receipt'], 'Reward consumes the originally sealed bundle')
        bundle_e = ack(emitted['receipt'], 'gh.complete_bundle')
        need(bundle_e['sequence'] < objective['generation_receipt']['sequence']
             < release_e['sequence'] < hard_e['sequence'] < join_e['sequence'] < terminal_e['sequence'],
             'Output seal, target release, actual hard reward and terminal order')
        need(type(emitted['payload_pins']) is tuple and len(emitted['payload_pins']) == 4,
             'All four sealed emitted-payload pins are retained')
        actual = hard['hard_return']
        need(actual['quality_is_exact_rational'] is True and actual['soft_gradient_claimed'] is False,
             'Actual four-quality hard return; no new score evaluation')
        saved = (actual['joint'], *actual['per_modality'])
        need(type(terminal['values']) is tuple and len(saved) == 5
             and all(type(x) is Fraction for x in saved)
             and terminal['kinds'] == ('retained_hard_constant',) * 5
             and terminal['derivatives'] == (None,) * 5 and terminal['hard_gradient'] is False,
             'Complete hard constants without fabricated hard gradients')
        same(terminal['values'], saved, 'All five original exact hard atoms')
        same(terminal['definitions'], graph['definitions'], 'Five original terminal definitions')
        need(terminal['provider_source_sha256'] == graph['provider_source_sha256'], 'Actual hard provider source')
        terminals.append({'key': NODE_NAMES[j], 'source_sha256': terminal_e['sha256'],
                          'values': [scalar(x) for x in saved]})
        terminal_map.append({'terminal': terminal_e, 'hard': hard_e, 'provider_join': join_e,
            'node_identity': node_id, 'bundle_ACK_entry': bundle_e,
            'output_identity': emitted['output_identity'], 'payload_pins': emitted['payload_pins']})
    events = []; event_map = []; state_words = None; state_sha = None
    for m in range(4):
        request_e, request = many('gc.native.' + str(m) + '.request', 2)[i]
        native_e, native = reqs[4 * i + m]
        returned_e, returned = rets[4 * i + m]
        cond = native['conditioning']; step = returned['step']
        need(request['actual_row'] == cond['tree_identity'] == row['identity']
             and cond['node_identity'] == nodes[('stop',)][0]
             and cond['input_identity'] and cond['action'] == m + 1
             and cond['row'] == 0 and cond['path'] == (), 'Original full state and exact action conditioning')
        same(request['conditioning'], {k: cond[k] for k in request['conditioning']},
             'All original owner/input/law/resource bindings enter this native call')
        same(request['child_node_identities'], tuple(nodes[('paid', m, s)][0] for s in (-1, 1)),
             'C0 children are these two generated terminal nodes')
        same(request['child_terminal_values'], tuple(hard_rows[9 * i + 1 + 2 * m + k][1]['hard_return']['joint']
                                                   for k in (0, 1)), 'Original C0 gross terminal atoms')
        same(request['terminal_fee'], fees['terminal'][m], 'Original inside-C0 terminal fee')
        same(request['current_fee'], fees['current'][m], 'Original outside-C0 current fee')
        need(request_e['sequence'] < native_e['sequence'] < returned_e['sequence'], 'Original scalar call order')
        same(native['coefficients'], step['coefficients'], 'Actual retained psi coefficients before/after native call')
        need(step['conditioning_digest'] == native['conditioning_digest'], 'Same original scalar conditioning')
        need(tuple(native_word(x) for x in cond['child_words']) == tuple(f64(x) for x in request['children']),
             'Original rounded native children remain exact diagnostic words')
        need(native_word(cond['current_fee_word']) == f64(returned['outside_fee']), 'Original F64 fee word')
        need(type(cond['full_state_words']) is tuple and len(cond['full_state_words']) == 400,
             'Actual complete 400-word preference state')
        words = [native_word(w) for w in cond['full_state_words']]
        if state_words is None:
            state_words, state_sha = words, request['state_words_identity']
        need(state_words == words and state_sha == request['state_words_identity'], 'One original root state in all four C0')
        event_e, log_value = one('gc.event_log_words.' + str(i) + '.' + str(m) + '.return')
        log_words = array_words(log_value, 2)
        for local in locals_[1:]:
            event = local['events'][m]
            logs, _ = cell(event['cell'], 2, True)
            need(logs == log_words and f64(event['probability_plus']) == native_word(cond['raw_weight_words'][1]),
                 'H uses the actual event log words, separately from exact C0 weight normalization')
        rho, kappa, amplitude = native['coefficients']
        events.append({'mode': m, 'source_sha256': native_e['sha256'],
            'raw_weight_f64_le': [native_word(w) for w in cond['raw_weight_words']],
            'increment_f64_le': [native_word(w) for w in cond['increment_words']],
            'quality_log_f64_le': log_words, 'rho_f64_le': f64(rho),
            'kappa_f64_le': f64(kappa), 'amplitude_f64_le': f64(amplitude)})
        event_map.append({'gc_request': request_e, 'native_request': native_e, 'native_return': returned_e,
            'event_log_return': event_e, 'conditioning_digest': native['conditioning_digest'],
            'original_native_child_words': list(cond['child_words']),
            'original_native_step': step, 'current_fee_F64': cond['current_fee_word'],
            'preference_feature_words': list(cond['feature_words'])})
    output = {'row_id': row['identity'], 'packet_id': row['packet_identity'], 'state_sha256': state_sha,
        'policy_log_f64_le': policy_logs, 'fees': out_fees, 'events': events, 'terminals': terminals}
    mapping = {'row_entry': row_e, 'policy_entry': policy_e, 'fee_entry': fee_e,
        'state_word_f64_le': state_words, 'action_diagnostics': actions,
        'terminal_sources': terminal_map, 'event_sources': event_map}
    return output, mapping


def extract_literal(archive, result, binding, admission, evidence, *, native_callbacks=None):
    """Return (original strict-input bytes, exact-source mapping report).

    All selected graph originals are first retained by archive.files. The
    target-release body and media bodies are not requested by this mapper.
    Optional native_callbacks must be the original 71 values from this SAME
    evidence object's completed callback extraction, in exact index order.
    """
    need(archive.report['sha256'] == ARCHIVE_SHA and archive.report['bytes'] == ARCHIVE_BYTES
         and archive.report['member_count'] == 16775, 'This one actual complete 58b6 endpoint')
    need(binding['source_manifest_sha256'] == result['source_manifest_sha256'] == POINT_SHA
         and result['passed'] is True and result['new_model_updates'] == 0,
         'Actual successful fixed point, not a prospective endpoint')
    selected = {}; values = {}

    def load(entry):
        value = evidence.value(entry)
        selected[entry['sequence']] = dict(entry)
        return value

    def many(label, count):
        entries = evidence.labels.get(label, ())
        need(len(entries) == count, 'Fixed complete selected count: ' + label)
        return [(e, load(e)) for e in entries]

    def one(label):
        return many(label, 1)[0]

    def ack(reference, label, *, phase=None):
        need(type(reference) is dict and set(reference) ==
             {'durable', 'sequence', 'sha256', 'run_identity', 'representation', 'phase_id'}
             and reference['durable'] is True and reference['run_identity'] == evidence.run_identity
             and reference['representation'] == evidence.index['schema']
             and type(reference['sequence']) is int and 1 <= reference['sequence'] <= len(evidence.entries),
             'Actual original six-field ACK')
        e = evidence.entries[reference['sequence'] - 1]
        need(e['label'] == label and e['sha256'] == reference['sha256']
             and e['phase'] == reference['phase_id'] and (phase is None or e['phase'] == phase),
             'ACK identifies exact original label/phase/full graph bytes')
        return e

    obj_e, objective = one('encoder_gc.actual_same_point_objective')
    same(objective, result['objective'], 'Actual JSON result and original typed objective')
    graph_e, graph = one('gc.complete_scalar_graph_index')
    need(graph['identity'] == objective['graph_identity'] and graph['LINEARIZE'] == 8
         and graph['VJP'] == 0 and graph['same_generated_graph_for_J_and_H'] is True,
         'One full scalar graph shared by all five columns')
    same(graph['row_identities'], objective['row_identities'], 'Ordered actual scalar rows')
    same(graph['definitions'], objective['definitions'], 'Same original terminal definitions')
    same(graph['values'], objective['values'], 'Same saved F64 objective values')
    need(graph_e['phase'] == obj_e['phase'] == 'fresh_f_objective', 'Original forward scalar phase')
    rows = many('gc.complete_row_index', 2)
    fee_rows = many('gc.fixed_fee_contract', 2)
    seal_e, seal = one('gh.complete_generation_seal')
    need(seal['identity'] == objective['generation_identity']
         and seal['value']['bundles'] == 18 and seal['value']['payloads'] == 72
         and seal['value']['source_manifest_sha256'] == POINT_SHA
         and seal['value']['full_typed_readback_passed'] is True
         and seal['value']['new_target_reads_before_seal'] == 0, 'Original full72 output seal')
    same(tuple(v['packet_identity'] for _, v in rows), seal['value']['observation_identities'],
         'Two original row packets are exactly the two sealed observations')
    need(seal['value']['cohort_identity'] == result['public_cohort'], 'Same actual public cohort')
    same(ack(objective['generation_receipt'], 'gh.complete_generation_seal'), seal_e,
         'Objective points at this original generation seal')
    rb_e = ack(seal['value']['full_readback_receipt'], 'gh.pre_target_full_readback')
    release_e = ack(objective['target_release_receipt'], 'gh.target_cache.return')
    release_qe, release_q = one('gh.target_cache.request')
    need(rb_e['sequence'] < seal_e['sequence'] < release_qe['sequence'] < release_e['sequence'],
         'Complete original output retention precedes actual target release')
    same(release_q['generation_receipt'], objective['generation_receipt'], 'Release request same seal')
    need(release_q['generation_identity'] == seal['identity'], 'Same generation in release request')
    need(result['target_cache']['failed'] is False and result['target_cache']['returns'] == 1
         and result['target_cache']['full_export_body_reads'] == 3
         and result['target_cache']['new_private_target_source_reads'] == 0,
         'Original one old-exposed release, never a new target read here')
    cb_entries = evidence.labels.get('gc.native_callback', ())
    need(len(cb_entries) == 71, 'One complete original 71-callback session')
    if native_callbacks is None:
        callbacks = tuple(load(e) for e in cb_entries)
    else:
        need(type(native_callbacks) is tuple and len(native_callbacks) == 71
             and all(e['sequence'] in evidence.checked for e in cb_entries),
             'Shared pass already decoded all exact callback graphs')
        callbacks = native_callbacks
        for e in cb_entries: selected[e['sequence']] = dict(e)
    reqs = [(e, v) for e, v in zip(cb_entries, callbacks)
            if (v.get('operation'), v.get('phase')) == ('native_c0_scalar', 'request')]
    rets = [(e, v) for e, v in zip(cb_entries, callbacks)
            if (v.get('operation'), v.get('phase')) == ('native_c0_scalar', 'returned')]
    need(len(reqs) == len(rets) == 8, 'Exactly eight actual scalar C0 calls')
    forwards = []
    for name in COLUMNS:
        e, v = one('gc.' + name + '.complete_scalar_forward')
        need(e['phase'] == 'fresh_f_objective' and v['name'] == name
             and v['terminal_kind'] == 'retained_hard_constant' and v['hard_codec_derivative'] is False,
             'Original conditional hard terminal scalar column')
        forwards.append((e, v))
    context_logs = array_words(graph['context_logs'], 2)
    f64_columns = {}
    for c, (e, v) in enumerate(forwards):
        logs, diag = cell(v['context'], 2, c != 0)
        need(logs == context_logs, 'One original context log-law in all five columns')
        need(f64(v['value']) == f64(objective['values'][c]), 'Original returned point words')
        f64_columns[COLUMNS[c]] = {'entry': e, 'context': diag, 'saved_value_f64_le': f64(v['value'])}
    hard_rows = many('gh.bound_hard_return', 18)
    join_rows = many('gh.hard_provider.source_join', 18)
    sealed_entries = seal['value']['entries']
    need(type(sealed_entries) is tuple and len(sealed_entries) == 18, 'Complete fixed18 emitted entries')
    output_rows = []; row_maps = []
    # The second half is deliberately a projection of saved values only.
    for i, (row_e, row) in enumerate(rows):
        output, mapping = _row(i, row_e, row, fee_rows[i], forwards, reqs, rets,
            hard_rows, join_rows, sealed_entries, objective, release_e, graph,
            one, many, ack)
        output_rows.append(output); row_maps.append(mapping)
    source_before = archive.value('SOURCE_BEFORE.json')
    root_review_raw = archive.member('ROOT_REVIEW.original.json')
    selected_readback = archive.files.json('checks/LITERAL_GRAPH_READBACK.json', {
        'schema': 'ndu.samepoint58.literal5.selected-readback.v1', 'passed': True,
        'point_run_identity': evidence.run_identity,
        'complete_selected_graphs': [evidence.checked[k] for k in sorted(selected)],
        'all_declared_literal_source_relations_completed': True,
        'all_unselected_graphs_decoded': False, 'new_math_or_model_calls': 0})
    fee_identity = sha(encoded(tuple(row['fees'] for row in output_rows)))
    mapping = {'schema': 'ndu.samepoint58.literal5.source-map.v1',
        'producer_manifest_sha256': POINT_SHA, 'kernel_manifest_sha256': KERNEL_SHA,
        'producer_archive': {k: archive.report[k] for k in ('bytes', 'sha256', 'member_count')},
        'graph_entry': graph_e, 'objective_entry': obj_e,
        'generation_seal': seal_e, 'pre_target_readback_ACK_entry': rb_e,
        'target_release_request': release_qe, 'target_release_ACK_entry': release_e,
        'target_body_materialized_here': False, 'source_before_sha256': sha(encoded(source_before)),
        'root_review_sha256': sha(root_review_raw), 'admission': admission,
        'this_pass_selected_readback': selected_readback,
        'rows': row_maps, 'saved_F64_columns': f64_columns,
        'selected_entries': [selected[k] for k in sorted(selected)],
        'actual_source_math_recomputed_here': False,
        'literal_terminal_semantics': 'original exact hard Fraction atoms; no codec or inner CE replay',
        'fee_semantics': 'original saved Fractions at original graph positions; exact subtraction in new problem',
        'coefficient_a': A_DEFINITION, 'a_was_not_captured_as_a_separate_producer_word': True,
        'native_child_words_are_original_diagnostics_not_exact_Fraction_subtraction': True,
        'partial_graph_scope': 'complete central namespace and consumed CAS/typed/ACK only; full prior admission separate'}
    utility = {'source': POINT_SHA, 'definitions': list(graph['definitions']),
        'kernel': KERNEL_SHA, 'eta': 4, 'a': A_DEFINITION,
        'J': 'raw action/context log law; normalized C0 raw weight words',
        'H': 'normalized event/action/context gross-quality CE; zero cash/C0'}
    family = {'utility': utility, 'fees': fee_identity, 'cohort': result['public_cohort'],
        'target_law': objective['target_law_identity'], 'terminal_mode': 'literal5'}
    strict_input = {'schema': 'ndu.finite-n2.saved-digital-real-interval.v1',
        'candidate_id': graph['identity'], 'comparison_family_sha256': sha(encoded(family)),
        'a_definition': A_DEFINITION, 'terminal_mode': 'literal5', 'support_size': 1,
        'payoff_semantics': 'retained_numeric_atoms', 'context_log_f64_le': context_logs,
        'rows': output_rows, 'binding': {
            'producer_manifest_sha256': POINT_SHA, 'producer_archive_sha256': ARCHIVE_SHA,
            'producer_normal_sha256': sha(encoded(admission['normal'])),
            'saved_reader_result_sha256': selected_readback['sha256'],
            'root_origin_admission_sha256': sha(root_review_raw),
            'source_mapping_sha256': sha(encoded(mapping)), 'complete_endpoint_sha256': obj_e['sha256'],
            'utility_definition_sha256': sha(encoded(utility)),
            'data_definition_sha256': sha(encoded({'terminal': 'original hard Fraction atoms', 'law': 'saved F64 words'})),
            'fee_definition_sha256': fee_identity, 'cohort_sha256': result['public_cohort'],
            'target_release_sha256': release_e['sha256']}}
    return encoded(strict_input), mapping
