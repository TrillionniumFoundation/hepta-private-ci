"""First new Prepared400 parity, preserving initial and terminal full-law states."""
import argparse
import json
from pathlib import Path
import struct
import time
import traceback
from prepared400_io import (PROFILE, ROUTES, checked_package, identity, make_request,
                            manifest, model_bytes, pins, source_identity, write_json)
import prepared400_reference as reference


def compare_case(case, package, native_root, destination, loaded, modules, support, Checks):
    import numpy as np
    parameters, mean, binding, encoder_digest, control_digest = loaded
    _, inference, core, q, runtime, _ = modules
    original = (package/'observations'/f"case{case['observation']:02d}.hcsni").read_bytes()
    pin = pins()['observations'][case['observation']]
    if identity(original) != {key: pin[key] for key in ('bytes', 'sha256')}:
        raise ValueError('Original observed-only input identity differs')
    request = (package/case['request_path']).read_bytes()
    expected_request = make_request(original, case['route_index'], case['caller_declared_root_tests'], binding, control_digest)
    if request != expected_request or identity(request) != {key: case[key] for key in ('bytes', 'sha256')}:
        raise ValueError('Canonical new request or exact model/input binding differs')
    raw = (native_root/case['panel']/case['name']/'stdout.json').read_bytes()
    native = json.loads(raw)
    destination.mkdir(parents=True, exist_ok=False)
    (destination/'native.original.json').write_bytes(raw)
    (destination/'request.original.hcsnp').write_bytes(request)
    observed = np.frombuffer(request[56:568], dtype='<f8').copy()
    uniform = struct.unpack('<d', request[568:576])[0]
    route, tests = ROUTES[case['route_index']], case['caller_declared_root_tests']
    with support.trace_execution(q, runtime) as trace:
        result = inference.infer_static(parameters, mean, observed[None], route=route,
                                        token_uniforms=np.array([uniform]))
    check = Checks()
    root_features = np.r_[2*(trace['initial'][:8]-q.LOW)/q.SPAN-1, trace['encoded'], 0., 37/38]
    initial = support.state_flat(native['initial_state'])
    expected = {'schema': 'hepta.hcsn.qvi.prepared400-native-probe.v1', 'profile': PROFILE,
        'request_digest': identity(request)['sha256'], 'control_digest': control_digest,
        'model_binding': binding, 'model_digest': binding['output_model_digest'],
        'source_digest': request[24:56].hex(), 'input_digest': request[768:800].hex(),
        'model_f64_roundtrip': True, 'control_f64_roundtrip': True, 'token_uniform': uniform,
        'route': list(route), 'executed_ticks': 16*len(route), 'inner_base_charged_units': 3+16*len(route),
        'caller_declared_root_tests': tests, 'charged_units': 3+16*len(route)+tests,
        'remaining_units': 36-16*len(route)-tests, 'initialization_calls': 1, 'paired_head_calls': 1,
        'legacy_actor_calls': 0, 'linear_critic_calls': 0, 'sampled_token': int(result['sampled_tokens'][0]),
        'initial_encoder_digest': encoder_digest, 'authority': 'deny_all',
        'initial_state_digest': identity(b'hepta.hcsn.qvi.initial-state-words.v1'+support.words(initial))['sha256']}
    for name, value in expected.items():
        check.equal(name, value, native[name])
    for name, value in {'initial_calls': 1, 'head_calls': 1, 'actor_calls': 0, 'tick_calls': 16*len(route)}.items():
        check.equal('reference_spy_'+name, value, trace[name])
    check.exact_array('observed_pixels', observed, native['observed_pixels'])
    check.exact_array('image_u8', result['image_u8'][0], native['image_u8'])
    arrays = {'initial_state': trace['initial'], 'state': result['terminal_state'][0],
        'root_features': root_features, 'encoded': trace['encoded'], 'logits': result['outputs'][0],
        'boundary_features': 2*(result['terminal_state'][0, :8]-q.LOW)/q.SPAN-1,
        'token_probabilities': result['token_probabilities'][0], 'image': result['continuous_images'][0],
        'event_count': trace['events'], 'maximum_mass_error': result['maximum_mass_error']}
    for name, value in arrays.items():
        actual = support.state_flat(native[name]) if name in ('initial_state', 'state') else native[name]
        check.close(name, value, actual)
    png = support.png_roundtrip(native['image_u8'], destination/'native.png')
    (destination/'native.token.txt').write_bytes(str(native['sampled_token']).encode('utf-8'))
    np.savez_compressed(destination/'reference_arrays.npz', **{name: np.asarray(value) for name, value in arrays.items()},
                        reference_image_u8=result['image_u8'][0])
    return {'passed': not check.failures, 'failures': check.failures, 'errors': check.errors,
            'route': list(route), 'caller_declared_root_tests': tests, 'charged_units': expected['charged_units'],
            'token_cdf_margin': support.cdf_record(result['token_probabilities'][0], native['token_probabilities'], uniform),
            'native_png': png, 'reference_spy': {key: trace[key] for key in ('initial_calls', 'head_calls', 'actor_calls', 'tick_calls')},
            'native_stdout': identity(raw), 'request': identity(request)}


