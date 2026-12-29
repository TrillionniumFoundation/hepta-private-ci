"""Input-only draw/emit on ONE fresh, already-enumerated actual GC row.

It does not resurrect a live tape, execute C0, read targets, or refund any
unselected branch already computed by the unchanged producer. Lazy imports
need the independently admitted original GC and Full94 library environment.
"""
import struct
from . import contract as K
from .prepare import prepare_log_words, prepare_event_words
from .law import draw


def _context(row, node, actual_source_manifest):
    return {'packet_identity': row['packet'].identity, 'node_identity': node['identity'],
            'owner_identity': row['owner'].identity, 'source_manifest_sha256': K.sha(actual_source_manifest),
            'observation_identity': row['root'].input_tape.identity}


def _draw(prepared, purpose, entropy, retain):
    if not callable(entropy): raise TypeError('Explicit random-word provider')
    K.keep(retain, 'route.entropy.request', {'purpose': purpose, 'bytes': 16,
        'conditional_uniformity_is_an_external_premise': True})
    word = entropy(purpose)
    K.keep(retain, 'route.entropy.return', {'purpose': purpose,
        'bytes_hex': word.hex() if type(word) is bytes else None})
    return draw(prepared['value']['law'], word, retain=retain)


def selected_work_plan(row, action):
    """Original path tariffs and actual-work vectors remain separate."""
    import gc_budget as budget
    import modal_path_budget as old
    import modal_recording as recording
    if type(action) is not int or action not in range(5): raise ValueError('Original action index')
    view = row['index']['path_budget']; fees = row['fees']
    if action == 0:
        before_emit = old.add(view['reserved'], old.controller())
        cash = fees['static_total'][15]+fees['critic']
        clocks = row['nodes'][('stop',)]['time']
    else:
        m = action-1
        before_emit = budget.path_after(view, m)['reserved']
        cash = fees['dynamic_root']+fees['current'][m]+fees['terminal'][m]+fees['critic']
        clocks = row['nodes'][('paid', m, -1)]['time']
    finish = old.finish(); after = old.add(before_emit, finish)
    if (set(before_emit) != set(recording.KEYS) or set(view['limits']) != set(recording.KEYS)
            or any(after[k] > view['limits'][k] for k in recording.KEYS)):
        raise ValueError('Selected original path reserves the complete emit')
    return {'action': action, 'original_path_limits': dict(view['limits']),
        'original_selected_work_before_emit': dict(before_emit), 'original_emit_work': dict(finish),
        'original_selected_work_after_emit': dict(after), 'normative_path_cash': cash,
        'unchanged_three_clock_fields': clocks, 'terminal_P_already_in_original_terminal_fee': True,
        'sampler_arithmetic_and_entropy_are_additional_actual_work': True,
        'sampler_has_no_new_hardware_price_calibration': True,
        'original_row_was_already_fully_enumerated': True,
        'unselected_work_refunded': False, 'another_continuation_permitted_by_this_adapter': False}


