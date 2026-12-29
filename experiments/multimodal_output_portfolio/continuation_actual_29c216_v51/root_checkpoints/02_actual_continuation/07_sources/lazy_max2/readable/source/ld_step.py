"""At most two real paid continuations, no full hard table or replay fallback."""
import struct
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_media as media
import modal_execution as execution
import visible_modal_critic as critic
import modal_actuators as act
import h2_raw
import gc_forward as original_forward
import gc_budget as original_budget
import gc_contract as gc
import am_contract as active
from am_step import ActiveStep
from natural400_kernel import FrozenInnovationKernel
from natural400_common import owned, seal
from modal_recording import Recorder, cost, codec_hooks
from modal_path_budget import finish
from sampler.prepare import prepare_log_words, prepare_event_words
from sampler.law import draw, draw_system
from h2_calls import keep, call
import ld_contract as C
import ld_budget as budget
import ld_current as current
from ld_io import need, sha
from ld_identity import state_items


def context(packet, node, owner, source, root):
    return {'packet_identity': packet.identity, 'node_identity': sha(node),
        'owner_identity': sha(owner), 'source_manifest_sha256': sha(source),
        'observation_identity': sha(root)}


def entropy_contract(entropy):
    need(type(entropy) is dict and entropy.get('kind') in ('fixed_caller_words', 'os_urandom'),
         'Explicit word-source profile, never inferred from a sampled outcome')
    fields = {'kind', 'action_u128be', 'event_u128be', 'text_u128be'} if entropy['kind'] == 'fixed_caller_words' else {'kind'}
    need(set(entropy) == fields, 'Only declared two-decision/one-terminal entropy slots')
    if entropy['kind'] == 'fixed_caller_words':
        for role in ('action', 'event'):
            need(type(entropy[role + '_u128be']) is list and len(entropy[role + '_u128be']) == 2,
                 'Two explicit fixed slots, unused ones remain saved input')
        for word in (*entropy['action_u128be'], *entropy['event_u128be'], entropy['text_u128be']):
            need(type(word) is str and len(word) == 32 and bytes.fromhex(word).hex() == word,
                 'Complete canonical 128-bit word; no retries or modulo')


def select(law, role, depth, entropy, rows, retain, sampler_retain, guard):
    guard(); slot = (role, depth)
    need(slot not in tuple(x['slot'] for x in rows), 'Each declared entropy slot entered at most once')
    row = {'slot': slot, 'law_identity': law['identity'], 'dispatch_intent': True,
           'entered': False, 'returned': None, 'source': entropy['kind']}
    rows.append(row)
    keep(retain, 'lazy2.entropy_slot_request', dict(row))
    row['entered'] = True
    if entropy['kind'] == 'os_urandom':
        value = draw_system(law, retain=sampler_retain)
    else:
        word = entropy['text_u128be'] if role == 'text' else entropy[role + '_u128be'][depth]
        value = draw(law, bytes.fromhex(word), retain=sampler_retain)
    row['returned'] = value['receipt']; row['word_hex'] = value['value']['random_bytes_hex']
    keep(retain, 'lazy2.entropy_slot_return', dict(row, actual_draw=value))
    guard(); return value


