"""Current-parent value entry, explicit clocks and real recurrent physics.

No modal.Frame is manufactured. The value-tape arithmetic/ABI is the original
visible critic formula, now explicitly applied to the current gain_parent.
Original q.step/composed/ActiveStep functions are used without modification.
"""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import natural400_learned_composed as composed
import natural400_media as media
import modal_execution as execution
import visible_modal_critic as critic
import gain_parent as parents
import gain_contract as gain
from natural400_common import owned, checked, seal
from modal_recording import cost
import ld_contract as C
from ld_io import need
from ld_identity import state_items


def snapshot_id(snapshot):
    parent = snapshot['parent']
    meta = (C.PROFILE, parent['identity'], snapshot['depth'], snapshot['path'],
        snapshot['predecessor_identity'], snapshot['predecessor_ack'],
        snapshot['root_identity'], snapshot['owners'], snapshot['packet_identity'],
        snapshot['encoder_ticket_sha256'], snapshot['source_manifest_sha256'],
        snapshot['completed_budget'])
    return seal(C.PROFILE + ':current-snapshot:' + repr(meta), (('encoded', snapshot['encoded']),))


def make_snapshot(base, owner, kernel, control, packet, root, parent, book, source_sha,
                  encoder_ticket_sha, previous=None, previous_ack=None):
    parents.validate(base, packet, parent)
    state_items(parent['state'])
    depth = len(book['paid_modes'])
    need(type(depth) is int and 0 <= depth <= C.MAX_PAID, 'Bounded actual continuation depth')
    if previous is None:
        need(depth == 0 and previous_ack is None and parent['origin_path'] == (), 'Initial snapshot once')
    else:
        need(depth == previous['depth'] + 1 and type(previous_ack) is dict
             and previous_ack.get('durable') is True
             and type(previous_ack.get('sequence')) is int and previous_ack['sequence'] > 0,
             'Real predecessor snapshot ACK before making a successor')
        need(parent['origin_path'][:-1] == previous['path']
             and tuple(m for m, _ in parent['origin_path']) == book['paid_modes'],
             'The one selected successor extends this exact predecessor path and paid modes')
    result = {'parent': parent, 'depth': depth, 'path': parent['origin_path'],
        'predecessor_identity': None if previous is None else previous['identity'],
        'predecessor_ack': previous_ack, 'root_identity': root.identity,
        'owners': (base.identity, owner.identity, kernel.source_id, control.identity),
        'packet_identity': packet.identity, 'encoded': root.encoded,
        'encoder_ticket_sha256': encoder_ticket_sha, 'source_manifest_sha256': source_sha,
        'completed_budget': book, 'external_owner_commit': False}
    result['identity'] = snapshot_id(result)
    return result


def validate_snapshot(base, owner, kernel, control, packet, root, snapshot):
    parents.validate(base, packet, snapshot['parent'])
    base.validate(); owner.validate(); control.validate(); kernel.check()
    need(snapshot['identity'] == snapshot_id(snapshot)
         and snapshot['packet_identity'] == packet.identity
         and snapshot['root_identity'] == root.identity
         and snapshot['owners'] == (base.identity, owner.identity, kernel.source_id, control.identity)
         and snapshot['path'] == snapshot['parent']['origin_path']
         and len(snapshot['path']) == snapshot['depth'] == len(snapshot['completed_budget']['paid_modes'])
         and tuple(m for m, _ in snapshot['path']) == snapshot['completed_budget']['paid_modes']
         and snapshot['external_owner_commit'] is False,
         'Complete current parent, path, predecessor and fixed-owner snapshot identity')
    parents.same(snapshot['encoded'], root.encoded, 'Fixed original encoded input across continuation')
    return snapshot


