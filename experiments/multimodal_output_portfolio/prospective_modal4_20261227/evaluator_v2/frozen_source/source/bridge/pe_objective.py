"""Post-seal hard scoring and frozen-policy NDU; no test optimization.

This is an exact-rational hard reward plus ordinary F64 recursive evaluator.
It is not a full IEEE interval proof or a gradient of the hard codec.
"""
from fractions import Fraction as F
import math
import numpy as np
import qvi_batch as q
import natural400_media as media
import natural400_objective_adaptive_actor_native as original
import modal_native_adapter as native
import modal_finite_objective as original_objective
import visible_modal_critic as critic
from modal_error_contract import whole_box
from native_c0_client import fword
from natural400_common import owned
from modal_recording import cost, codec_hooks
from pe_contract import keys, CONTEXT_WEIGHTS, EPISODES, PARTICIPANTS, ARM_NAMES


def hard_scores(row, targets, *, recorder):
    """Caller has admitted the whole-cohort generation seal before targets."""
    if type(targets) is not tuple or len(targets) != 4:
        raise ValueError('One already-released four-modality target tuple')
    scores = {}
    with codec_hooks(recorder):
        for key in keys(row['metadata']['arm']):
            value = recorder.call('pe.actual_hard_reward', cost(), media.exact_reward,
                row['packet'], row['emitted'][key]['emitted'], targets)
            quality = value['per_modality']; gross = value['joint']
            if (type(gross) is not F or len(quality) != 4 or any(type(x) is not F or not 0 <= x <= 1 for x in quality)
                    or gross != sum(quality, F())/8 + min(quality)/2
                    or value['quality_is_exact_rational'] is not True or value['soft_gradient_claimed'] is not False):
                raise ValueError('Original actual joint hard reward, no surrogate substitution')
            scores[key] = value
    return {'row_identity': row['identity'], 'scores': scores}


def evaluate(row, score, *, fees, adapter, recorder):
    arm = row['metadata']['arm']; fid = original_objective.fee_identity(fees)
    if score['row_identity'] != row['identity'] or tuple(score['scores']) != keys(arm):
        raise ValueError('Scores for exactly the generated, frozen support')
    scores = score['scores']
    if arm['mask'] is not None:
        net = scores['static', arm['mask']]['joint'] - fees['static_total'][arm['mask']]
        return {'row_identity': row['identity'], 'mode': arm['mode'], 'mask': arm['mask'],
            'exact_net': net, 'recursive_ndu': float(net), 'external_ce': float(net),
            'fee_identity': fid, 'new_native_LINEARIZE': 0, 'critic_called': False,
            'static_has_no_continuation_C0': True}
    native.admit(adapter, q, live=True)
    tape = row['critic_return']; policy = row['policy_return']; root = row['root']
    critic.validate_return(tape); critic.validate_policy(policy, tape['identity'])
    if tape['frame_identity'] != row['common_static']['frame'].identity:
        raise ValueError('Actual visible policy from the paid common static preparation')
    logs = policy['log_policy']; control_id = tape['owner'].identity
    qvalues = [float(scores['static', 15]['joint'] - fees['static_total'][15])]
    external = [(float(logs[0]), scores['static', 15]['joint'] - fees['static_total'][15] - fees['critic'])]
    records = []; gates = []
    for m in range(4):
        fm, fp = (row['frames']['paid', m, s] for s in (-1, 1))
        signal = fm.routing['signal']; p = float(signal.probability_plus[0])
        if (signal.probability_plus.tobytes() != fp.routing['signal'].probability_plus.tobytes()
                or signal.owner.source_id != fp.routing['signal'].owner.source_id):
            raise ValueError('The same retained conditional event law for both signs')
        gross = tuple(scores['paid', m, s]['joint'] for s in (-1, 1))
        children = tuple(float(g - fees['terminal'][m]) for g in gross)
        binding = {'tree_identity': row['identity'], 'owner_identity': root.base_identity,
            'input_identity': root.input_tape.identity, 'node_identity': root.identity,
            'kernel_source_id': signal.owner.source_id, 'path': (), 'action': m+1,
            'probability_words': (fword(p),), 'actuator_owner_identity': root.actuator_identity,
            'critic_owner_identity': control_id, 'resource_policy_identity': fid,
            'modal_output_root_identity': row['common_static']['frame'].output.identity}
        def scalar(state, child_values, probability, conditioning, current_fee):
            step = adapter.forward(state, (child_values,), (probability,),
                bounds=adapter.driver.ContinuationBox(-.35, 1.), current_fees=(current_fee,),
                conditioning=conditioning)
            return original._step_record(step)
        returned = recorder.call('pe.native_C0_record', cost(), scalar,
            root.state, children, p, binding, float(fees['current'][m]))
        qvalues.append(float(returned['values'][0]) - float(fees['dynamic_root']))
        records.append(returned); scalar_value = returned['scalar_steps'][0]
        weights = tuple(F.from_float(x) for x in (1.0-p, p))
        try:
            certificate = whole_box(weights, tuple(F.from_float(x) for x in scalar_value['increments']),
                F.from_float(-.35), F(1), *(F.from_float(x) for x in scalar_value['coefficients']))
            gates.append({'passed': True, 'certificate': certificate})
        except ValueError as error:
            gates.append({'passed': False, 'reason': str(error), 'no_contraction_claim': True})
        for index, g in enumerate(gross):
            net = g - fees['terminal'][m] - fees['current'][m] - fees['dynamic_root'] - fees['critic']
            external.append((float(logs[m+1]) + math.log(float(weights[index])), net))
    qarray = owned(np.asarray(qvalues, dtype='<f8'))
    ndu, post = recorder.call('pe.root_action_CE', cost(), original._ce, logs[None, :], qarray[None, :])
    elog = owned(np.asarray([x[0] for x in external], dtype='<f8'))
    evals = owned(np.asarray([float(x[1]) for x in external], dtype='<f8'))
    ce, epost = recorder.call('pe.external_path_CE', cost(), original._ce, elog[None, :], evals[None, :])
    result = {'row_identity': row['identity'], 'mode': arm['mode'], 'mask': None,
        'fee_identity': fid, 'fees': fees, 'native_records': tuple(records), 'whole_box_checks': tuple(gates),
        'action_values': qarray, 'routing_log_words': logs, 'action_posterior': post[0],
        'recursive_ndu': float(ndu[0])-float(fees['critic']), 'external_ce': float(ce[0]),
        'external_path_posterior': epost[0], 'external_net_fractions': tuple(x[1] for x in external),
        'new_native_LINEARIZE': 4, 'VJP_FD_update': 0,
        'raw_saved_log_law_not_a_normalized_real_law_certificate': True,
        'full_generator_IEEE_or_statistical_guarantee': False}
    recorder.snapshot('pe.complete_fixed_policy_objective', result)
    return result


