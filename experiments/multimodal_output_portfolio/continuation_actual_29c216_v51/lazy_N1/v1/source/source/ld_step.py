"""Only the sampled conditional branch is computed, from the real root state.

This is a new N1 caller of the original numeric operators, not a cached N2
GraphTape. Its output has no Agentd commit authority and no reverse handle.
"""
import struct
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_media as media
import modal_execution as execution
import visible_modal_critic as critic
import modal_actuators as act
import h2_raw
import qvi_batch as q
import gc_forward as forward
import gc_budget as budget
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
import ld_budget as work
from ld_io import need, sha


def context(packet, node_identity, owner_identity, source_sha, observation_identity):
    return {'packet_identity': packet.identity, 'node_identity': sha(node_identity),
            'owner_identity': sha(owner_identity), 'source_manifest_sha256': sha(source_sha),
            'observation_identity': sha(observation_identity)}


def select(law, role, entropy, retain, guard):
    guard()
    if entropy['kind'] == 'os_urandom':
        # The inherited request -> os.urandom(16) -> retained original word ->
        # draw path does not certify physical uniformity or independence.
        value = draw_system(law, retain=retain)
    else:
        word = entropy[role + '_u128be']
        need(type(word) is str and len(word) == 32 and word == bytes.fromhex(word).hex(),
             'One exact caller-supplied 128-bit big-endian word')
        value = draw(law, bytes.fromhex(word), retain=retain)
    guard()
    return value


def physics_after_event(base, owner, root, parent, mode, sign, actor, signal, recorder):
    """Exact original physical_child suffix, after the one real law/draw.

    The original actor/kernel prefix was already evaluated on this parent.
    No other sign is generated and the original validation remains in force.
    """
    need(type(mode) is int and mode in range(4) and type(sign) is int and sign in (-1, 1),
         'One exact selected mode and sign')
    driven = recorder.call('lazy.drive', cost(scalar_multiply=5, scalar_add=10, tanh=5),
                           execution._drive, root.encoded, owner.drive_raw, mode, sign)
    state = root.state.copy(); steps = []
    for tick in range(16):
        step = recorder.call('lazy.q_step.%d' % tick, cost(q_step=1), q.step,
                             base.body, state, driven['driven'])
        steps.append(step); state = step.state; state.validate()
    trace = recorder.call('lazy.full_rollout', cost(), q.Rollout,
                          owned(base.body), owned(np.broadcast_to(driven['driven'], (16, 1, 5))),
                          root.state.copy(), steps)
    cache = execution._compose_state(base, state, recorder)
    result = {'parent_identity': parent['identity'], 'mode': mode, 'sign': sign,
              'actor': actor, 'signal': signal, 'driven': driven,
              'state': state, 'trace': trace, 'cache': cache}
    result['identity'] = forward._physics_id(result)
    receipt = recorder.snapshot('lazy.complete_selected_physics', result)
    forward.validate_physics(base, owner, root, parent, result)
    return result, receipt


def output_identity(base, owner, kernel, control, packet, parent, physics, flow, state, raws, outputs):
    meta = (C.PROFILE, base.identity, owner.identity, kernel.source_id, control.identity,
            packet.identity, parent['identity'], None if physics is None else physics['identity'],
            None if flow is None else flow['identity'])
    arrays = tuple(zip(('boundary', 'active', 'age', 'escape'), state.arrays()))
    arrays += tuple(('raw_' + str(i), a) for i, a in enumerate(raws))
    arrays += tuple(('output_' + str(i), a) for i, a in enumerate(outputs))
    return seal(C.PROFILE + ':selected-output:' + repr(meta), arrays)


