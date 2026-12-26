"""Every physical route, mixed-depth traversal, and the exact 39-unit boundary."""
from unittest.mock import patch
import numpy as np
from fee_dependencies import base, core, critic, inference, prior_inference, q, runtime
from fee_inference import infer
from fee_tree import Node, PATHS, Tree, constant


def counted(parameters, mean, observed, selector, uniforms):
    calls = {'initialization_calls': 0, 'initialization_examples': 0, 'step_calls': 0,
             'tick_examples': 0, 'head_calls': 0, 'head_examples': 0}
    original_initial, original_step, original_decode = q.initial_state, q.step, runtime.decode

    def initial(body, encoded, adapter):
        calls['initialization_calls'] += 1
        calls['initialization_examples'] += len(encoded)
        return original_initial(body, encoded, adapter)

    def step(body, state, driver):
        calls['step_calls'] += 1
        calls['tick_examples'] += len(driver)
        return original_step(body, state, driver)

    def decode(parameters, feature):
        calls['head_calls'] += 1
        calls['head_examples'] += len(feature)
        return original_decode(parameters, feature)

    with patch.object(q, 'initial_state', initial), patch.object(q, 'step', step), \
            patch.object(runtime, 'decode', decode), \
            patch.object(runtime, 'actor', side_effect=AssertionError('Old actor was called')), \
            patch.object(critic, 'predict', side_effect=AssertionError('Old linear critic was called')):
        result = infer(parameters, mean, observed, selector, token_uniforms=uniforms)
    if (calls['initialization_calls'] != 1 or calls['head_calls'] != 1
            or calls['initialization_examples'] != len(observed) or calls['head_examples'] != len(observed)
            or calls['tick_examples'] != int(16*result['generations'].sum())
            or calls['step_calls'] != int(16*result['generations'].max())
            or result['tree_tests'] != int(result['tree_depth'].sum())):
        raise AssertionError('Actual physical calls or comparison charges differ')
    return result, calls


def four_test_tree():
    nodes = []
    for level in range(4):
        index = 2*level
        nodes.extend((Node(0, -2., index+1, index+2, -1, 16*(5-level)),
                      Node(-1, 0., -1, -1, 0, 16)))
    nodes.append(Node(-1, 0., -1, -1, 6, 16))
    return Tree('risk', tuple(nodes), 80)


def check(teacher, folder):
    p, observed, _, _, mean = base.fixture.fixture(teacher)
    uniforms = np.array([.125, .51, .875])
    references, records, retained = [], [], {}
    for index, route in enumerate(PATHS):
        actual, calls = counted(p, mean, observed, constant('risk', index), uniforms)
        reference = inference.infer_static(p, mean, observed, route=route, token_uniforms=uniforms)
        error = max(float(np.max(np.abs(actual[key]-reference[key])))
                    for key in ('terminal_state', 'outputs', 'token_probabilities'))
        if (error > 2e-13 or not np.array_equal(actual['image_u8'], reference['image_u8'])
                or not np.array_equal(actual['sampled_tokens'], reference['sampled_tokens'])
                or not np.array_equal(actual['charged_work'], reference['charged_work'])
                or actual['tree_tests'] != 0):
            raise AssertionError('A zero-test leaf differs from its identical physical static route')
        references.append(reference)
        records.append({'route': list(route), 'maximum_error': error, 'calls': calls})
        for key in ('terminal_state', 'outputs', 'token_probabilities', 'image_u8'):
            retained[f'route{index}__{key}'] = actual[key]
    prepared = core.prepare(p, observed, mean)
    initial = q.initial_state(p['body'], prepared.encoded, p['adapter'])
    z = prior_inference.root_features(initial, prepared.encoded)
    feature = next((j for j in range(15) if len(np.unique(z[:, j])) == 3), None)
    if feature is None:
        raise AssertionError('The fixed fixture lacks three separable visible roots')
    order = np.argsort(z[:, feature], kind='stable')
    lower, middle, upper = z[order, feature]
    mixed_tree = Tree('risk', (Node(feature, float((lower+middle)/2), 1, 2, -1, 48),
        Node(-1, 0., -1, -1, 0, 16), Node(feature, float((middle+upper)/2), 3, 4, -1, 32),
        Node(-1, 0., -1, -1, 1, 16), Node(-1, 0., -1, -1, 6, 16)), 48)
    mixed, mixed_calls = counted(p, mean, observed, mixed_tree, uniforms)
    desired = np.empty(3, dtype=np.int64)
    desired[order] = [0, 1, 6]
    error = max(float(np.max(np.abs(mixed[key][i]-references[j][key][i])))
                for i, j in enumerate(desired) for key in ('terminal_state', 'outputs', 'token_probabilities'))
    mixed_pixels = np.stack([references[j]['image_u8'][i] for i, j in enumerate(desired)])
    mixed_tokens = np.array([references[j]['sampled_tokens'][i] for i, j in enumerate(desired)])
    if (error > 2e-13 or not np.array_equal(mixed['route_indices'], desired)
            or not np.array_equal(mixed['charged_work'][order], [4, 21, 37])
            or not np.array_equal(mixed['image_u8'], mixed_pixels)
            or not np.array_equal(mixed['sampled_tokens'], mixed_tokens)):
        raise AssertionError('Mixed cohorts lost their physical carry or paid comparison depth')
    boundary, boundary_calls = counted(p, mean, observed, four_test_tree(), uniforms)
    if (not np.all(boundary['charged_work'] == 39) or not np.all(boundary['tree_depth'] == 4)
            or max(float(np.max(np.abs(boundary[key]-references[6][key])))
                   for key in ('terminal_state', 'outputs', 'token_probabilities')) > 2e-13
            or not np.array_equal(boundary['image_u8'], references[6]['image_u8'])
            or not np.array_equal(boundary['sampled_tokens'], references[6]['sampled_tokens'])):
        raise AssertionError('The four-test two-refinement boundary is not exactly 39 units')
    for name, result in [('mixed', mixed), ('cap39', boundary)]:
        for key in ('terminal_state', 'outputs', 'token_probabilities', 'image_u8', 'tree_depth', 'visited_nodes'):
            retained[name+'__'+key] = result[key]
    np.savez_compressed(folder/'physical_arrays.npz', **retained)
    return {'seven_static_leaf_routes': records, 'mixed_maximum_state_error': error,
            'mixed_calls': mixed_calls, 'cap39_calls': boundary_calls,
            'mixed_route_indices': desired.tolist(), 'mixed_work': mixed['charged_work'].tolist(),
            'old_actor_calls': 0, 'old_linear_critic_calls': 0, 'benchmark_rows': 0}