def sample_and_emit(row, *, actual_source_manifest, entropy, sampler_retain, typed_retain,
                    codec_recorder, guard):
    """Actual rows only; caller retains ownership and releases live resources."""
    import numpy as np
    import gc_contract as C
    import gc_forward
    import visible_modal_critic as critic
    import natural400_media as media
    import ascii94_media
    from natural400_common import owned
    from modal_recording import Recorder, codec_hooks, cost
    import modal_path_budget as old_budget
    if (type(codec_recorder) is not Recorder or codec_recorder.limits != old_budget.finish()
            or codec_recorder.rows or codec_recorder.reserved != cost() or codec_recorder.failed):
        raise ValueError('Fresh one-emit original Recorder; no extra emission budget')
    gc_forward.validate_row(row)
    critic.validate_policy(row['policy'], row['critic']['identity'])
    policy = row['policy']; root_node = row['nodes'][('stop',)]
    plans = {a: selected_work_plan(row, a) for a in range(5) if policy['allowed'][a]}
    C.keep(typed_retain, 'sampler.pre_draw_feasible_original_path_plans', plans)
    C.keep(typed_retain, 'sampler.actual_row_inputs', {
        'row_identity': row['identity'], 'index_receipt': row['index_receipt'],
        'actual_policy_return': policy, 'actual_offline_generation_record': row['record'],
        'caller_keeps_all_live_resource_ownership': True, 'targets_read_here': False})
    logs = tuple(policy['log_policy'][i:i+1].tobytes().hex() if allowed else None
                 for i, allowed in enumerate(policy['allowed']))
    action_law = prepare_log_words('action', logs, _context(row, root_node, actual_source_manifest),
        allowed=policy['allowed'], retain=sampler_retain, guard=guard)
    adraw = _draw(action_law, 'action', entropy, sampler_retain)
    action = K.ACTIONS.index(adraw['value']['label'])
    event_law = edraw = None
    if action == 0:
        key = ('stop',)
    else:
        m = action-1
        minus, plus = (row['branches'][('paid', m, s)]['physics'] for s in (-1, 1))
        C.same(minus['signal'].probability_plus, plus['signal'].probability_plus, 'Same actual event law')
        C.same(minus['actor'][0], plus['actor'][0], 'Same parent-visible event features')
        p = float(minus['signal'].probability_plus[0])
        # Same explicit RN64 subtraction as the original native callsite;
        # not represented as an old native return this sampler did not obtain.
        q_le, p_le = struct.pack('<d', 1.0-p).hex(), struct.pack('<d', p).hex()
        C.keep(typed_retain, 'sampler.actual_event_inputs', {'row_identity': row['identity'],
            'kernel_source': minus['signal'].owner.source_id, 'actual_signal': minus['signal'],
            'q_is_new_same_expression_derivation': True, 'q_f64_le': q_le, 'p_f64_le': p_le})
        event_law = prepare_event_words(q_le, p_le, _context(row, root_node, actual_source_manifest),
                                        retain=sampler_retain)
        edraw = _draw(event_law, 'event', entropy, sampler_retain)
        key = ('paid', m, -1 if edraw['value']['label'] == 'minus' else 1)
    node = row['nodes'][key]
    support = ascii94_media.freeze_support(row['packet'], node, retain=typed_retain)
    pos = support['position']
    words = tuple(node['outputs'][0][pos:pos+1, c:c+1].tobytes().hex() for c in K.ASCII)
    text_law = prepare_log_words('ascii94', words, _context(row, node, actual_source_manifest),
                                retain=sampler_retain, guard=guard)
    tdraw = _draw(text_law, 'terminal_ascii', entropy, sampler_retain)
    character = tdraw['value']['label']
    text = np.array(node['outputs'][0], dtype='<f8', order='C', copy=True)
    text[pos, 33:127] = 0.0; text[pos, character] = 1.0
    outputs = (owned(text), *node['outputs'][1:])
    plan = plans[action]
    C.keep(typed_retain, 'sampler.original_selected_path_plan', plan)
    with codec_hooks(codec_recorder):
        emitted = codec_recorder.call('sampler.actual_selected_compose', cost(compose=1),
                                       media.compose, row['packet'], outputs)
    receipt = C.keep(typed_retain, 'sampler.actual_selected_compose.return', {
        'row_identity': row['identity'], 'node_identity': node['identity'], 'key': key,
        'support': support, 'selected_outputs': outputs, 'actual_emitted': emitted,
        'action_draw': adraw, 'event_draw': edraw, 'text_draw': tdraw,
        'sampler_law_identities': [action_law['value']['law']['identity'],
            None if event_law is None else event_law['value']['law']['identity'],
            text_law['value']['law']['identity']], 'original_path_plan': plan,
        'actual_new_compose_calls': 1, 'actual_new_payloads': 4,
        'actual_random_bytes': 32 if action == 0 else 48,
        'actual_new_C0_or_target_calls': 0, 'offline_enumeration_already_paid': True,
        'lazy_online_generation_implemented': False, 'new_Bayesian_observation_claimed': False})
    C.keep(typed_retain, 'sampler.complete_new_codec_ledger', codec_recorder.record())
    if (codec_recorder.failed or len(codec_recorder.rows) != 13
            or codec_recorder.reserved != old_budget.finish()
            or codec_recorder.returned_work != old_budget.finish()):
        raise ValueError('Exactly one compose, four serialize/decode/visible returns')
    if (emitted['target_accesses'] != 0 or emitted['observation_identity'] != row['packet'].identity
            or emitted['complete_heads_consumed'] != 4 or len(emitted['payloads']) != 4
            or emitted['decoded'][0][0] is not True or emitted['decoded'][0][1][pos] != character):
        raise ValueError('After retention: original target-free selected-byte codec contract')
    return {'emitted': emitted, 'receipt': receipt, 'key': key, 'character': character,
            'path_plan': plan, 'policy_source': action_law, 'event_source': event_law,
            'text_source': text_law, 'owns_or_releases_live_row': False}
