"""Selected typed saved extraction after exact successful full-DS admission."""
from fractions import Fraction as F
import wa_contract as C
from wa_io import need, fields, pin, raw_json
from wa_graph import wire, rat, iv, graph_check, visible
from wa_admission import admitted, same


def plain(x):
    if type(x) is F: return wire(x)
    if x is None or type(x) in (bool, int, str): return x
    if type(x) in (list, tuple): return [plain(v) for v in x]
    if type(x) is dict:
        need(all(type(k) is str for k in x), 'String-key selected metadata')
        return {k: plain(v) for k, v in x.items()}
    raise TypeError('No array, floating display or live object in normalized mathematical output')


def extract(data, store, check):
    from dsr_retained import Retained
    ar = producer = None
    try:
        ar, producer, binding_sha, producer_result, admission = admitted(data, store, check)
        ret = Retained(producer, binding_sha, check, endpoint='current')
        selected = {}; decoded_reports = {}; decodes = 0
        def take(seq):
            nonlocal decodes
            check(); decodes += 1; need(decodes <= 4096, 'Finite selected typed projections')
            r = ret.record(seq)
            value, typed_report, dense_report = ret.decode(r, validate=True)
            need(type(typed_report) is dict and type(dense_report) is dict
                 and typed_report.get('passed') is True and dense_report.get('passed') is True,
                 'Original decoder returns value, complete typed report and dense report')
            ret.embedded_acks(value, seq)
            selected[seq] = ret.entries[seq]
            decoded_reports[str(seq)] = {'typed': typed_report, 'dense_expansion': dense_report}
            return value
        def get(label, count=None):
            seqs = ret.series(label, count)
            return [(seq, take(seq)) for seq in seqs]
        def ack_record(ack, label):
            seq = ret.check_ack(ack, label)
            # Preserve the full bound entry even when a physical object was already
            # fully checked by the prior reader and is not rematerialized here.
            ret.record(seq); selected[seq] = ret.entries[seq]
            return seq
        def ack_value(ack, label): return take(ack_record(ack, label))

        indexes = get('ds.complete_generation_row_index', 2)
        fee_records = get('ds.original_and_new_fee_contract', 2)
        child_records = {}
        for seq, value in get('ds.complete_node_children'):
            ident = value['node_identity']
            need(ident not in child_records and len(child_records) < 422, 'Unique actual completed child-map return')
            child_records[ident] = (seq, value)
        signals = get('jw.complete_current_signals')
        need(0 <= len(signals) <= 10, 'At most five actual conditional laws per row; retain any affordable Stop-only graph')
        signal_map = {}
        for seq, sig in signals:
            ident = sig['parent_identity']
            need(ident not in signal_map and sig['same_signals_reused_for_all_sixteen_atoms'] is True
                 and sig['four_distinct_kernel_models_claimed'] is False
                 and sig['law_order_project_indices'] == (0, 2, 1, 3), 'One actual current law and T,A,I,V order')
            p = plain(sig['law']['p'])
            need(len(p) == 16 and sum(rat(v) for v in p) == 1 and min(rat(v) for v in p) >= C.PMIN,
                 'Complete saved sixteen-atom positive probability vector')
            signal_map[ident] = (p, seq)
        all_values = ret.series('ds.complete_class_node_value')
        need(10 <= len(all_values) <= 2110, 'All five original finite classes')
        dynamic = {}; legacy_class_choices = {c: [{}, {}] for c in ('static:U', 'static:TA', 'static:IV', 'dynamic', 'diagnostic')}
        for seq in all_values:
            val = take(seq); cls = val['class']; row = val['row']; key = val['key']
            need(cls in legacy_class_choices and type(row) is int and row in (0, 1)
                 and key not in legacy_class_choices[cls][row], 'Unique exact old class/row/key')
            legacy_class_choices[cls][row][key] = val['choice']
            if cls == 'dynamic': dynamic[(row, key)] = (val, seq)
        rows = []; joins = []; teacher = []; used_laws = set(); owner = None; target_identity = None
        used_child_records = set()
        for row_index, ((idx_seq, idx), (fee_seq, fee)) in enumerate(zip(indexes, fee_records)):
            need(idx['schema'] == 'ndu.dynamic-share.complete-target-free-row.v1'
                 and idx['endpoint'] == 'current' and type(idx['row']) is int and idx['row'] == row_index
                 and idx['targets_used'] is False and idx['sampling_calls'] == 0
                 and idx['weights_updated'] is False and idx['joint_reverse_executed'] is False
                 and idx['full_unrestricted_2flow_1reset_claim'] is False
                 and idx['share_ids'] == C.SHARES and idx['second_layer_atoms'] == (0, 15), 'Frozen full restricted graph identity')
            if owner is None: owner = idx['W_sha256']
            need(idx['W_sha256'] == owner == C.FIXED_W['sha256'] and type(idx['nodes']) is tuple and 1 <= len(idx['nodes']) <= 211,
                 'Same fixed shared W in both actual rows')
            f = fee['new']; fields(f, ('root', 'emit', 'refine', 'flow', 'entry', 'reset', 'decision'), 'Original complete tariff')
            need(all(type(v) is F for v in f.values()) and f['entry'] == f['reset'] == f['decision'] == C.P,
                 'Every path action uses the original exact fees')
            row = {'index': row_index, 'fees': {k: wire(f[k]) for k in ('root', 'emit', 'refine', 'flow')}, 'nodes': []}
            summaries = {v['summary']['key']: v['summary'] for v in idx['nodes']}
            need(len(summaries) == len(idx['nodes']), 'Unique exact index summaries')
            class_rows = []
            for item in idx['nodes']:
                fields(item, ('summary', 'receipt', 'children'), 'Original complete generation index entry')
                summary = item['summary']; key = summary['key']; ident = summary['identity']
                need(summary['endpoint'] == 'current' and summary['row'] == row_index
                     and summary['W_sha256'] == owner and summary['origin_root_identity'] == idx['root_identity']
                     and summary['origin_parent_identity'] == idx['origin_parent_identity'], 'Same origin at every current node')
                node_seq = ack_record(item['receipt'], 'ds.current_node')
                val, val_seq = dynamic[(row_index, key)]
                need(val['schema'] == 'ndu.dynamic-share.class-node-value.v1' and val['node_identity'] == ident
                     and val['true_argmax_from_overlapping_intervals'] is False, 'Teacher is an interval envelope, not an exact argmax claim')
                hard = ack_value(val['hard_receipt'], 'ds.bound_hard_return')
                need(hard['endpoint'] == 'current' and hard['row'] == row_index and hard['key'] == key
                     and hard['node_identity'] == ident, 'Exact hard reward belongs to this actual node')
                h = hard['hard']; qs = h['per_modality']
                need(type(qs) is tuple and len(qs) == 4 and all(type(x) is F and 0 <= x <= 1 for x in qs)
                     and type(h['joint']) is F and h['joint'] == (sum(qs, F(0)) / 4 + min(qs)) / 2
                     and h['quality_is_exact_rational'] is True and h['soft_gradient_claimed'] is False,
                     'Original hard quality algebra only; no decoder or target recomputation')
                bundle_seq = ack_record(hard['bundle_receipt'], 'ds.complete_hard_bundle')
                seal_seq = ack_record(hard['dynamic_generation_receipt'], 'ds.complete_generation_seal')
                target_seq = ack_record(hard['original_target_release_receipt'], None)
                target = (target_seq, hard['target_value_digest'], hard['target_law_identity'])
                if target_identity is None: target_identity = target
                need(target == target_identity and node_seq < bundle_seq < seal_seq < target_seq
                     < val['hard_receipt']['sequence'] < val_seq, 'Same real target release after complete generation, before hard/value')
                child = item['children']; fields(child, ('flows', 'reset'), 'Original child-map shape')
                child_seq, child_record = child_records[ident]; used_child_records.add(ident)
                all_kids = tuple(k for ids in child['flows'].values() for k in ids)
                if child['reset'] is not None: all_kids += (child['reset'],)
                need(child_record['key'] == key and same(child_record['children'], child)
                     and child_record['child_identities'] == tuple(summaries[k]['identity'] for k in all_kids)
                     and all(summaries[k]['predecessor'] == ident for k in all_kids)
                     and node_seq < child_seq < idx_seq < seal_seq,
                     'Independent original child-map return and same actual predecessor identities')
                children = {'flow:' + k: list(v) for k, v in child['flows'].items()}
                if child['reset'] is not None: children['reset'] = [child['reset']]
                p = None; law_seq = None
                if child['flows']:
                    need(ident in signal_map, 'Conditional law from this current parent')
                    p, law_seq = signal_map[ident]; used_laws.add(ident)
                node = {k: plain(summary[k]) for k in ('key', 'identity', 'history', 'remaining_flows',
                        'remaining_resets', 'cash', 'entry_paid', 'physical_ticks')}
                node.update(hard=wire(h['joint']), children=children, p=p); row['nodes'].append(node)
                # All existing teacher values/choices are preserved, never assigned
                # to the new actor or used as its observable feature input.
                class_rows.append({'key': key, 'identity': ident, 'original_choice': val['choice'],
                    'optimal_envelope': plain(val['optimal_envelope']),
                    'original_own_policy_value': plain(val['own_policy_value']),
                    'original_record_sequence': val_seq})
                joins.append({'row': row_index, 'key': key, 'node_identity': ident,
                    'index_sequence': idx_seq, 'current_node_sequence': node_seq,
                    'completed_children_sequence': child_seq,
                    'fee_sequence': fee_seq, 'law_sequence': law_seq,
                    'dynamic_value_sequence': val_seq, 'hard_sequence': val['hard_receipt']['sequence'],
                    'bundle_sequence': bundle_seq})
            rows.append(row); teacher.append({'index': row_index, 'nodes': class_rows})
        checked = graph_check(rows)
        need(len(dynamic) == sum(len(r['nodes']) for r in rows) and used_laws == set(signal_map)
             and used_child_records == set(child_records),
             'All dynamic teacher nodes and actual laws accounted for')
        for cls, tables in legacy_class_choices.items():
            need(all(set(tables[i]) == set(checked[i][0]) for i in (0, 1)), 'Every original class uses the same complete graph')
        for i, (nodes, actions, fees, order) in enumerate(checked):
            for key, node in nodes.items():
                old_value = dynamic[(i, key)][0]
                expected_legal = {'stop': True, 'shares': tuple(a[5:] for a in actions[key] if a.startswith('flow:')),
                                  'reset': 'reset' in actions[key]}
                need(same(old_value['legal'], expected_legal)
                     and same(child_records[node['identity']][1]['legal'], expected_legal),
                     'All current legal masks independently match both saved returns')
        comparison_seq, comparison = get('ds.complete_comparison_values', 1)[0]
        need(same(producer_result['comparison_values'], comparison), 'Original full comparison RESULT bridge')
        original_teacher = {'schema': C.PROFILE + '.original-teacher', 'rows': teacher,
            'all_original_class_choices': plain(legacy_class_choices),
            'all_original_comparisons': plain(comparison), 'original_comparison_sequence': comparison_seq,
            'no_original_acceptance_or_policy_changed': True, 'online_actor_claimed': False}
        need(len(raw_json(original_teacher)) <= 8 << 20, 'Complete teacher projection cap; never crop')
        store.obj('TEACHER.original_projection.json', original_teacher)
        view = {'schema': C.PROFILE + '.visible-graph', 'parent_source_manifest_sha256': C.PARENT_MF,
            'W_sha256': owner, 'rows': visible(rows), 'hard_rewards_or_teacher_values_present': False,
            'fixed_request_mu': [wire(F(1, 2)), wire(F(1, 2))]}
        graph = {'schema': C.PROFILE + '.extracted-graph', 'parent_source_manifest_sha256': C.PARENT_MF,
            'producer_binding_sha256': binding_sha, 'W_sha256': owner, 'rows': rows,
            'original_target_identity': plain(target_identity),
            'fixed_request_mu': [wire(F(1, 2)), wire(F(1, 2))],
            'original_teacher': pin(raw_json(original_teacher)), 'visible_graph': pin(raw_json(view)),
            'original_acceptance_and_owner_unchanged': True}
        need(len(raw_json(graph)) <= 8 << 20 and len(raw_json(view)) <= 8 << 20,
             'Complete graph and separate visible projection caps')
        store.obj('GRAPH.json', graph); store.obj('VISIBLE_GRAPH.json', view)
        used = {n: producer.hashes[n] for n in sorted(producer.used)}
        need(len(used) <= 20000, 'Bounded complete selected member map')
        selected_report = {'schema': C.PROFILE + '.selected-source-map',
            'INDEX': producer.hashes['evidence/INDEX.json'],
            'selected_entries': {str(k): v for k, v in sorted(selected.items())},
            'all_read_original_members': used, 'node_joins': joins,
            'typed_projections': decodes, 'decoded_reports': decoded_reports,
            'each_decoded_graph_typed_validated': True,
            'ACK_only_sequences': [seq for seq in sorted(selected) if str(seq) not in decoded_reports],
            'ACK_only_physical_graphs_rematerialized_here': False,
            'CAS_compressed_and_uncompressed_original_pins_checked': True,
            'full_physical_audit_reexecuted': False}
        need(len(raw_json(selected_report)) <= 8 << 20, 'Complete selected original map cap')
        store.obj('SELECTED_SOURCE_MAP.json', selected_report)
        store.obj('SOURCE_ADMISSION.json', admission)
        for a in (producer, ar): a.stable()
        result = {'schema': C.PROFILE + '.extract-result', 'passed': True,
            'graph': store.files['GRAPH.json'], 'visible_graph': store.files['VISIBLE_GRAPH.json'],
            'teacher': store.files['TEACHER.original_projection.json'],
            'selected_source_map': store.files['SELECTED_SOURCE_MAP.json'],
            'source_admission': store.files['SOURCE_ADMISSION.json'],
            'gate_originals': {k: store.files['evidence/' + k + '.json'] for k in
                ('producer_normal', 'producer_result', 'producer_receipt',
                 'independent_reader_result', 'root_actual_admission')},
            'rows': 2, 'nodes': sum(len(x['nodes']) for x in rows),
            'risk_points_or_isqrt_calls': 0, 'new_model_codec_native_or_DS_calls': 0,
            'actual_physical_parent_pass_required': True, 'trained_actor_claimed': False}
        return result
    finally:
        error = None
        for a in (producer, ar):
            if a is not None:
                try: a.close()
                except BaseException as exc:
                    if error is None: error = exc
                    else: error.add_note('Additional original close: ' + repr(exc))
        if error is not None: raise error

