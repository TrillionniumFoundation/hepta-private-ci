"""One complete graph for four policy classes; all output shares enter physics."""
import hashlib
import gc_contract as G
import gc_forward
import gc_budget
import h2_raw
import modal_execution as execution
from ds_recording import Recorder, cost
from jw_generate import Row as ParentRow
import ds_ledger
import ds_contract as C
import ds_current as current
import ds_budget as budget
import ds_transition as transition


def generate(base, owner, kernel, embedding, packet, price_policy, *, row, W_bytes,
             retain, gate, set_phase, writer):
    C.need(type(row) is int and row in (0, 1), 'Two fixed input rows')
    C.need(type(W_bytes) is bytes and len(W_bytes) == 1572864, 'Complete shared fixed W words')
    W_sha = hashlib.sha256(W_bytes).hexdigest()
    result = ParentRow(base, owner, kernel, packet, 'current', row, W_sha, retain, gate)
    result.keep_live = False
    set_phase(C.row_phase('current', row, 'generate'), packet.identity)
    rec = Recorder(budget.recorder_limits(), lambda e: retain(e['label'], e['value']),
                   max_calls=C.MAX_RECORD_CALLS_PER_ROW)
    result.recorder = rec
    action_contexts = 0
    try:
        gate()
        old_fees, fee_record = gc_budget.fees(packet, price_policy)
        result.fees = budget.fees(old_fees)
        G.keep(retain, 'ds.original_and_new_fee_contract', {'old': fee_record, 'new': result.fees,
               'selected_policy_tariff_not_total_offline_execution_cost': True,
               'zero_share_does_not_disable_a_modal_actuator': True})
        root = execution.prepare_root(base, owner, embedding, packet, recorder=rec)
        result.root = root
        common = execution.common_static(base, owner, packet, root, recorder=rec)
        result.common = common
        raw = rec.call('ds.common_raw', cost(), h2_raw.root_from_actual, base, owner, packet, common)
        initial = rec.call('ds.common_parent', cost(), gc_forward.root_parent, base, owner, packet, common, raw)
        result.origin_parent = initial
        origin = current.make(endpoint='current', row=row, W_sha256=W_sha, key='root', origin_root=root,
            origin_parent=initial, predecessor=None, history=(), remaining_flows=2, remaining_resets=1,
            cash=C.CASH_CAP - result.fees['root'], entry_paid=False, physical=root.state, parent=initial,
            last_transition={'kind': 'one_actual_root_and_common_four', 'root_identity': root.identity,
                             'common_identity': common['frame'].identity})

        def visit(node):
            nonlocal action_contexts
            gate()
            current.validate(base, owner, packet, node, root)
            key = node['key']
            C.need(key not in result.nodes and len(result.nodes) < C.MAX_ROW_NODES,
                   'Unique exposure/history node inside complete finite graph')
            result.nodes[key] = node
            result.refs[key] = G.keep(retain, 'ds.current_node', node)
            legal = budget.legal(node, result.fees)
            children = {'flows': {}, 'reset': None}
            if legal['shares']:
                C.need(len(result.signals) < C.MAX_SIGNAL_PARENTS, 'Five actual signal parents, no cross-parent reuse')
                sig, signal_receipt = transition.signals(base, kernel, root, node, rec, retain)
                result.signals[key] = {'value': sig, 'receipt': signal_receipt, 'consumed': False}
                flow_budget = budget.successor(node, 'flow', result.fees)
                for share_id in legal['shares']:
                    action_contexts += 1
                    C.need(action_contexts <= C.MAX_FLOW_ACTIONS, 'Thirteen registered flow/exposure contexts')
                    ids = []
                    for atom, signs in enumerate(C.ATOMS):
                        gate()
                        history = node['history'] + (('flow', share_id, atom, signs),)
                        physics, physics_receipt = transition.physics(base, owner, root, node, sig, atom,
                                                                     share_id, rec, retain)
                        next_parent, edge = transition.active_child(base, owner, packet, node, physics,
                            flow_budget, history, retain, False, result.handles)
                        child_key = key + '/' + share_id + '/f' + str(atom)
                        child = current.make(endpoint='current', row=row, W_sha256=W_sha, key=child_key,
                            origin_root=root, origin_parent=initial, predecessor=node['identity'], history=history,
                            remaining_flows=flow_budget['remaining_flows'], remaining_resets=flow_budget['remaining_resets'],
                            cash=flow_budget['cash'], entry_paid=flow_budget['entry_paid'], physical=physics['state'],
                            parent=next_parent, last_transition={'kind': 'flow', 'parent_key': key,
                                'share_id': share_id, 'portfolio': C.share(share_id), 'atom': atom,
                                'physical_identity': physics['identity'], 'physics_receipt': physics_receipt,
                                'flow_identity': edge['flow']['identity'], 'flow_receipt': edge['forward_receipt']})
                        edge.update(parent_key=key, child_key=child_key, atom=atom, share_id=share_id, budget=flow_budget)
                        result.edges[child_key] = edge
                        ids.append(child_key)
                        visit(child)
                    children['flows'][share_id] = tuple(ids)
            if legal['reset']:
                reset_budget = budget.successor(node, 'reset', result.fees)
                history = node['history'] + (('reset',),)
                state, parent, reset_receipt = transition.reset(base, owner, packet, root, node, history, rec, retain)
                child_key = key + '/r'
                child = current.make(endpoint='current', row=row, W_sha256=W_sha, key=child_key,
                    origin_root=root, origin_parent=initial, predecessor=node['identity'], history=history,
                    remaining_flows=reset_budget['remaining_flows'], remaining_resets=reset_budget['remaining_resets'],
                    cash=reset_budget['cash'], entry_paid=reset_budget['entry_paid'], physical=state, parent=parent,
                    last_transition={'kind': 'reset', 'parent_key': key, 'reset_receipt': reset_receipt,
                        'origin_root_identity': root.identity, 'raw_output_source': node['parent']['identity']})
                result.edges[child_key] = {'kind': 'reset', 'parent_key': key, 'child_key': child_key,
                                          'budget': reset_budget, 'receipt': reset_receipt}
                children['reset'] = child_key
                visit(child)
            node['children'] = children
            all_children = tuple(k for ids in children['flows'].values() for k in ids)
            if children['reset'] is not None:
                all_children += (children['reset'],)
            G.keep(retain, 'ds.complete_node_children', {'node_identity': node['identity'], 'key': key,
                'children': children, 'legal': legal,
                'child_identities': tuple(result.nodes[k]['identity'] for k in all_children)})

        visit(origin)
        C.need(len(result.nodes) <= 211 and len(result.signals) <= 5 and len(result.handles) <= 208,
               'Complete registered per-request graph bounds')
        primitive_ledger = ds_ledger.keep(retain, writer, 'ds.complete_row_primitive_ledger', rec.record(),
                                          'DYNAMIC_PRIMITIVES.current.row%d.json' % row)
        index = {'schema': 'ndu.dynamic-share.complete-target-free-row.v1', 'endpoint': 'current', 'row': row,
            'W_sha256': W_sha, 'packet_identity': packet.identity, 'base_identity': base.identity,
            'owner_identity': owner.identity, 'kernel_source_id': kernel.source_id,
            'root_identity': root.identity, 'origin_parent_identity': initial['identity'],
            'nodes': tuple({'summary': current.summary(n), 'receipt': result.refs[k], 'children': n['children']}
                           for k, n in result.nodes.items()),
            'counts': {'nodes': len(result.nodes), 'signal_parents': len(result.signals),
                       'flow_action_contexts': action_contexts, 'physical_branches': len(result.handles),
                       'q_steps': 16 * len(result.handles), 'active_candidates': 4 * len(result.handles),
                       'resets': sum(e.get('kind') == 'reset' for e in result.edges.values()),
                       'roots': 1, 'common_actuators': 4},
            'primitive_ledger': primitive_ledger, 'targets_used': False, 'sampling_calls': 0,
            'share_ids': C.SHARE_IDS, 'shares': C.SHARES, 'warmup_share': 'U',
            'continuous_portfolio_optimum': False, 'action_restriction': C.ACTION_RESTRICTION,
            'second_layer_atoms': C.SECOND_LAYER_ATOMS, 'full_unrestricted_2flow_1reset_claim': False,
            'joint_reverse_executed': False, 'weights_updated': False}
        result.generation_index = index
        result.index_receipt = G.keep(retain, 'ds.complete_generation_row_index', index)
        return result
    except BaseException as primary:
        failed_ledger = None
        try:
            failed_ledger = ds_ledger.keep(retain, writer, 'ds.failed_row_primitive_ledger', rec.record(),
                                           'DYNAMIC_FAILED_PRIMITIVES.current.row%d.json' % row)
        except BaseException as later:
            primary.add_note('Complete primitive ledger preservation failed: ' + repr(later))
        G.failure(retain, 'ds.generation_failed_prefix', primary, {
            'row': row, 'completed_node_keys': tuple(result.nodes), 'node_receipts': dict(result.refs),
            'registered_handles': len(result.handles), 'primitive_ledger': failed_ledger,
            'primitive_calls_attempted': len(rec.rows), 'targets_used': False})
        try:
            result.close()
        except BaseException as secondary:
            primary.add_note('Owned context cleanup failed: ' + repr(secondary))
        raise