def run_once(base, owner, kernel, control, packet, embedding, encoder_origin,
             price_policy, entropy, source_sha, *, retain, sampler_retain, guard):
    """One fresh numeric prefix and at most one selected actual child.

    Caller exclusively owns these immutable owners and complete retainers for
    the duration. This function never installs an owner, commits a state,
    opens a target, evaluates a reward, or falls back to a saved branch.
    """
    guard(); base.validate(); owner.validate(); control.validate(); media.validate_packet(packet)
    need(type(kernel) is FrozenInnovationKernel, 'Original frozen internal-innovation kernel')
    kernel.check()
    need(owner.base_identity == base.identity and control.base_identity == base.identity
         and control.actuator_identity == owner.identity, 'Exact shared current owners')
    need(tuple(len(act.selected_positions(packet, m, 0)) for m in range(4)) == active.SELECTED_COUNTS,
         'Original selected support geometry, including four input-visible text slots')
    need(type(entropy) is dict and entropy.get('kind') in ('fixed_caller_words', 'os_urandom'),
         'Explicit fixed-word or operating-system entropy source')
    required = {'kind', 'action_u128be', 'event_u128be', 'text_u128be'} if entropy['kind'] == 'fixed_caller_words' else {'kind'}
    need(set(entropy) == required, 'No unobserved RNG seed or target-dependent selection input')
    if entropy['kind'] == 'fixed_caller_words':
        for role in ('action', 'event', 'text'):
            text = entropy[role + '_u128be']
            need(type(text) is str and len(text) == 32 and bytes.fromhex(text).hex() == text,
                 'Fixed complete words, including a possibly unconsumed event word')
    owners_before = (base.identity, owner.identity, kernel.source_id, control.identity)
    keep(retain, 'lazy.complete_admission', {'encoder_origin': encoder_origin,
        'actual_packet': packet, 'actual_embedding': embedding, 'owners': owners_before,
        'entropy': entropy, 'scope': C.SCOPE, 'source_manifest_sha256': source_sha})
    rec = Recorder(work.core_limits(), lambda e: retain(e['label'], e['value']), max_calls=64)
    local = None; physics = flow = parent = root = action = event = plans = None
    try:
        before = dict(rec.reserved)
        root = execution.prepare_root(base, owner, embedding, packet, recorder=rec)
        common = execution.common_static(base, owner, packet, root, recorder=rec)
        view = work.visible_view(before, rec.reserved)
        raw = rec.call('lazy.common_raw_state', cost(), h2_raw.root_from_actual,
                       base, owner, packet, common)
        parent = rec.call('lazy.common_parent', cost(), forward.root_parent,
                          base, owner, packet, common, raw)
        plans = work.plans(packet, price_policy, view)
        keep(retain, 'lazy.pre_draw_budget', {'view': view, 'plans': plans,
             'actual_prefix_ledger': rec.record(), 'full_hard_table_not_required': True})
        ct = rec.call('lazy.visible_critic', cost(critic=1, scalar_multiply=115, scalar_add=115, sigmoid=5),
                      critic.forward, base, owner, control, packet, common['frame'], view)
        policy = rec.call('lazy.actor_soft_policy', cost(routing_policy=1), critic.soft_policy,
                         ct, plans['allowed'], inverse_temperature=gc.ETA)
        critic.validate_policy(policy, ct['identity'])
        logs = tuple(policy['log_policy'][i:i+1].tobytes().hex() for i in range(5))
        actor_context = context(packet, parent['identity'], control.identity, source_sha, root.identity)
        action_law = prepare_log_words('action', logs, actor_context,
            allowed=policy['allowed'], retain=sampler_retain, guard=guard)
        action = select(action_law['value']['law'], 'action', entropy, sampler_retain, guard)
        label = action['value']['label']
        need(label in ('stop', 'T', 'I', 'A', 'V'), 'Original five-action support')
        mode = None if label == 'stop' else ('T', 'I', 'A', 'V').index(label)
        keep(retain, 'lazy.chosen_action', {'original_policy': policy, 'law': action_law,
             'draw': action, 'mode': mode, 'future_branch_or_quality_observed': False})
        if mode is None:
            state, raws, outputs = parent['state'], parent['raws'], parent['outputs']
        else:
            guard()
            f = parent['composed'].head_tape.features
            actor = rec.call('lazy.kernel_features', cost(actor=1), core.actor,
                             base, f[:, :8], f[:, 8:], root.encoded, 0, False)
            signal = rec.call('lazy.event_law', cost(kernel=1), kernel.evaluate,
                              actor[0], execution.LAW_TEMPLATE[mode])
            need(signal.probability_plus.shape == (1,), 'One actual state-conditioned event law')
            p = float(signal.probability_plus[0]); qword = struct.pack('<d', 1.0 - p).hex()
            pword = struct.pack('<d', p).hex()
            event_context = context(packet, parent['identity'], kernel.source_id, source_sha, root.identity)
            event_law = prepare_event_words(qword, pword, event_context, retain=sampler_retain)
            event = select(event_law['value']['law'], 'event', entropy, sampler_retain, guard)
            sign = -1 if event['value']['label'] == 'minus' else 1
            need(event['value']['label'] in ('minus', 'plus'), 'Actual two-event support')
            keep(retain, 'lazy.chosen_event', {'mode': mode, 'actor': actor, 'signal': signal,
                'law': event_law, 'draw': event, 'sign': sign, 'unselected_sign_evaluated': False})
            physics, physics_ack = physics_after_event(base, owner, root, parent, mode, sign, actor, signal, rec)
            carrier = call(retain, 'lazy.carried_parent', forward.carried_parent,
                           base, owner, packet, parent, physics)
            local = ActiveStep(base, packet, retain=retain)
            sparse = tuple(gc.GAINS[m] if m == mode else None for m in range(4))
            flow = local.forward(owner, carrier, 1 << mode, sparse, gc.DURATION,
                budget.local_active_work(mode, False), keep_live=False,
                **budget.active_cash(plans['fees'], mode))
            need(flow['output']['state'] is carrier['state'] and flow['mask'] == 1 << mode,
                 'Full actual selected physical state is carried into the selected flow')
            forward._state_same(flow['output']['state'], physics['state'], 'Actual selected full state words')
            state, raws, outputs = flow['output']['state'], flow['output']['raws'], flow['output']['outputs']
            keep(retain, 'lazy.selected_branch_complete', {'physics_ack': physics_ack,
                 'carrier': carrier, 'flow_receipt': local.last_forward_receipt, 'flow': flow})
        guard()
        node_id = output_identity(base, owner, kernel, control, packet, parent, physics, flow, state, raws, outputs)
        chosen = {'identity': node_id, 'parent_identity': parent['identity'], 'state': state,
            'raws': raws, 'outputs': outputs, 'mode': mode, 'action': action, 'event': event,
            'physical_identity': None if physics is None else physics['identity'],
            'flow_identity': None if flow is None else flow['identity'],
            'state_dimensions': (8, 320, 64, 8),
            'time': {'physical_ticks': 0 if mode is None else 16,
                     'flow_duration': None if mode is None else gc.DURATION,
                     'C0_reference_h_used_in_this_execution': False,
                     'physical_time_noise_process_claimed': False}}
        chosen_ack = keep(retain, 'lazy.complete_selected_transition', chosen)
        # Preserve the existing retained-route first-visible ASCII94 endpoint,
        # but prepare its law only after computing this one new selected node.
        # This is an output adapter; it does not overwrite raw or hidden state.
        positions = act.selected_positions(packet, 0, 0)
        need(type(positions) is tuple and len(positions) == 4
             and positions == tuple(sorted(set(positions))), 'Original four input-visible text positions')
        position = positions[0]
        text_words = tuple(outputs[0][position:position+1, c:c+1].tobytes().hex() for c in range(33, 127))
        text_law = prepare_log_words('ascii94', text_words,
            context(packet, node_id, owner.identity, source_sha, root.identity),
            retain=sampler_retain, guard=guard)
        text_draw = select(text_law['value']['law'], 'text', entropy, sampler_retain, guard)
        character = text_draw['value']['label']
        need(type(character) is int and 33 <= character <= 126, 'Complete selected ASCII94 support')
        text = np.array(outputs[0], dtype='<f8', order='C', copy=True)
        text[position, 33:127] = 0.; text[position, character] = 1.
        codec_outputs = (owned(text), *outputs[1:])
        force_ack = keep(retain, 'lazy.sampled_text_codec_adapter', {
            'selected_transition_ack': chosen_ack, 'selected_node_identity': node_id,
            'position': position, 'character': character, 'full_support': tuple(range(33, 127)),
            'original_outputs': outputs, 'codec_outputs': codec_outputs,
            'law': text_law, 'draw': text_draw, 'raw_and_physical_state_not_modified': True,
            'other_text_positions_use_original_codec': True,
            'additional_copy_words': 64 * 257, 'additional_zero_assignments': 94,
            'additional_one_assignments': 1, 'adapter_work_not_in_old_core_tariff_calibration': True})
        codec = Recorder(finish(), lambda e: retain(e['label'], e['value']), max_calls=13)
        with codec_hooks(codec):
            emitted = codec.call('lazy.selected_compose', cost(compose=1), media.compose, packet, codec_outputs)
        keep(retain, 'lazy.complete_emit', {'selected_transition_ack': chosen_ack,
             'sampled_text_adapter_ack': force_ack,
             'selected_output_identity': node_id, 'actual_return': emitted})
        need(emitted['target_accesses'] == 0 and emitted['complete_heads_consumed'] == 4
             and emitted['observation_identity'] == packet.identity and len(emitted['payloads']) == 4
             and emitted['decoded'][0][0] is True and emitted['decoded'][0][1][position] == character,
             'Four complete original outputs from this actual selected state, no target access')
        bill = work.verify_completed(rec.record(), codec.record(), mode, plans, local)
        role = 'stop' if mode is None else 'paid'
        need(len(rec.rows) == C.EXACT_CORE_CALLS[role] and len(codec.rows) == C.EXACT_CODEC_CALLS,
             'Finite actually completed N1 call matrix')
        base.validate(); owner.validate(); control.validate(); kernel.check()
        need((base.identity, owner.identity, kernel.source_id, control.identity) == owners_before,
             'Complete owner currentness at local return; no hidden owner mutation')
        result = {'schema': C.PROFILE + '.return', 'passed': True, 'action_label': label,
            'selected': chosen, 'selected_transition_ack': chosen_ack, 'emitted': emitted,
            'core_ledger': rec.record(), 'codec_ledger': codec.record(), 'budget_and_tariff': bill,
            'actor_law': action_law, 'selected_text_law': text_law, 'selected_text_draw': text_draw,
            'selected_text_position': position, 'sampled_text_adapter_ack': force_ack,
            'entropy_mode': entropy['kind'],
            'fixed_words_are_randomness_evidence': False,
            'unused_event_word_was_not_drawn': mode is None and entropy['kind'] == 'fixed_caller_words',
            'fresh_foundation_forward_calls': 0, 'common_candidates': 4,
            'conditional_candidates': int(mode is not None), 'unselected_conditional_candidates': 0,
            'physical_q_steps': 0 if mode is None else 16, 'native_worker_calls': 0,
            'target_reads': 0, 'new_weight_updates': 0, 'owner_commit_performed': False,
            'local_full_state_is_not_a_new_Agentd_state_commit': True,
            'codec': 'one selected-node ASCII94 slot forced through the unchanged four-modal codec; remaining positions unchanged'}
        keep(retain, 'lazy.complete_success_return', result)
        return result
    except BaseException as primary:
        try:
            keep(retain, 'lazy.failure_prefix', {'error': {'type': type(primary).__name__, 'message': str(primary)},
                'core_ledger': rec.record(), 'selected_action': action, 'selected_event': event,
                'physics_returned': physics is not None, 'flow_returned': flow is not None,
                'active_events': () if local is None else tuple(local.events),
                'budget_plan_is_reservation_not_inferred_completed_spend': plans,
                'fallback_or_unselected_branch_dispatch': False, 'owner_commit_performed': False})
        except BaseException as secondary:
            primary.add_note('Complete lazy failure preservation failed: ' + repr(secondary))
        raise
    finally:
        if local is not None:
            # keep_live=False: no reverse capability is issued; release remains
            # an explicit finalizer even when the call failed before its return.
            local.release()
