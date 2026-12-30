"""Independently connect extracted values to complete selected original graphs."""
from fractions import Fraction as F
import json
from exact_relations import P, BOX, ORDER, ATOM_WORDS, number, interval, clipped, dyadic72, fees, geometry, parent_enclosure
from selected_originals import plain

RESTRICTION = 'root-flow; second-flow-or-reset-only-after-first-atom-0-or-15; no-root-reset'


def identical(a, b):
    return json.dumps(plain(a), sort_keys=True, separators=(',', ':'), allow_nan=False) == json.dumps(plain(b), sort_keys=True, separators=(',', ':'), allow_nan=False)


def audit_selected_report(originals, selected_report, audit):
    fields = {'schema', 'original_index', 'selected_records', 'copied_CAS_members',
              'embedded_original_ACKs_checked', 'all_other_typed_graphs_revalidated_here',
              'complete_parent_reader_actual_is_mandatory', 'live_constructors', 'new_scientific_calls'}
    audit.require(type(selected_report) is dict and set(selected_report) == fields and
                  selected_report['schema'] == 'ndu.four-modal.saved-frontier-enclosure.v1.selected-originals',
                  'Complete original selected-report schema and field set')
    audit.require(identical(selected_report['original_index'], originals.index_pin),
                  'Selected report binds the complete independently read index bytes')
    declarations = {k: selected_report[k] for k in ('all_other_typed_graphs_revalidated_here',
                    'complete_parent_reader_actual_is_mandatory', 'live_constructors', 'new_scientific_calls')}
    audit.require(identical(declarations, {'all_other_typed_graphs_revalidated_here': False,
                  'complete_parent_reader_actual_is_mandatory': True, 'live_constructors': 0,
                  'new_scientific_calls': 0}), 'Mandatory original parent reader and exact scalar-only scope')
    audit.require(type(selected_report['embedded_original_ACKs_checked']) is int and
                  selected_report['embedded_original_ACKs_checked'] >= 0, 'Original nonnegative ACK counter')
    rows = selected_report['selected_records']
    audit.require(type(rows) is list and len(rows) == len(originals.selected), 'Complete selected record count')
    for row, seq in zip(rows, sorted(originals.selected)):
        audit.require(type(row) is dict and set(row) == {'entry', 'typed_validation', 'dense_expansion'},
                      'Original selected record fields')
        audit.require(identical(row['entry'], originals.entries[seq]),
                      'All selected original entry words, including name/phase/label/bytes/SHA')
    expected = {name.removeprefix('parent_selected/'): originals.archive.read_pins[name]
                for name in originals.blobs}
    audit.require(identical(selected_report['copied_CAS_members'], expected),
                  'Every copied compressed CAS member size and SHA matches its full independent read')