def current_critic(base, owner, control, packet, snapshot, view):
    """New typed entry for the same 22-feature finite value approximation.

    `frame_identity` in the inherited value-tape ABI is the current snapshot
    identity, explicitly not a claim that execution.Frame was returned.
    """
    parent = parents.validate(base, packet, snapshot['parent']); control.validate()
    need(control.base_identity == base.identity and control.actuator_identity == owner.identity
         and view.get('failed') is False and view['depth'] == snapshot['depth'],
         'This current parent and actual pre-critic work budget')
    balances = []
    for name in ('q_step', 'scalar_multiply'):
        limit, used = view['limits'][name], view['reserved'][name]
        need(type(limit) is int and type(used) is int and 0 <= used <= limit and limit > 0,
             'Exact remaining resource feature')
        balances.append((limit - used) / limit)
    features = owned(np.concatenate((parent['composed'].head_tape.features[0],
                     media.missing_fraction(packet), balances))[None, :])
    checked(features, (1, 22), 'current-parent critic features')
    raw = owned(features @ control.weight + control.bias)
    sigmoid = owned(q.sigmoid(raw))
    values = owned(critic.VALUE_LOWER + critic.VALUE_SPAN * sigmoid)
    identity = seal(critic.PROFILE + ':tape:' + control.identity + ':' + snapshot['identity'] + ':' + repr(view),
                    (('features', features), ('raw', raw), ('sigmoid', sigmoid), ('values', values)))
    tape = {'profile': critic.PROFILE, 'owner': control,
        'frame_identity': snapshot['identity'], 'budget_before_critic': view,
        'features': features, 'raw': raw, 'sigmoid': sigmoid, 'values': values,
        'identity': identity, 'target_reads': 0, 'uniform_error_proved': False,
        'gradient_of_actual_hard_quality': False}
    critic.validate_return(tape)
    return {'profile': C.PROFILE + '.current-critic', 'current_snapshot_identity': snapshot['identity'],
        'parent_identity': parent['identity'], 'cache_identity': parent['composed'].identity,
        'value_tape': tape, 'original_visible_formula_is_reused': True,
        'original_execution_Frame_was_not_constructed': True,
        'feature_observability': 'current composed16; fixed missing4; actual remaining work2'}


def physics_id(result):
    meta = (C.PROFILE, result['snapshot_identity'], result['parent_identity'], result['depth'],
            result['mode'], result['sign'], result['cache'].identity,
            core.trace_id(result['trace']), result['signal'].owner.source_id,
            result['signal'].action)
    arrays = (('actor_features', result['actor'][0]), ('signal_raw', result['signal'].raw),
              ('signal_p', result['signal'].probability_plus))
    arrays += tuple(('drive_' + k, result['driven'][k]) for k in ('raw', 'offset', 'driven'))
    arrays += tuple((name, getattr(result['state'], name)) for name in C.STATE_NAMES)
    return seal(C.PROFILE + ':actual-current-parent-physics:' + repr(meta), arrays)


def physics_after_event(base, owner, kernel, packet, root, snapshot, mode, sign, actor, signal, recorder):
    parent = snapshot['parent']; depth = snapshot['depth']
    need(type(depth) is int and depth in (0, 1)
         and type(mode) is int and mode in range(4) and type(sign) is int and sign in (-1, 1)
         and signal.owner is kernel, 'One actual selected event of this current owner/parent')
    driven = recorder.call('lazy2.drive.%d' % depth, cost(scalar_multiply=5, scalar_add=10, tanh=5),
                            execution._drive, root.encoded, owner.drive_raw, mode, sign)
    # StateWords is a readout-cache ABI, q.State is the original step ABI.
    # Copy all four current arrays, never root.state after depth0.
    initial = q.State(*(np.array(getattr(parent['state'], k), copy=True) for k in C.STATE_NAMES))
    initial.validate(); state = initial.copy(); steps = []
    for tick in range(16):
        step = recorder.call('lazy2.q_step.%d.%d' % (depth, tick), cost(q_step=1),
                             q.step, base.body, state, driven['driven'])
        steps.append(step); state = step.state; state.validate()
    trace = recorder.call('lazy2.full_rollout.%d' % depth, cost(), q.Rollout,
        owned(base.body), owned(np.broadcast_to(driven['driven'], (16, 1, 5))), initial.copy(), steps)
    cache = execution._compose_state(base, state, recorder)
    result = {'snapshot_identity': snapshot['identity'], 'parent_identity': parent['identity'],
        'depth': depth, 'mode': mode, 'sign': sign, 'actor': actor, 'signal': signal,
        'driven': driven, 'state': state, 'trace': trace, 'cache': cache,
        'legacy_actor_clock': (depth / 2, core.remaining(depth) / core.CAP),
        'tick_clock': {'start_tick': 16 * depth, 'end_tick': 16 * (depth + 1),
                       'elapsed_physical_time_or_noise_process_claimed': False}}
    result['identity'] = physics_id(result)
    receipt = recorder.snapshot('lazy2.complete_physics.%d' % depth, result)
    validate_physics(base, owner, kernel, packet, root, snapshot, result)
    return result, receipt


