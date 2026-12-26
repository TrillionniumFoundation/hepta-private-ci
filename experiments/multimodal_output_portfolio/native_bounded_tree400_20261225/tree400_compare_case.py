"""Preserve complete case outputs before applying the fixed numerical comparisons."""
import json
import struct
from tree400_codec import decode, number
from tree400_forward import choose, forward
from tree400_io import PROFILE, identity, write_json


def compare_case(case, package, native_root, destination, loaded, modules, support, Checks):
    import numpy as np
    parameters, mean, binding, encoder_digest, control_digest = loaded
    _, _, _, q, runtime, _ = modules
    request = (package/case['request_path']).read_bytes()
    tree_raw = (package/case['tree_path']).read_bytes()
    nodes, tree_control, tree_binding = decode(tree_raw)
    if tree_control != control_digest or tree_binding != binding:
        raise ValueError('Frozen tree and numerical model binding differ')
    raw = (native_root/case['panel']/case['name']/'stdout.json').read_bytes()
    destination.mkdir(parents=True, exist_ok=False)
    for name, data in [('native.original.json', raw), ('request.original.hcsnb', request),
                       ('tree.original.hcsnt', tree_raw)]:
        (destination/name).write_bytes(data)
    native = json.loads(raw)
    observed = np.frombuffer(request[48:560], dtype='<f8').copy()
    uniform = struct.unpack('<d', request[560:568])[0]
    with support.trace_execution(q, runtime) as trace:
        try:
            result = forward(parameters, mean, observed, uniform, nodes, modules)
        finally:
            # On a numerical exception this is the last completed reference
            # state, not a claim that the failing kernel returned successfully.
            np.savez_compressed(destination/'reference_last_completed.npz', **{
                key: np.asarray(trace[key]) for key in ('initial', 'current', 'encoded', 'events') if key in trace})
            write_json(destination/'REFERENCE_CALL_PREFIX.json', {key: trace[key] for key in
                       ('initial_calls', 'head_calls', 'actor_calls', 'tick_calls')})
    arrays = {'initial_state': result['initial_state'], 'state': result['terminal_state'],
              'root_features': result['root_features'], 'encoded': result['encoded'],
              'logits': result['outputs'][0], 'boundary_features': result['boundary_features'],
              'token_probabilities': result['token_probabilities'][0],
              'image': result['continuous_images'][0], 'event_count': result['event_count'],
              'maximum_mass_error': result['maximum_mass_error']}
    np.savez_compressed(destination/'reference_arrays.npz', **{name: np.asarray(value) for name, value in arrays.items()},
                        reference_image_u8=result['image_u8'][0])
    write_json(destination/'REFERENCE_DECISION.json', {name: result[name] for name in
               ('path', 'leaf_index', 'route_index', 'route', 'charged_units')})
    (destination/'reference.token.txt').write_bytes(str(int(result['sampled_tokens'][0])).encode('ascii'))
    png = support.png_roundtrip(native['image_u8'], destination/'native.png')
    reference_png = support.png_roundtrip(result['image_u8'][0], destination/'reference.png')
    (destination/'native.token.txt').write_bytes(str(native['sampled_token']).encode('ascii'))
    check = Checks()
    ticks, tests, work = 16*len(result['route']), len(result['path']), result['charged_units']
    counts = {'initialization': 1, 'ticks': ticks, 'paired_head': 1, 'predicates': tests}
    initial_native = support.state_flat(native['initial_state'])
    expected = {'schema': 'hepta.hcsn.qvi.tree400-native-probe.v1', 'profile': PROFILE,
        'comparison_backend': 'rust-f64-finite-le-v1', 'actual_hia_calls': 0,
        'request_digest': identity(request)['sha256'], 'tree_digest': identity(tree_raw)['sha256'],
        'control_digest': control_digest, 'model_binding': binding, 'model_digest': binding['output_model_digest'],
        'source_digest': request[16:48].hex(),
        'input_digest': identity(b'hepta.hcsn.qvi.observed-checkerboard.v1'+request[48:560])['sha256'],
        'model_f64_roundtrip': True, 'control_f64_roundtrip': True, 'tree_word_roundtrip': True,
        'token_uniform': uniform, 'leaf_index': result['leaf_index'], 'route_index': result['route_index'],
        'route': result['route'], 'executed_ticks': ticks, 'inner_base_charged_units': 3+ticks,
        'charged_units': work, 'remaining_units': 39-work, 'attempted_units': work, 'completed_units': work,
        'calls': {name: {'attempted': value, 'completed': value} for name, value in counts.items()},
        'legacy_actor_calls': 0, 'linear_critic_calls': 0, 'sampled_token': int(result['sampled_tokens'][0]),
        'initial_encoder_digest': encoder_digest, 'authority': 'deny_all',
        'initial_state_digest': identity(b'hepta.hcsn.qvi.initial-state-words.v1'+support.words(initial_native))['sha256']}
    for name, value in expected.items():
        check.equal(name, value, native[name])
    for name, value in {'initial_calls': 1, 'head_calls': 1, 'actor_calls': 0, 'tick_calls': ticks}.items():
        check.equal('reference_spy_'+name, value, trace[name])
    check.exact_array('observed_pixels', observed, native['observed_pixels'])
    check.exact_array('image_u8', result['image_u8'][0], native['image_u8'])
    check.equal('png_payload_bytes', (destination/'reference.png').read_bytes().hex(),
                (destination/'native.png').read_bytes().hex())
    for name, value in arrays.items():
        actual = support.state_flat(native[name]) if name in ('initial_state', 'state') else native[name]
        check.close(name, value, actual)
    native_root_words = native['root_feature_words']
    if (len(native_root_words) != 15 or any(type(v) is not int or not 0 <= v < 2**64 for v in native_root_words)):
        raise ValueError('Invalid exact native root words')
    native_root_values = [number(v) for v in native_root_words]
    check.exact_array('native_root_word_roundtrip', native_root_values, native['root_features'])
    native_leaf, native_route, native_path = choose(nodes, native_root_values)
    check.equal('native_path_word_consistency', native_path, native['path'])
    check.equal('native_leaf_word_consistency', native_leaf, native['leaf_index'])
    check.equal('native_route_word_consistency', native_route, native['route_index'])
    decisions = lambda path: [{k: v for k, v in entry.items() if k != 'observed_bits'} for entry in path]
    check.equal('reference_native_discrete_path', decisions(result['path']), decisions(native['path']))
    margins = [{'node_index': p['node_index'], 'feature': p['feature'],
                'reference_observed_bits': p['observed_bits'],
                'native_root_bits': native_root_words[p['feature']],
                'threshold_bits': p['threshold_bits'],
                'reference_absolute_margin': abs(number(p['observed_bits'])-number(p['threshold_bits'])),
                'native_absolute_margin': abs(native_root_values[p['feature']]-number(p['threshold_bits'])),
                'root_value_difference': abs(number(p['observed_bits'])-native_root_values[p['feature']])}
               for p in result['path']]
    return {'passed': not check.failures, 'failures': check.failures, 'errors': check.errors,
            'route': result['route'], 'route_index': result['route_index'], 'actual_predicates': tests,
            'charged_units': work, 'predicate_margins': margins,
            'token_cdf_margin': support.cdf_record(result['token_probabilities'][0], native['token_probabilities'], uniform),
            'native_png': png, 'reference_png': reference_png,
            'reference_spy': {key: trace[key] for key in ('initial_calls', 'head_calls', 'actor_calls', 'tick_calls')},
            'native_stdout': identity(raw), 'request': identity(request), 'tree': identity(tree_raw)}