def run_once(base, owner, kernel, control, packet, embedding, encoder_origin,
             price_policy, entropy, source_sha, *, retain, sampler_retain, guard):
    guard(); base.validate(); owner.validate(); control.validate(); media.validate_packet(packet)
    need(type(kernel) is FrozenInnovationKernel, 'Original frozen internal-innovation kernel')
    kernel.check(); entropy_contract(entropy)
    need(owner.base_identity == base.identity and control.base_identity == base.identity
         and control.actuator_identity == owner.identity, 'Fixed shared full owners')
    need(tuple(len(act.selected_positions(packet, m, 0)) for m in range(4)) == active.SELECTED_COUNTS,
         'Original missing-mask-selected support, including four missing text slots')
    owners = (base.identity, owner.identity, kernel.source_id, control.identity)
    keep(retain, 'lazy2.complete_admission', {'encoder_origin': encoder_origin,
        'actual_packet': packet, 'actual_embedding': embedding, 'owners': owners,
        'entropy': entropy, 'scope': C.SCOPE, 'source_manifest_sha256': source_sha})
    rec = Recorder(budget.core_limits(), lambda e: retain(e['label'], e['value']), max_calls=64)
    locals_ = []; decisions = []; entropy_rows = []; root = snapshot = snapshot_ack = book = tariff = None
    current_plan = action = event = physics = flow = None
    terminal_reason = None; terminal_action = None
    try:
        before = dict(rec.reserved)
        root = execution.prepare_root(base, owner, embedding, packet, recorder=rec)
        common = execution.common_static(base, owner, packet, root, recorder=rec)
        tariff, book = budget.initial(packet, price_policy, before, rec.reserved)
        raw = rec.call('lazy2.common_raw_state', cost(), h2_raw.root_from_actual, base, owner, packet, common)
        parent = rec.call('lazy2.common_parent', cost(), original_forward.root_parent,
                          base, owner, packet, common, raw)
        snapshot = current.make_snapshot(base, owner, kernel, control, packet, root, parent, book,
            source_sha, encoder_origin['value_ticket']['ticket_sha256'])
        snapshot_ack = keep(retain, 'lazy2.complete_current_snapshot.0', snapshot)
        for depth in range(C.MAX_DECISIONS):
            action = event = physics = flow = None
            guard(); current.validate_snapshot(base, owner, kernel, control, packet, root, snapshot)
            need(snapshot['depth'] == depth and snapshot['completed_budget'] == book,
                 'This iteration consumes the complete returned predecessor, not a reinitialized root')
            current_plan = budget.plans(book, tariff, depth)
            step_row = {'depth': depth, 'predecessor_snapshot_identity': snapshot['identity'],
                'predecessor_snapshot_ack': snapshot_ack, 'completed_budget_before': book,
                'plan': current_plan, 'action': None, 'event': None,
                'physics_ack': None, 'flow_ack': None, 'successor_snapshot_ack': None}
            decisions.append(step_row)
            keep(retain, 'lazy2.decision_admission.%d' % depth,
                 {'current_snapshot': snapshot, 'snapshot_ack': snapshot_ack,
                  'plan': current_plan, 'actual_prefix_ledger': rec.record()})
            critic_return = rec.call('lazy2.current_critic.%d' % depth,
                cost(critic=1, scalar_multiply=115, scalar_add=115, sigmoid=5),
                current.current_critic, base, owner, control, packet, snapshot, current_plan['view'])
            ct = critic_return['value_tape']
            policy = rec.call('lazy2.soft_policy.%d' % depth, cost(routing_policy=1),
                critic.soft_policy, ct, current_plan['allowed'], inverse_temperature=gc.ETA)
            critic.validate_policy(policy, ct['identity'])
            book = budget.after_critic(book, tariff)
            logs = tuple(policy['log_policy'][i:i+1].tobytes().hex() if policy['allowed'][i] else None
                         for i in range(5))
            action_law = prepare_log_words('action', logs,
                context(packet, snapshot['identity'], control.identity, source_sha, root.identity),
                allowed=policy['allowed'], retain=sampler_retain, guard=guard)
            action = select(action_law['value']['law'], 'action', depth, entropy,
                            entropy_rows, retain, sampler_retain, guard)
            label = action['value']['label']
            need(label in ('stop', 'T', 'I', 'A', 'V'), 'Original complete five-action order')
            step_row['action'] = action; terminal_action = label
            step_row['critic_and_action_ack'] = keep(retain, 'lazy2.chosen_action.%d' % depth,
                {'current_snapshot_identity': snapshot['identity'], 'critic': critic_return,
                 'original_policy': policy, 'law': action_law, 'draw': action,
                 'completed_budget': book, 'future_branch_or_quality_observed': False})
            if label == 'stop':
                terminal_reason = 'stop'
                step_row['completed_budget_after'] = book
                step_row['state_advanced'] = False
                break
            mode = ('T', 'I', 'A', 'V').index(label)
            parent = snapshot['parent']; features = parent['composed'].head_tape.features
            actor = rec.call('lazy2.kernel_features.%d' % depth, cost(actor=1), core.actor,
                base, features[:, :8], features[:, 8:], root.encoded, depth, False)
            signal = rec.call('lazy2.event_law.%d' % depth, cost(kernel=1), kernel.evaluate,
                actor[0], execution.LAW_TEMPLATE[mode])
            need(signal.probability_plus.shape == (1,), 'One actual current-state event law')
            p = float(signal.probability_plus[0])
            event_law = prepare_event_words(struct.pack('<d', 1.0 - p).hex(), struct.pack('<d', p).hex(),
                context(packet, snapshot['identity'], kernel.source_id, source_sha, root.identity),
                retain=sampler_retain)
            event = select(event_law['value']['law'], 'event', depth, entropy,
                           entropy_rows, retain, sampler_retain, guard)
            need(event['value']['label'] in ('minus', 'plus'), 'Original two-event order')
            sign = -1 if event['value']['label'] == 'minus' else 1
            step_row['event'] = event
            step_row['event_ack'] = keep(retain, 'lazy2.chosen_event.%d' % depth,
                {'current_snapshot_identity': snapshot['identity'], 'mode': mode,
                 'depth': depth, 'actor': actor, 'signal': signal, 'law': event_law,
                 'draw': event, 'sign': sign, 'unselected_sign_evaluated': False})
            current.validate_snapshot(base, owner, kernel, control, packet, root, snapshot)
            physics, physics_ack = current.physics_after_event(base, owner, kernel, packet, root,
                snapshot, mode, sign, actor, signal, rec)
            step_row['physics_ack'] = physics_ack
            carrier = call(retain, 'lazy2.carried_parent.%d' % depth, current.carried_parent,
                           base, owner, packet, snapshot, physics)
            local = ActiveStep(base, packet, retain=retain); locals_.append(local)
            sparse = tuple(gc.GAINS[m] if m == mode else None for m in range(4))
            flow = local.forward(owner, carrier, 1 << mode, sparse, gc.DURATION,
                original_budget.local_active_work(mode, False), keep_live=False,
                **budget.flow_cash(book, tariff, mode))
            step_row['flow_ack'] = local.last_forward_receipt
            next_parent = call(retain, 'lazy2.adopt_selected_flow.%d' % depth, current.adopt_flow,
                               base, packet, carrier, flow, snapshot['identity'])
            book = budget.after_paid(book, tariff, mode, flow)
            successor = current.make_snapshot(base, owner, kernel, control, packet, root, next_parent,
                book, source_sha, encoder_origin['value_ticket']['ticket_sha256'], snapshot, snapshot_ack)
            current.validate_snapshot(base, owner, kernel, control, packet, root, successor)
            successor_ack = keep(retain, 'lazy2.complete_current_snapshot.%d' % (depth + 1), successor)
            step_row['successor_snapshot_identity'] = successor['identity']
            step_row['successor_snapshot_ack'] = successor_ack
            step_row['completed_budget_after'] = book; step_row['state_advanced'] = True
            keep(retain, 'lazy2.complete_continuation.%d' % depth,
                 {'decision': step_row, 'predecessor': snapshot, 'predecessor_ack': snapshot_ack,
                  'physics': physics, 'carrier': carrier, 'flow': flow,
                  'successor': successor, 'successor_ack': successor_ack})
            # No prepare_root, common_static, root raw reconstruction, codec,
            # target read or branch enumeration lies on this recurrence edge.
            snapshot, snapshot_ack = successor, successor_ack
            if depth + 1 == C.MAX_PAID:
                terminal_reason = 'horizon'
        need(terminal_reason in ('stop', 'horizon'), 'Explicit finite successful termination')
        current.validate_snapshot(base, owner, kernel, control, packet, root, snapshot)
        paid_count = len(book['paid_modes']); decision_count = book['decisions']
        parent = snapshot['parent']; outputs = parent['outputs']
        terminal_arrays = state_items(parent['state'])
        terminal_arrays += tuple(('raw_' + str(m), a) for m, a in enumerate(parent['raws']))
        terminal_arrays += tuple(('output_' + str(m), a) for m, a in enumerate(parent['outputs']))
        node_id = seal(C.PROFILE + ':terminal:' + repr((snapshot['identity'], snapshot_ack,
            terminal_reason, book, tuple((x['slot'], x['law_identity'], x.get('word_hex')) for x in entropy_rows))), terminal_arrays)
        selected = {'identity': node_id, 'snapshot': snapshot, 'snapshot_ack': snapshot_ack,
            'parent_identity': parent['identity'], 'state': parent['state'], 'cache': parent['composed'],
            'raws': parent['raws'], 'outputs': outputs, 'completed_budget': book,
            'terminal_reason': terminal_reason, 'last_action': terminal_action,
            'depth': paid_count, 'physical_ticks': 16 * paid_count,
            'flow_durations': tuple(gc.DURATION for _ in range(paid_count)),
            'state_dimensions': (8, 320, 64, 8), 'no_third_Stop_was_sampled': terminal_reason == 'horizon'}
        selected_ack = keep(retain, 'lazy2.complete_terminal_transition', selected)
        positions = act.selected_positions(packet, 0, 0)
        need(type(positions) is tuple and len(positions) == 4 and positions == tuple(sorted(set(positions))),
             'Four fixed input-mask-known missing text positions')
        position = positions[0]
        words = tuple(outputs[0][position:position+1, c:c+1].tobytes().hex() for c in range(33, 127))
        text_law = prepare_log_words('ascii94', words,
            context(packet, node_id, owner.identity, source_sha, root.identity),
            retain=sampler_retain, guard=guard)
        text_draw = select(text_law['value']['law'], 'text', None, entropy,
                           entropy_rows, retain, sampler_retain, guard)
        character = text_draw['value']['label']
        need(type(character) is int and 33 <= character <= 126, 'One final complete ASCII94 support')
        text = np.array(outputs[0], dtype='<f8', order='C', copy=True)
        text[position, 33:127] = 0.; text[position, character] = 1.
        codec_outputs = (owned(text), *outputs[1:])
        force_ack = keep(retain, 'lazy2.final_text_codec_adapter', {
            'terminal_transition_ack': selected_ack, 'terminal_identity': node_id,
            'position': position, 'character': character, 'full_support': tuple(range(33, 127)),
            'original_outputs': outputs, 'codec_outputs': codec_outputs, 'law': text_law, 'draw': text_draw,
            'raw_state_cache_and_predecessor_are_not_overwritten': True,
            'other_text_positions_use_original_codec': True, 'additional_copy_words': 64 * 257,
            'additional_zero_assignments': 94, 'additional_one_assignments': 1,
            'adapter_work_is_additional_not_old_tariff_calibration': True})
        codec = Recorder(finish(), lambda e: retain(e['label'], e['value']), max_calls=13)
        with codec_hooks(codec):
            emitted = codec.call('lazy2.final_compose', cost(compose=1), media.compose, packet, codec_outputs)
        keep(retain, 'lazy2.complete_emit', {'terminal_transition_ack': selected_ack,
            'sampled_text_adapter_ack': force_ack, 'terminal_identity': node_id, 'actual_return': emitted})
        need(emitted['target_accesses'] == 0 and emitted['complete_heads_consumed'] == 4
             and emitted['observation_identity'] == packet.identity and len(emitted['payloads']) == 4
             and emitted['decoded'][0][0] is True and emitted['decoded'][0][1][position] == character,
             'Complete original codecs preserve observed values and consume this final actual output')
        bill = budget.verify_completed(rec.record(), codec.record(), book, tariff, locals_, terminal_reason)
        path = (paid_count, decision_count)
        need(len(rec.rows) == C.EXACT_CORE_CALLS[path] and len(codec.rows) == C.EXACT_CODEC_CALLS,
             'Exact Stop/paid-Stop/paid-paid actually completed Recorder matrix')
        base.validate(); owner.validate(); control.validate(); kernel.check()
        need((base.identity, owner.identity, kernel.source_id, control.identity) == owners,
             'Owner identities remain current at local return, without external commit')
        fixed_slots = (('action', 0), ('action', 1), ('event', 0), ('event', 1), ('text', None))
        result = {'schema': C.PROFILE + '.return', 'passed': True,
            'terminal_reason': terminal_reason, 'last_action': terminal_action,
            'paid_steps': paid_count, 'action_decisions': decision_count,
            'selected': selected, 'selected_transition_ack': selected_ack,
            'decisions': tuple(decisions), 'emitted': emitted, 'core_ledger': rec.record(),
            'codec_ledger': codec.record(), 'budget_and_tariff': bill,
            'selected_text_law': text_law, 'selected_text_draw': text_draw,
            'selected_text_position': position, 'sampled_text_adapter_ack': force_ack,
            'entropy_mode': entropy['kind'], 'entropy_ledger': tuple(entropy_rows),
            'unconsumed_fixed_slots': tuple(x for x in fixed_slots if x not in tuple(r['slot'] for r in entropy_rows))
                if entropy['kind'] == 'fixed_caller_words' else (),
            'randomness_distribution_certified': False, 'common_candidates': 4,
            'conditional_candidates': paid_count, 'unselected_conditional_candidates': 0,
            'physical_q_steps': 16 * paid_count, 'root_initializations': 1,
            'common_static_invocations': 1, 'intermediate_codec_calls': 0,
            'fresh_foundation_calls_in_this_unit': 0, 'native_worker_calls': 0,
            'target_reads': 0, 'weight_updates': 0, 'owner_commit_performed': False}
        keep(retain, 'lazy2.complete_success_return', result)
        return result
    except BaseException as primary:
        try:
            keep(retain, 'lazy2.failure_prefix', {'error': {'type': type(primary).__name__, 'message': str(primary)},
                'core_ledger': rec.record(), 'current_snapshot': snapshot, 'current_snapshot_ack': snapshot_ack,
                'completed_budget': book, 'last_plan_is_not_completed_spend': current_plan,
                'decisions': tuple(decisions), 'entropy_ledger': tuple(entropy_rows),
                'selected_action': action, 'selected_event': event,
                'last_physics_returned': physics is not None, 'last_flow_returned': flow is not None,
                'active_events': tuple(tuple(local.events) for local in locals_),
                'retry_fallback_or_unselected_branch_dispatch': False, 'owner_commit_performed': False})
        except BaseException as secondary:
            primary.add_note('Complete recursive failure preservation failed: ' + repr(secondary))
        raise
    finally:
        for local in locals_:
            local.release()  # keep_live=False: no reverse/public capability was issued.