def validate_physics(base, owner, kernel, packet, root, snapshot, result):
    parent = parents.validate(base, packet, snapshot['parent'])
    depth, mode, sign = result['depth'], result['mode'], result['sign']
    need(depth == snapshot['depth'] and depth in (0, 1) and mode in range(4) and sign in (-1, 1)
         and result['identity'] == physics_id(result)
         and result['parent_identity'] == parent['identity']
         and result['snapshot_identity'] == snapshot['identity']
         and result['signal'].owner is kernel
         and result['signal'].action == execution.LAW_TEMPLATE[mode]
         and len(result['trace'].steps) == 16, 'Full selected current-physics identity and event template')
    kernel.check()
    parents.same(result['trace'].parameters, base.body, 'Fixed body words')
    for name in C.STATE_NAMES:
        parents.same(getattr(result['trace'].initial, name), getattr(parent['state'], name),
                     'Current predecessor state begins real trace: ' + name)
        parents.same(getattr(result['trace'].state(16), name), getattr(result['state'], name),
                     'Actual terminal trace: ' + name)
        parents.same(getattr(result['cache'].readout_tape.state, name), getattr(result['state'], name),
                     'Actual terminal cache: ' + name)
    parents.same(result['trace'].inputs, owned(np.broadcast_to(result['driven']['driven'], (16, 1, 5))),
                 'One held drive for these16 actual ticks')
    features = parent['composed'].head_tape.features
    parents.same(result['actor'][0][:, :8], features[:, :8], 'Current readout boundary features')
    parents.same(result['actor'][0][:, 8:13], root.encoded, 'Fixed original input features')
    parents.same(result['actor'][0][:, 13:], owned([[depth / 2, core.remaining(depth) / core.CAP]]),
                 'Existing depth-specific reference clock; not cash balance')
    composed.validate(base.head_owner, base.readout_weights, result['cache'])
    return result


def carried_parent(base, owner, packet, snapshot, physics):
    parent = parents.validate(base, packet, snapshot['parent'])
    result = {'profile': gain.PROFILE, 'base_identity': base.identity, 'packet_identity': packet.identity,
        'origin_owner_identity': owner.identity, 'origin_node_identity': physics['identity'],
        'origin_path': parent['origin_path'] + ((physics['mode'], physics['sign']),),
        'kind': C.PROFILE + ':actual-current-physics-before-selected-raw-flow',
        'state': physics['cache'].readout_tape.state, 'composed': physics['cache'],
        'raws': parent['raws'], 'outputs': parent['outputs']}
    result['identity'] = parents.identity(result)
    parents.validate(base, packet, result)
    need(result['raws'] is parent['raws'] and result['outputs'] is parent['outputs'],
         'All previous raw/output objects carried into this new physical cache')
    return result


def adopt_flow(base, packet, carrier, flow, predecessor_identity):
    need(flow['parent_identity'] == carrier['identity'] and flow['output']['state'] is carrier['state'],
         'Only the actual selected flow on the returned current carrier')
    result = dict(carrier, origin_node_identity=flow['identity'],
        kind=C.PROFILE + ':completed-selected-flow-after:' + predecessor_identity,
        state=flow['output']['state'], raws=flow['output']['raws'], outputs=flow['output']['outputs'])
    result['identity'] = parents.identity(result)
    parents.validate(base, packet, result)
    need(result['composed'] is carrier['composed']
         and result['state'] is flow['output']['state']
         and result['raws'] is flow['output']['raws']
         and result['outputs'] is flow['output']['outputs'],
         'Complete actual flow state/raw/output objects and actual cache survive the recurrence edge')
    return result
