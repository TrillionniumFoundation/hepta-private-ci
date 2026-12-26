"""Physical carry, selected-route-only work and complete output parity checks."""
from unittest.mock import patch
import numpy as np
import risk_critic as critic
import critic_inference
from frozen_dependencies import base, core, inference, q, runtime


def constant_selector(index):
    intercept = np.full(6, .05)
    if index:
        intercept[index-1] = -.05
    return critic.Critic('risk', np.zeros(15), np.ones(15), np.zeros((15, 6)), intercept, 1)


def counted(parameters, mean, observed, selector, uniforms):
    calls = {'initialization_calls': 0, 'initialization_examples': 0,
             'step_calls': 0, 'tick_examples': 0, 'head_calls': 0, 'head_examples': 0}
    original_initial, original_step, original_decode = q.initial_state, q.step, runtime.decode

    def initial(body, encoded, adapter):
        calls['initialization_calls'] += 1
        calls['initialization_examples'] += len(encoded)
        return original_initial(body, encoded, adapter)

    def step(body, state, driver):
        calls['step_calls'] += 1
        calls['tick_examples'] += len(driver)
        return original_step(body, state, driver)

    def decode(p, feature):
        calls['head_calls'] += 1
        calls['head_examples'] += len(feature)
        return original_decode(p, feature)

    def forbidden_actor(*args, **kwargs):
        raise AssertionError('The root selector called the old actor')

    with patch.object(q, 'initial_state', initial), patch.object(q, 'step', step), \
            patch.object(runtime, 'decode', decode), patch.object(runtime, 'actor', forbidden_actor):
        result = critic_inference.infer(parameters, mean, observed, selector, token_uniforms=uniforms)
    if (calls['initialization_calls'] != 1 or calls['head_calls'] != 1
            or calls['initialization_examples'] != len(observed) or calls['head_examples'] != len(observed)
            or calls['tick_examples'] != int(16*result['generations'].sum())
            or calls['step_calls'] != int(16*result['generations'].max())):
        raise AssertionError('The actual kernel calls do not match the chosen routes')
    return result, calls


def physical_checks(teacher, folder):
    parameters, observed, _, _, mean = base.fixture.fixture(teacher)
    uniforms = np.array([.125, .51, .875])
    results, references, checks, retained = [], [], [], {}
    for index, route in enumerate(critic.PATHS):
        result, calls = counted(parameters, mean, observed, constant_selector(index), uniforms)
        reference = inference.infer_static(parameters, mean, observed, route=route, token_uniforms=uniforms)
        error = max(float(np.max(np.abs(result[k]-reference[k])))
                    for k in ('terminal_state', 'outputs', 'token_probabilities'))
        if (error > 2e-13 or not np.array_equal(result['image_u8'], reference['image_u8'])
                or not np.array_equal(result['sampled_tokens'], reference['sampled_tokens'])
                or not np.array_equal(result['charged_work'], reference['charged_work']+4)
                or not np.all(result['route_indices'] == index)):
            raise AssertionError('Root selection differs from its original physical route')
        retained['path'+str(index)+'__state'] = result['terminal_state']
        retained['path'+str(index)+'__outputs'] = result['outputs']
        references.append(reference)
        results.append(result)
        checks.append({'route': list(route), 'maximum_error': error, 'observed_calls': calls})
    prepared = core.prepare(parameters, observed, mean)
    initial = q.initial_state(parameters['body'], prepared.encoded, parameters['adapter'])
    z = critic_inference.root_features(initial, prepared.encoded)
    desired = np.full((3, 6), .05)
    desired[1, 0], desired[2, 5] = -.05, -.05
    affine = np.linalg.lstsq(np.column_stack((z, np.ones(3))), desired, rcond=None)[0]
    selector = critic.Critic('risk', np.zeros(15), np.ones(15), affine[:15], affine[15], 3)
    mixed, calls = counted(parameters, mean, observed, selector, uniforms)
    if not np.array_equal(mixed['route_indices'], [0, 1, 6]):
        raise AssertionError('The mixed-cohort fixture did not exercise three distinct depths')
    expected = np.stack([references[j]['terminal_state'][i] for i, j in enumerate([0, 1, 6])])
    mixed_error = float(np.max(np.abs(mixed['terminal_state']-expected)))
    if mixed_error > 2e-13 or not np.array_equal(mixed['charged_work'], [7, 23, 39]):
        raise AssertionError('Selected active cohorts lost carry or terminal reserve')
    retained.update(mixed_state=mixed['terminal_state'], mixed_outputs=mixed['outputs'])
    np.savez_compressed(folder/'physical_arrays.npz', **retained)
    return {'fixed_routes': checks, 'mixed_route_indices': [0, 1, 6],
            'mixed_maximum_state_error': mixed_error, 'mixed_observed_calls': calls,
            'actual_old_actor_calls': 0, 'benchmark_rows': 0}
