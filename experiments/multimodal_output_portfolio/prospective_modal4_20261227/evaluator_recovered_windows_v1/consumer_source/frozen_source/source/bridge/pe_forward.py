"""Actual fixed-arm forward inference; no targets, training, or policy search.

Reuses the frozen state/head/actuator/codec. Constant subsets execute only
their chosen blocks. The visible-policy arm enumerates its nine outcomes;
it does not claim a deployed random sampler or charge enumeration as one path.
"""
import hashlib
import modal_actuators as actuator
import modal_execution as execution
import modal_path_budget as path_budget
import visible_modal_critic as critic
from modal_recording import cost
from pe_contract import keys, digest


def work(arm, k):
    if type(k) is not int or not 0 <= k <= 4:
        raise ValueError('Input-only actual text-slot count')
    mask = arm['mask']
    if mask is not None:
        n = sum((768, 8000, 6144)[m - 1] for m in (1, 2, 3) if mask & (1 << m))
        text = k if mask & 1 else 0
        return cost(input=1, initial=1, readout=1, head4=1, actuator=mask.bit_count(),
            scalar_multiply=19*n + 1598*text, scalar_add=20*n + 1598*text, tanh=n,
            compose=1, serialize=4, decode=4, visible_check=4)
    return cost(input=1, initial=1, readout=9, head4=9, actor=8, kernel=8, q_step=128,
        actuator=12, scalar_multiply=850139 + 4794*k, scalar_add=894915 + 4794*k,
        tanh=44776, sigmoid=5, critic=1, routing_policy=1,
        compose=9, serialize=36, decode=36, visible_check=36)


def named(arm):
    m = arm['mask']
    return 319 if m is None else 19 + 2*m.bit_count() + int(m == 1)


def run_row(base, owner, control, kernel, packet, embedding, arm, *, recorder):
    if recorder.rows or any(recorder.reserved.values()):
        raise ValueError('One fresh retained row/arm ledger')
    k = len(actuator.selected_positions(packet, 0, 0))
    if tuple(len(actuator.selected_positions(packet, m, 0)) for m in (1, 2, 3)) != (768, 8000, 6144):
        raise ValueError('The unchanged input mask and codec geometry is required')
    expected = work(arm, k)
    if recorder.limits != expected:
        raise ValueError('Preregistered exact actual-work vector for this fixed arm')
    recorder.snapshot('pe.fixed_arm_predeclared', {'arm': arm, 'expected_work': expected,
        'expected_named': named(arm), 'base': base.identity, 'actuator': owner.identity,
        'kernel': kernel.source_id, 'packet': packet.identity, 'target_reads': 0})
    try:
        before = dict(recorder.reserved)
        root = execution.prepare_root(base, owner, embedding, packet, recorder=recorder)
        mask = arm['mask']; common = critic_return = policy = None
        if mask is not None:
            frame = root
            for m in range(4):
                if mask & (1 << m):
                    frame = execution.direct(base, owner, packet, frame, m, recorder=recorder)
            frames = {('static', mask): frame}
        else:
            if arm['phase'] not in ('baseline', 'shared') or control is None:
                raise ValueError('Only the actually frozen visible controller is allowed')
            common = execution.common_static(base, owner, packet, root, recorder=recorder)
            view = path_budget.view_from_actual_prefix(before, dict(recorder.reserved), k)
            allowed = path_budget.allowed(view, k)
            recorder.snapshot('pe.visible_critic_budget_before', view)
            critic_return = recorder.call('pe.visible_critic', cost(critic=1, scalar_multiply=115,
                scalar_add=115, sigmoid=5), critic.forward, base, owner, control, packet, common['frame'], view)
            policy = recorder.call('pe.visible_policy', cost(routing_policy=1), critic.soft_policy,
                critic_return, allowed, inverse_temperature=arm['inverse_temperature'])
            critic.validate_policy(policy, critic_return['identity'])
            frames = {('static', 15): common['frame']}
            for m in range(4):
                for s in (-1, 1):
                    frames['paid', m, s] = execution.paid_branch(base, owner, packet,
                        common['frame'], kernel, m, s, recorder=recorder)
        if tuple(frames) != keys(arm):
            raise ValueError('Only the frozen support is generated')
        emitted = {key: execution.emit(base, owner, packet, frames[key], recorder=recorder) for key in frames}
        payloads = tuple({'key': key, 'mode': m, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            for key in frames for m, raw in enumerate(emitted[key]['emitted']['payloads']))
        metadata = {'schema': 'ndu.modal4.prospective-row-generation.v1', 'arm': arm,
            'packet_identity': packet.identity, 'base_identity': base.identity,
            'actuator_identity': owner.identity, 'actuator_source_manifest_sha256': owner.source_manifest_sha256,
            'kernel_identity': kernel.source_id, 'critic_identity': None if control is None else control.identity,
            'frame_identities': tuple((key, frames[key].identity) for key in frames),
            'payloads': payloads, 'bundles': len(frames), 'target_reads': 0,
            'complete_return_receipts': tuple(emitted[key]['complete_return_receipt'] for key in frames),
            'offline_actual_work': expected, 'expected_named': named(arm),
            'selected_path_fee_is_not_total_enumeration_cost': True}
        result = {'packet': packet, 'root': root, 'common_static': common, 'frames': frames,
            'emitted': emitted, 'critic_return': critic_return, 'policy_return': policy,
            'metadata': metadata, 'identity': digest(metadata)}
        receipt = recorder.snapshot('pe.complete_row_arm_return', result)
        if (recorder.failed or len(recorder.rows) != named(arm) or recorder.reserved != expected
                or recorder.returned_work != expected or not all(x['return_retained'] for x in recorder.rows)):
            raise ValueError('Complete actual fixed-arm call/work ledger')
        return result, receipt
    except BaseException as error:
        recorder.snapshot('pe.forward.failed_prefix', {'error': (type(error).__name__, str(error)),
            'ledger': recorder.record(), 'target_reads': 0, 'no_automatic_retry': True})
        raise
