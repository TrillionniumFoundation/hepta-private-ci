"""One fixed simultaneous update, independently derived for Shared and Direct.

Only baseline actual outputs and the once-released development targets enter.
Shared sees root plus its own modality's two paid states. Direct sees root only.
No caller-supplied directions, optimizer, line search, second step or LP exists.
"""
import numpy as np
import tb2_alignment as alignment
import modal_proposals as proposal
import visible_modal_critic as critic
import modal_finite_table as table
import mm4_direction_math as direction
from natural400_common import owned, finite_all
from modal_recording import cost

STEP = 1.0 / 16.0
KINDS = ('shared', 'direct')


def _alignment(incumbent, target, positions, retain):
    if positions:
        return alignment.propose(incumbent, target, positions, retain_partial=retain)
    if type(incumbent) is not bytes or type(target) is not bytes:
        raise TypeError('Already returned text bytes only')
    return {'incumbent': incumbent, 'target': target, 'selected_positions': (), 'labels': (),
            'proposed_bytes': incumbent, 'no_selected_position': True,
            'DP_calls': 0, 'same_text_across_physical_paths_enforced': False}


def _samples(row, modality, kind):
    # common_static steps retain the real root composed tape for each actuator.
    result = [(row['common_static']['steps'][modality], row['emitted']['static', 15])]
    if kind == 'shared':
        result.extend((row['frames']['paid', modality, sign], row['emitted']['paid', modality, sign])
                      for sign in (-1, 1))
    return tuple(result)


def build(base, owner, control, baseline, *, kind, proposal_source_sha256, recorder):
    if kind not in KINDS:
        raise ValueError('Only the two preregistered independently trained candidates')
    table.verify_closed(baseline['rows'], baseline['generation_close'])
    release = baseline['release']
    if (release['stage'] != 'training' or release['target_return_receipt'].get('durable') is not True
            or release['generation_identity'] != baseline['generation_close']['identity']):
        raise ValueError('Actual once-released baseline training supervision')
    targets = release['returned']['targets']
    old = proposal.arrays(owner, control)
    directions = {k: np.zeros_like(v) for k, v in old.items()}
    inputs = []; returned = []; count_before = len(recorder.rows)
    weight = 1.0 / (6 if kind == 'shared' else 2)
    recorder.snapshot('mm4.training.' + kind + '.preregistered', {
        'kind': kind, 'step': STEP, 'baseline_generation': baseline['generation_close']['identity'],
        'source_actuator': owner.identity, 'source_critic': control.identity,
        'sample_weight': weight, 'root_plus_selected_modal_paid_states': kind == 'shared',
        'Direct_uses_only_actual_root_samples': kind == 'direct', 'steps': 1,
        'target_reads_new': 0, 'new_model_or_codec_calls': 0})
    try:
        for i, row in enumerate(baseline['rows']):
            target = targets[i]
            if (type(target) is not tuple or len(target) != 4 or target[0][0] is not True
                    or type(target[0][1]) is not tuple):
                raise ValueError('Four original target decoder returns, not a saved quality surrogate')
            for m in range(4):
                samples = _samples(row, m, kind)
                desired = None
                if m:
                    desired = recorder.call('mm4.training.numeric_target', cost(), direction.target_raw,
                        m, samples[0][0].actuator_tape['positions'], target[m])
                for frame, emitted in samples:
                    tape = frame.actuator_tape
                    inputs.append({'row': i, 'modality': m, 'frame_identity': frame.identity,
                        'source_composed_identity': frame.composed_tape.identity,
                        'actual_output_identity': frame.output.identity,
                        'kind': frame.kind, 'sign': frame.sign})
                    if m == 0:
                        def labels(old_bytes, wanted, selected):
                            return _alignment(old_bytes, wanted, selected,
                                lambda v: recorder.snapshot('mm4.training.alignment_failed_prefix', v))
                        a = recorder.call('mm4.training.finite_text_alignment', cost(), labels,
                            emitted['emitted']['payloads'][0], bytes(target[0][1]), tape['text_tape'].selected_positions)
                        g = recorder.call('mm4.training.text_surrogate_direction', cost(), direction.text_direction,
                            tape['text_tape'], a, sample_weight=weight)
                        directions['T_weight'] += g['weight']; directions['T_bias'] += g['bias']
                    else:
                        def numeric(actual, wanted, weight):
                            return direction.numeric_direction(actual, wanted, sample_weight=weight,
                                retain_partial=lambda v: recorder.snapshot('mm4.training.numeric_failed_prefix', v))
                        g = recorder.call('mm4.training.numeric_surrogate_direction', cost(), numeric,
                            tape, desired, weight)
                        tag = ('I', 'A', 'V')[m - 1]
                        directions[tag + '_weight'] += g['weight']; directions[tag + '_bias'] += g['bias']
                    returned.append(g)
        contrast = None; critic_returns = ()
        if kind == 'shared':
            contrast = recorder.call('mm4.training.finite_drive_contrast', cost(), direction.drive_contrast,
                                     baseline['scores'])
            directions['modal_drive'] += contrast['drive_raw']
            values = []
            for row, seed in zip(baseline['rows'], baseline['global']['log_policy_seeds_NDU']):
                g = recorder.call('mm4.training.fixed_payoff_critic_pullback', cost(),
                    critic.pullback_log_policy, row['critic_return'], row['policy_return'], seed)
                directions['critic_weight'] += g['weight']; directions['critic_bias'] += g['bias']
                values.append(g)
            critic_returns = tuple(values)
        finite_all(tuple(directions.values()))
        normalized = recorder.call('mm4.training.normalize_all_blocks', cost(), direction.normalize, directions)
        def construct(b, o, c, d, source):
            return proposal.propose(b, o, c, d, step=STEP,
                proposal_source='preregistered_finite_direction', proposal_source_sha256=source,
                retain=lambda v: recorder.snapshot('mm4.training.proposal_inner_return', v))
        candidate = recorder.call('mm4.training.construct_joint_proposal', cost(), construct,
            base, owner, control, normalized['directions'], proposal_source_sha256)
        result = {'kind': kind, 'inputs': tuple(inputs), 'sample_weight': weight,
            'baseline_actuator_identity': owner.identity, 'baseline_critic_identity': control.identity,
            'surrogate_returns': tuple(returned), 'drive_contrast': contrast,
            'critic_returns': critic_returns, 'normalization': normalized, 'candidate': candidate,
            'generator_gradient_is_surrogate_or_finite_proposal': True,
            'critic_gradient_scope': 'partial real-expression routing NDU with baseline hard payoffs fixed',
            'unused_readout_mask_budget_bars_not_propagated': True,
            'actual_global_generator_VJP': 0, 'native_VJP': 0, 'FD': 0, 'LP': 0,
            'fully_independent_root_only_Direct_training': kind == 'direct',
            'full_fresh_hard_endpoint_required': True, 'automatic_adoption': False}
        recorder.snapshot('mm4.training.' + kind + '.complete_return_before_check', result)
        expected = 41 if kind == 'shared' else 18
        # Shared:6 targets+6 align+6 text+18 numeric+1 contrast+2 PB+normalize+proposal.
        # Direct:6 targets+2 align+2 text+6 numeric+normalize+proposal.
        if len(recorder.rows) - count_before != expected:
            raise ValueError('Fixed proposal call matrix differs')
        return result
    except BaseException as error:
        recorder.snapshot('mm4.training.' + kind + '.failed_prefix', {
            'kind': kind, 'input_prefix': tuple(inputs), 'returned_prefix': tuple(returned),
            'partial_directions': directions, 'error': (type(error).__name__, str(error))})
        raise