def audit_extraction(originals, extracted, parent_result, parent_reader_result, selected_report, audit):
    names = [n for n in ('current', 'trial0', 'trial1') if n in parent_reader_result['joint_endpoints']]
    audit.require(names and names[0] == 'current' and set(names) == set(parent_reader_result['joint_endpoints']) == set(extracted['endpoints']) and len(names) == 1 + parent_result['evaluated_candidates'], 'Exact actual endpoint set, with no invented candidate')
    audit.require(extracted['fixed_head_sha256'] == parent_result['fixed_selected_head_sha256'], 'Same original fixed head')
    owner = packets = None
    per_row_fees = {}
    total_nodes = 0
    for endpoint in names:
        current = extracted['endpoints'][endpoint]
        indices = {}
        for seq in originals.series('jw.complete_generation_row_index', endpoint):
            value = originals.get(seq); row = value['row']
            audit.require(type(row) is int and row in (0, 1) and row not in indices and value['schema'] == 'ndu.joint.complete-target-free-row.v1' and value['endpoint'] == endpoint and value['targets_used'] is False and value['sampling_calls'] == 0 and value['fixed_portfolio'] == (F(1, 4),)*4 and value['continuous_portfolio_optimum'] is False and value['action_restriction'] == RESTRICTION and tuple(value['second_layer_atoms']) == (0, 15) and value['full_unrestricted_2flow_1reset_claim'] is False, 'Original target-free sparse index contract')
            indices[row] = seq, value
            if owner is None:
                owner = value['owner_identity']
            audit.require(value['owner_identity'] == owner, 'Same fixed head owner across rows and W endpoints')
        audit.require(set(indices) == {0, 1}, 'Two unique original row indices')
        these_packets = tuple(indices[r][1]['packet_identity'] for r in (0, 1))
        if packets is None:
            packets = these_packets
        audit.require(these_packets == packets, 'Same two original requests across candidates')
        u_seq, u = originals.one('jw.complete_initial_value', endpoint)
        n_seq, n = originals.one('jw.actual_initial_law', endpoint)
        audit.require(u['schema'] == 'ndu.joint.initial-U.endpoint.v1' and u['endpoint'] == endpoint and tuple(u['packet_identities']) == packets and identical(u['initial_law'], n) and originals.acknowledgement(u['initial_law_receipt'], 'jw.actual_initial_law', u_seq) == n_seq and u['ordinary_paid_J_is_a_separate_gate'] is True and u['two_reference_weights_are_not_a_population_distribution'] is True and n['schema'] == 'ndu.joint-initial.reference-law.v1' and n['population_or_semantic_anchor_claim'] is False, 'Actual same-W initial law and original objective scope')
        expected = parent_reader_result['joint_endpoints'][endpoint]
        audit.require(identical(expected['U'], u['U']) and identical(expected['rows'], u['row_values']) and identical(expected['initial_law'], n), 'Complete parent saved reader binds U/rows/law')
        audit.require(current['W_sha256'] == u['W_sha256'] and current['initial_law_sequence'] == n_seq and current['initial_value_sequence'] == u_seq and identical(current['initial_law'], plain(n)) and identical(current['nu'], n['nu']) and identical(current['source_own_U'], u['U']) and identical(current['source_initial_risk'], plain(u['risk'])), 'Extraction preserves all initial owner/law/value identities')
        audit.require(current['actual_selected_policy'] == 'offline_hard_oracle_finite_table' and current['shared_actor_realizer_actual'] is None and current['shared_actor_feasible_lower'] is None, 'Offline table is not an implemented actor')
        hard, vals, rows = {}, {}, {}
        for label, target, key_name in (('jw.bound_hard_return', hard, 'node_identity'), ('jw.complete_node_value', vals, 'node_identity'), ('jw.complete_row_value', rows, 'row')):
            for seq in originals.series(label, endpoint):
                value = originals.get(seq); key = value[key_name]
                audit.require(key not in target, 'Unique original ' + label)
                target[key] = seq, value
        audit.require(set(rows) == {0, 1} and len(hard) == len(vals) == sum(len(x[1]['nodes']) for x in indices.values()), 'One hard/own value for every original observed node')
        all_ids = set()
        audit.require([row['row'] for row in current['rows']] == [0, 1], 'Extracted row order')
        for selected in current['rows']:
            row = selected['row']; index_seq, index = indices[row]
            fee_seqs = [s for s in originals.series('jw.original_and_new_fee_contract', endpoint) if originals.entries[s]['phase'] == 'jw_%s_r%d_generate' % (endpoint, row)]
            audit.require(len(fee_seqs) == 1, 'One original fee record per generated row')
            source_fee = originals.get(fee_seqs[0])
            audit.require(source_fee['selected_policy_tariff_not_total_offline_execution_cost'] is True, 'Original path tariff distinct from enumeration cost')
            f = fees(source_fee['new'])
            if row not in per_row_fees:
                per_row_fees[row] = f
            audit.require(per_row_fees[row] == f and fees(selected['fees']) == f and selected['fee_sequence'] == fee_seqs[0], 'No candidate or extraction tariff substitution')
            audit.require(selected['W_sha256'] == u['W_sha256'] and selected['packet_identity'] == packets[row] and selected['head_owner_identity'] == owner and selected['generation_index_sequence'] == index_seq, 'Extracted W/input/head/generation linkage')
            g = geometry(f, True)
            saved_nodes = {x['summary']['key']: x for x in selected['nodes']}
            source_nodes = {x['summary']['key']: x for x in index['nodes']}
            audit.require(len(saved_nodes) == len(selected['nodes']) and len(source_nodes) == len(index['nodes']) and list(saved_nodes) == list(source_nodes) == list(g), 'Complete actual83 history enumeration')
            flows = sum(x['legal']['flow'] for x in g.values())
            expected_counts = {'nodes': len(g), 'flow_decisions': flows, 'physical_branches': 16*flows, 'q_steps': 256*flows, 'active_candidates': 64*flows, 'resets': sum(x['legal']['reset'] for x in g.values()), 'roots': 1, 'common_actuators': 4}
            audit.require(index['counts'] == expected_counts and selected['original_generation_counts'] == expected_counts, 'Exact physical sparse counts, not818 execution')
            own, actions = {}, {}
            for key in reversed(tuple(g)):
                geom, source, saved = g[key], source_nodes[key], saved_nodes[key]
                summary = source['summary']; identity = summary['identity']
                audit.require(identity not in all_ids and identity in hard and identity in vals, 'Unique observed full-history owner')
                all_ids.add(identity)
                audit.require(identical(saved['summary'], plain(summary)) and identical(saved['children'], plain(source['children'])) and identical(saved['generation_node_ack'], source['receipt']), 'All extracted summary/child/ACK words equal originals')
                audit.require(summary['endpoint'] == endpoint and summary['row'] == row and summary['W_sha256'] == index['W_sha256'] == u['W_sha256'] and summary['origin_root_identity'] == index['root_identity'] and summary['origin_parent_identity'] == index['origin_parent_identity'], 'Complete W/row/root identity')
                for field in ('key', 'history', 'remaining_flows', 'remaining_resets', 'cash', 'entry_paid', 'physical_ticks'):
                    audit.require(identical(summary[field], geom[field]), 'Original cash/history/fuel geometry ' + field)
                audit.require(identical(source['children'], geom['children']) and summary['predecessor'] == (None if key == 'root' else source_nodes[geom['parent_key']]['summary']['identity']), 'Original children and predecessor')
                originals.acknowledgement(source['receipt'], 'jw.current_node', index_seq)
                hs, h = hard[identity]; vs, v = vals[identity]
                qualities = h['hard']['per_modality']; quality = h['hard']['joint']
                audit.require(h['endpoint'] == endpoint and h['row'] == row and h['key'] == v['key'] == key and type(qualities) is tuple and len(qualities) == 4 and all(type(x) is F and 0 <= x <= 1 for x in qualities) and type(quality) is F and quality == (sum(qualities, F(0))/4 + min(qualities))/2 and h['hard']['quality_is_exact_rational'] is True and h['hard']['soft_gradient_claimed'] is False, 'Four original hard returns and exact joint aggregation')
                audit.require(saved['hard_sequence'] == hs and saved['value_sequence'] == vs and number(saved['hard_joint']) == quality and [number(x) for x in saved['hard_modalities']] == list(qualities) and saved['target_value_digest'] == h['target_value_digest'] and saved['target_law_identity'] == h['target_law_identity'], 'Hard values and target identities from original source')
                originals.acknowledgement(v['hard_receipt'], 'jw.bound_hard_return', vs)
                audit.require(originals.acknowledgement(v['hard_receipt']) == hs and v['schema'] == 'ndu.joint.finite-own-policy.value.v1' and identical(v['legal'], geom['legal']) and tuple(v['tie_order']) == ORDER and v['action_restriction'] == RESTRICTION and v['optimizes_continuous_portfolio'] is False and v['true_argmax_from_overlapping_intervals'] is False and tuple(number(x) for x in v['portfolio']) == (F(1, 4),)*4, 'Original own-policy ABI')
                children = geom['children']; ck = children['flow'] + ([] if children['reset'] is None else [children['reset']])
                audit.require(set(v['child_value_receipts']) == set(ck), 'Every own-child value ACK')
                for child in ck:
                    audit.require(originals.acknowledgement(v['child_value_receipts'][child], 'jw.complete_node_value', vs) == own[child][0], 'Own continuation, never a substituted optimum')
                qs = {'stop': dyadic72((quality-f['emit'], quality-f['emit']))}; p = None
                audit.require(set(v['risk']) == ({'flow'} if geom['legal']['flow'] else set()), 'Complete original risk branch set')
                if geom['legal']['flow']:
                    risk = v['risk']['flow']; p = [number(x) for x in risk['lower_evaluation']['p']]
                    lo, hi = parent_enclosure(risk, p, [interval(own[c][1]['value']) for c in children['flow']], F(1, 4), F(1, 2), audit)
                    entry = F(0) if geom['entry_paid'] else P
                    qs['flow'] = dyadic72(((lo-f['flow'])*F(4, 5)-entry, (hi-f['flow'])*F(4, 5)-entry))
                    originals.acknowledgement(v['joint_law_receipt'], 'jw.complete_current_signals', vs)
                else:
                    audit.require(v['joint_law_receipt'] is None, 'No inferred law for omitted flow')
                if geom['legal']['reset']:
                    lo, hi = interval(own[children['reset']][1]['value'])
                    qs['reset'] = dyadic72((lo-P, hi-P))
                audit.require({a: interval(x) for a, x in v['Q'].items()} == qs and identical(saved['source_Q'], v['Q']), 'All paid own Q intervals')
                action = max((a for a in ORDER if geom['legal'][a]), key=lambda a: qs[a][0])
                decision = P if geom['remaining_flows'] else F(0)
                raw_value = dyadic72((qs[action][0]-decision, qs[action][1]-decision))
                audit.require(v['action'] == saved['action'] == action and number(v['decision']) == decision and interval(v['unclipped']) == raw_value and tuple(number(x) for x in v['proved_box']) == BOX and interval(v['value']) == clipped(raw_value, BOX), 'Lower-greedy policy/tie/decision/box sequence')
                audit.require(identical(saved['source_own_value'], v['value']) and interval(saved['cash_own_value']) == clipped(interval(v['value']), (-geom['cash'], F(1))) and (None if p is None else [number(x) for x in saved['known_flow_p']]) == p and identical(saved['known_flow_law_ack'], v['joint_law_receipt']), 'Original own value/cash/law preserved')
                if p is None:
                    audit.require(saved['known_flow_p'] is None, 'No fabricated known-flow probability vector')
                own[key] = vs, v; actions[key] = action
            rseq, rv = rows[row]
            audit.require(rv['schema'] == 'ndu.joint.row-value.v1' and rv['endpoint'] == endpoint and rv['row'] == row and rv['W_sha256'] == u['W_sha256'] and rv['root_identity'] == index['root_identity'] and rv['root_node_identity'] == source_nodes['root']['summary']['identity'] and originals.acknowledgement(rv['root_value_receipt'], 'jw.complete_node_value', rseq) == own['root'][0] and number(rv['common_prefix_cost']) == f['root'] and rv['all_nodes'] == len(g) and rv['conditional_policy'] == actions and rv['hard_table_frozen_for_reverse'] is True and rv['max_lower_policy_not_certified_true_argmax'] is True, 'Original complete row owner/policy/fee')
            lo, hi = interval(own['root'][1]['value']); raw = dyadic72((lo-f['root'], hi-f['root']))
            audit.require(interval(rv['unclipped']) == raw and interval(rv['value']) == clipped(raw, BOX) and identical(selected['row_value'], plain(rv)) and identical(u['row_values'][row], rv) and originals.acknowledgement(u['row_value_receipts'][row], 'jw.complete_row_value', u_seq) == rseq, 'Original row risk input and root fee')
            total_nodes += len(g)
        audit.require(all_ids == set(hard) == set(vals), 'All hard/value records consumed without cross-row reuse')
        p = [number(x) for x in n['nu']]
        audit.require(len(p) == 2 and sum(p, F(0)) == 1 and all(F(3, 8) <= x <= F(5, 8) for x in p), 'Original two-reference law domain')
        value = parent_enclosure(u['risk'], p, [interval(row['value']) for row in u['row_values']], F(1, 2), F(1, 4), audit)
        audit.require(interval(u['U']) == value, 'Original own initial U equals its enclosure')
    audit.require(total_nodes <= 498, 'Only original selected sparse observations')
    audit_selected_report(originals, selected_report, audit)
    return {'original_joins_passed': True, 'selected_graphs': len(originals.selected), 'sparse_nodes': total_nodes,
            'selected_entry_and_CAS_pins_independently_checked': True,
            'parent_typed_validation_summary_counts_recomputed_here': False, 'new_target_or_model_calls': 0}