def run(args, receipt):
    source = source_identity()
    payload = checked_package(args.package, args.payload_sha256)
    if payload['source_manifest_sha256'] != source:
        raise ValueError('Prepared payload belongs to another source closure')
    native_manifest = json.loads((args.native/'FILE_MANIFEST.json').read_bytes())['files']
    for name, expected in native_manifest.items():
        if identity((args.native/name).read_bytes()) != expected:
            raise ValueError('Retained native process artifact differs: '+name)
    native_run = json.loads((args.native/'RUN.json').read_bytes())
    if (native_run['status'] != 'passed' or native_run['completed_cases'] != 56
            or native_run['payload_sha256'] != args.payload_sha256
            or native_run['binary']['sha256'] != args.binary_sha256):
        raise ValueError('Complete first native matrix or its qualified binary is missing')
    expected_cases = [(panel, i, route) for panel in ('cold', 'warm') for i in range(4) for route in range(7)]
    actual_cases = [(case['panel'], case['observation'], case['route_index']) for case in payload['cases']]
    if actual_cases != expected_cases or any(case['caller_declared_root_tests'] != (i+route) % 5
                                            for case, (_, i, route) in zip(payload['cases'], expected_cases)):
        raise ValueError('The fixed prospective 56-case matrix changed')
    support, Checks, modules, environment = reference.admit(args.study.resolve())
    receipt.update(source_manifest_sha256=source, environment=environment,
                   scientific_source_identity=modules[0].source_identity(), binary_sha256=args.binary_sha256,
                   payload_sha256=args.payload_sha256, fixed_scaled_tolerance=1e-10)
    loaded = {}
    for panel in ('cold', 'warm'):
        artifacts, binding = model_bytes(args.package/'models', panel)
        p, mean, encoder = reference.decode(artifacts, binding, support)
        loaded[panel] = (p, mean, binding, encoder, identity(artifacts['control.hcsnc'])['sha256'])
    for case in payload['cases']:
        destination = args.output/case['panel']/case['name']
        record = compare_case(case, args.package, args.native, destination, loaded[case['panel']], modules, support, Checks)
        record.update(panel=case['panel'], observation=case['observation'], route_index=case['route_index'])
        write_json(destination/'COMPARISON.json', record)
        receipt['cases'].append(record)
        receipt['completed_cases'] = len(receipt['cases'])
    reference.unchanged(args.study.resolve())
    if source_identity() != source:
        raise ValueError('Prepared400 scientific source changed during comparison')
    receipt.update(status='passed' if all(c['passed'] for c in receipt['cases']) else 'failed',
        maximum_scaled_error=max(e['max_scaled'] for c in receipt['cases'] for e in c['errors'].values()),
        compared_continuous_coordinates=sum(e['coordinates'] for c in receipt['cases'] for e in c['errors'].values()),
        reference_forward_calls=56, native_pngs=56, optimizer_updates=0, dataset_rows_read=0,
        old_350_tests_or_1024_replay_repeated=False, caller_declared_test_count_attested=False,
        universal_bitwise_equivalence_claimed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--payload-sha256', required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--binary-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {'schema': 'hepta.prepared400.numpy-qualification.v1', 'status': 'running', 'cases': [], 'completed_cases': 0}
    try:
        run(args, result)
    except Exception as error:
        result.update(status='failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        result['wall_seconds'] = time.perf_counter()-started
        write_json(args.output/'qualification.json', result)
        write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({key: value for key, value in result.items() if key not in ('cases', 'scientific_source_identity')}))
    if result['status'] != 'passed':
        raise SystemExit(1)