def aggregate(rows_by_episode, *, recorder):
    """Equal participant weight; four vs three videos cannot change that unit.

Each group's videos receive equal weight. These are descriptive two-group
results, not independent samples from a population. No arm maximization.
"""
    if set(rows_by_episode) != set(EPISODES):
        raise ValueError('All seven outcomes, without dropping a failed video')
    for episode in EPISODES:
        if set(rows_by_episode[episode]) != set(ARM_NAMES):
            raise ValueError('All four pre-frozen arms in the same order')
    logs = owned(np.asarray([math.log(float(w)) for w in CONTEXT_WEIGHTS], dtype='<f8'))
    result = {}
    for arm in ARM_NAMES:
        summary = {}
        for key in ('recursive_ndu', 'external_ce'):
            vals = owned(np.asarray([rows_by_episode[e][arm][key] for e in EPISODES], dtype='<f8'))
            value, posterior = recorder.call('pe.context_'+key, cost(), original._ce, logs[None, :], vals[None, :])
            summary[key] = float(value[0]); summary[key+'_posterior'] = posterior[0]
            group = {}
            for participant, indices in (('P17', range(4)), ('P37', range(4, 7))):
                selected = owned(vals[list(indices)])
                v, p = recorder.call('pe.participant_'+key, cost(), original._context, selected)
                group[participant] = {'value': float(v), 'posterior': p, 'videos': len(selected)}
            summary[key+'_by_participant'] = group
        result[arm] = summary
    return {'schema': 'ndu.modal4.prospective-fixed-arm-objectives.v1', 'arms': result,
        'descriptive_exact_context_weights': CONTEXT_WEIGHTS, 'machine_context_log_words': logs,
        'population_claim': False, 'test_selection_or_update': 0,
        'no_test_best_static_oracle_used_for_a_policy': True,
        'machine_F64_values_not_a_strict_interval_gain_certificate': True}
