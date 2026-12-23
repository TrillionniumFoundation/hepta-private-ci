"""Independent source/array/FD audit; never imports the VJP or phase model."""
import argparse
import io
import json
from pathlib import Path
import numpy as np

from audit_forward_artifact import (BATCH_FIELDS, TRACE_FIELDS, compare_case, digest,
                                    read_zip, reconstruct_arrays, require)
from audit_vjp_numeric import (ACTIVE, BODY, WEIGHTS, Retained, exact_arrays,
                              finite_differences, require_adjoint_shapes, seeds)

MANIFEST_SHA = '77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e'
PROTOCOL_SHA = 'a74972e0556986e6eade8e7977b5791b8df554296049fecddd257247282d2900'


def read_source_data(training_path, original_path, protocol, identities):
    training_raw, original_raw = training_path.read_bytes(), original_path.read_bytes()
    require(digest(training_raw) == protocol['training_archive_sha256'], 'External checkpoint archive')
    require(digest(original_raw) == protocol['original_archive_sha256'], 'External data archive')
    train_archive, original = read_zip(training_raw), read_zip(original_raw)
    train_manifest = json.loads(train_archive.read('FILE_MANIFEST.json'))['files']
    original_manifest = json.loads(original.read('FILE_MANIFEST.json'))['files']
    member = protocol['data']['member']
    raw = original.read(member)
    entry = original_manifest[member]
    require(len(raw) == entry['bytes'] and digest(raw) == entry['sha256'], 'Input NPZ bytes')
    require(entry == identities['target_member'] == identities['forward_loader_receipt']['train_member'],
            'Recorded data member identity')
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        inputs = {name: np.asarray(data[name], np.float64)[:128] for name in ('x', 'target')}
        inputs.update({name: data[name][:128] for name in ('id', 'label')})
    require(inputs['x'].shape == (128, 128) and inputs['target'].shape == (128, 64)
            and inputs['id'].shape == inputs['label'].shape == (128,), 'Frozen training prefix shape')
    models, expected_entries = {}, {}
    model_spec = protocol['models']
    for seed in model_spec['seeds']:
        for arm in model_spec['arms']:
            for epoch in model_spec['epochs']:
                key = (seed, arm, epoch)
                name = f'training_outputs/models/seed_{seed}/{arm}/epoch_{epoch}.npz'
                raw = train_archive.read(name)
                entry = train_manifest[name]
                require(len(raw) == entry['bytes'] and digest(raw) == entry['sha256'], 'Checkpoint NPZ bytes')
                expected_entries[name] = entry
                with np.load(io.BytesIO(raw), allow_pickle=False) as data:
                    require(set(data.files) == set(WEIGHTS) | {'body/'+n for n in BODY}, 'Complete checkpoint fields')
                    weights = {n: np.asarray(data[n], np.float64) for n in WEIGHTS}
                    body = {n: np.asarray(data['body/'+n], np.float64) for n in BODY}
                for name, shape in WEIGHTS.items():
                    require(weights[name].shape == shape, 'Checkpoint weight layout')
                for name, shape in BODY.items():
                    require(body[name].shape == shape, 'Checkpoint body layout')
                models[key] = weights, body
    require(identities['forward_loader_receipt']['checkpoints'] == expected_entries, 'All 12 checkpoint identities')
    for seed in model_spec['seeds']:
        for kind in (0, 1):
            exact_arrays(models[seed, 'phase_fixed', 0][kind], models[seed, 'phase_trainable', 0][kind],
                         'Same-seed duplicate epoch-zero snapshot')
    return models, inputs


def kernel_checks(retained, protocol, original_protocol, report, models, inputs):
    real = {f'real/{seed}/{arm}/epoch_{epoch}/steps_{steps}': (32, steps, (seed, arm, epoch))
            for seed, arm, epoch in models for steps in protocol['real_kernel']['steps']}
    synthetic = {f'synthetic/{body}/steps_{steps}': (8, steps, None)
                 for body in protocol['synthetic_kernel']['bodies'] for steps in protocol['synthetic_kernel']['steps']}
    require(len(real) == len(report['real']) == 48 and len(synthetic) == len(report['synthetic']) == 16,
            'Complete kernel report sizes')
    require({r['case'] for r in report['real']} == set(real)
            and {r['case'] for r in report['synthetic']} == set(synthetic), 'Kernel report identities')
    results = []
    for case, (n, t, key) in (real | synthetic).items():
        field_names = (BATCH_FIELDS if key else TRACE_FIELDS) | {'body/'+k for k in BODY}
        forward = retained.get(case+'/forward')
        require(set(forward) == field_names, 'Full forward trace: '+case)
        if key:
            for role in ('reference', 'candidate'):
                values = retained.get(case+'/forward', role)
                exact_arrays({'x': values['x']}, {'x': inputs['x'][:32]}, 'Actual real-case training prefix')
                exact_arrays({k: values['body/'+k] for k in BODY}, models[key][1], 'Saved original body')
        checks = {'forward': compare_case(forward, retained.arrays, original_protocol['tolerances'])}
        seed = retained.get(case+'/seeds', 'reference')
        exact_arrays(seed, seeds(t, n), 'Predeclared primitive seeds')
        for kind in ('original_forward', 'same_trace'):
            name = case+'/adjoint/'+kind
            checks[kind] = retained.compare(name, protocol['tolerances'][kind], aggregate=True)
            for role in ('reference', 'candidate'):
                arrays = retained.get(name, role)
                require_adjoint_shapes(arrays, n, t)
                if t == 0:
                    require(np.array_equal(arrays['initial'], seed['terminal'])
                            and all(np.all(v == 0) for k, v in arrays.items() if k != 'initial'),
                            'Primitive zero-time identity')
        results.append(dict(case=case, passed=all(v['passed'] for v in checks.values()), comparisons=checks))
    require(len(report['bridge']) == 48
            and {r['case'] for r in report['bridge']} == {'bridge/'+k for k in real}, 'All bridge cases')
    shapes = {'loss': (1,), 'inputs': (32, 128), 'encoder_initial_cotangent_l2': (1,)}
    shapes.update({'weights/'+k: shape for k, shape in WEIGHTS.items()})
    shapes.update({'body/'+k: BODY[k] for k in ACTIVE})
    bridge = []
    for case in real:
        name = 'bridge/'+case
        for role in ('reference', 'candidate'):
            arrays = retained.get(name, role)
            require(set(arrays) == set(shapes), 'Full bridge gradient set')
            require(all(arrays[k].shape == shape and arrays[k].dtype == np.dtype('float64')
                        for k, shape in shapes.items()), 'Complete bridge gradient layouts')
        bridge.append(dict(case=name, **retained.compare(name, protocol['tolerances']['bridge'])))
    return results, bridge


def structure_checks(retained, protocol, report, models):
    require(len(report['models']) == 12, 'Structural model count')
    checks = ('repeat', 'zero_seed', 'row1_only', 'permutation', 'row_composition', 'time_composition', 'zero_time')
    operands = ['forward', 'seeds', 'row1_seeds', 'reversed_forward', 'reversed_seeds', 'reversed_raw',
                'late_forward', 'early_forward', 'late_seeds', 'early_seeds', 'late_adjoint', 'early_adjoint',
                'zero_time_forward']
    operands += [f'row_split_{i}/{name}' for i in (0, 1) for name in ('forward', 'seeds', 'adjoint')]
    expected = {'structure/'+'/'.join(map(str, key)) for key in models}
    require({r['case'] for r in report['models']} == expected, 'Structural model identity')
    results = []
    for row in report['models']:
        prefix = row['case']
        require(len(row['checks']) == 7 and {r['case'] for r in row['checks']}
                == {prefix+'/'+k for k in checks}, 'Structural check coverage')
        require(len(row['invalid']) == 21 and all(r['passed'] for r in row['invalid']),
                'Recorded 21 rejection checks per model')
        for operand in operands:
            retained.get(prefix+'/'+operand)
        one = []
        for name in checks:
            one.append(dict(case=prefix+'/'+name, **retained.compare(prefix+'/'+name,
                protocol['tolerances']['same_trace'], aggregate=True, exact=name == 'repeat')))
        zero = retained.get(prefix+'/zero_seed', 'candidate')
        require(all(np.all(v == 0) for v in zero.values()), 'Zero seeds exact zero')
        isolated = retained.get(prefix+'/row1_only', 'candidate')
        require(all(np.all(v[:, [0, 2, 3]] == 0) if name == 'inputs' else np.all(v[[0, 2, 3]] == 0)
                    for name, v in isolated.items() if not name.startswith('parameters/')), 'Exact independent rows')
        reversed_raw = retained.get(prefix+'/reversed_raw', 'candidate')
        inverse = {name: value if name.startswith('parameters/') else
                   np.flip(value, axis=1 if name == 'inputs' else 0) for name, value in reversed_raw.items()}
        exact_arrays(retained.get(prefix+'/permutation', 'candidate'), inverse, 'Saved inverse permutation')
        zero_time = retained.get(prefix+'/zero_time', 'candidate')
        expected_seeds = retained.get(prefix+'/seeds', 'reference')
        exact_arrays(expected_seeds, seeds(4, 4), 'Structural fixed seeds')
        require(np.array_equal(zero_time['initial'], expected_seeds['terminal'])
                and all(np.all(v == 0) for k, v in zero_time.items() if k != 'initial'), 'Structural T=0')
        early = retained.get(prefix+'/early_adjoint', 'candidate')
        late = retained.get(prefix+'/late_adjoint', 'candidate')
        saved = retained.get(prefix+'/time_composition', 'candidate')
        combined = {'initial': early['initial'], 'inputs': np.concatenate((early['inputs'], late['inputs']))}
        combined.update({name: early[name]+late[name] for name in early if name.startswith(('parameters/', 'per_sample/'))})
        exact_arrays(saved, combined, 'Saved time composition arithmetic')
        early_seed = retained.get(prefix+'/early_seeds', 'reference')
        require(np.array_equal(early_seed['terminal'], late['initial']), 'Time boundary cotangent wiring')
        parts = [retained.get(prefix+f'/row_split_{i}/adjoint', 'candidate') for i in (0, 1)]
        combined = {name: (parts[0][name]+parts[1][name] if name.startswith('parameters/')
            else np.concatenate([p[name] for p in parts], axis=1 if name == 'inputs' else 0)) for name in parts[0]}
        exact_arrays(retained.get(prefix+'/row_composition', 'candidate'), combined, 'Saved row composition arithmetic')
        results.append(dict(case=prefix, passed=all(r['passed'] for r in one), comparisons=one))
    return results


def audit(args):
    raw = args.archive.read_bytes()
    require(digest(raw) == args.sha256, 'Outer archive SHA')
    archive = read_zip(raw)
    manifest = json.loads(archive.read('FILE_MANIFEST.json'))['files']
    require(set(archive.namelist()) == set(manifest) | {'FILE_MANIFEST.json'}, 'Complete outer manifest')
    for name, entry in manifest.items():
        body = archive.read(name)
        require(len(body) == entry['bytes'] and digest(body) == entry['sha256'], 'Outer file: '+name)
    source_manifest_raw = archive.read('candidate_source/VJP_SOURCE_MANIFEST.json')
    require(digest(source_manifest_raw) == MANIFEST_SHA, 'Public source closure')
    source_manifest = json.loads(source_manifest_raw)['files']
    hashes = {'VJP_SOURCE_MANIFEST.json': MANIFEST_SHA}
    for name, entry in source_manifest.items():
        body = archive.read('candidate_source/'+name)
        require(len(body) == entry['bytes'] and digest(body) == entry['sha256'], 'Frozen source: '+name)
        hashes[name] = entry['sha256']
    protocol_raw = archive.read('candidate_source/VJP_QUALIFICATION_PROTOCOL.json')
    require(digest(protocol_raw) == PROTOCOL_SHA, 'Original VJP protocol')
    protocol = json.loads(protocol_raw)
    original_protocol = json.loads(archive.read('candidate_source/QUALIFICATION_PROTOCOL.json'))
    run = json.loads(archive.read('RUN_RECEIPT.json'))
    require(run['source_sha256'] == hashes and run['source_manifest_sha256'] == MANIFEST_SHA, 'Execution source seal')
    require(run['benchmark_requested'] is False, 'This audit covers qualification without a benchmark')
    ids = json.loads(archive.read('INPUT_IDENTITIES.json'))
    require(ids['protocol_sha256'] == PROTOCOL_SHA and ids['decoded_data_keys'] == ['x', 'id', 'target', 'label'],
            'Derivative-only data scope')
    for name, entry in ids['forward_loader_receipt']['sources'].items():
        raw_source = archive.read(name.replace('parent/', 'parent_source/', 1))
        require(len(raw_source) == entry['bytes'] and digest(raw_source) == entry['sha256'], 'Parent source bytes')
    require(digest(archive.read('parent_source/bridge.py')) == protocol['parent_bridge_sha256'], 'Parent bridge pin')
    for name, expected in protocol['reference_sha256'].items():
        require(digest(archive.read('reference/'+name)) == expected, 'Physical source pin')
    models, inputs = read_source_data(args.training_archive, args.original_archive, protocol, ids)
    cases, arrays = reconstruct_arrays(archive.read('ARRAYS.zip'))
    retained = Retained(cases, arrays)
    exact_arrays(retained.get('fixed_inputs', 'reference'), inputs, 'Full retained input prefixes')
    require(ids['selected_ids'] == inputs['id'].tolist(), 'Selected IDs')
    results = json.loads(archive.read('KERNEL_BRIDGE_RESULTS.json'))
    structures = json.loads(archive.read('STRUCTURAL_RESULTS.json'))
    differences = json.loads(archive.read('FINITE_DIFFERENCE_RESULTS.json'))
    kernel, bridge = kernel_checks(retained, protocol, original_protocol, results, models, inputs)
    structural = structure_checks(retained, protocol, structures, models)
    fd = finite_differences(retained, differences, protocol, models, inputs)
    require(retained.used == set(cases), 'Unknown or unaudited logical cases: '+str(sorted(set(cases)-retained.used)[:20]))
    numeric_pass = all(r['passed'] for r in kernel+bridge+structural+fd)
    recorded_pass = all(run.get(k) is True for k in ('completed', 'passed', 'qualification_passed', 'source_unchanged',
        'input_identities_unchanged', 'input_identities_unchanged_at_exit', 'physical_configuration_unchanged_at_exit'))
    recorded_pass &= all(r['passed'] for r in (results, structures, differences))
    return dict(schema='hepta.ndu.hcsn-vjp.independent-artifact-audit.v1', passed=numeric_pass and recorded_pass,
        independent_numeric_passed=numeric_pass, recorded_run_passed=recorded_pass,
        archive_sha256=args.sha256, archive_bytes=len(raw), outer_files=len(manifest),
        source_manifest_sha256=MANIFEST_SHA, logical_cases=len(cases), array_objects=len(arrays),
        reconstructed_unique_array_bytes=sum(a.nbytes for a in arrays.values()),
        kernel_cases=64, bridge_cases=48, structural_models=12, recorded_rejections=252,
        finite_difference_directions=204, finite_difference_objectives_recomputed=816,
        kernel_comparisons=kernel, bridge_comparisons=bridge, structural_comparisons=structural,
        finite_differences=fd,
        scope='Independent full byte reconstruction, pinned source/input/checkpoint identity, original frozen tolerances, all FD objective arithmetic/directions/dot products/stencils, retained branch equality and structural composition arithmetic.',
        not_replayed=['physical trajectories', 'reverse differentiation', 'small-series branch classification from physical parameters',
                     'configuration rejection operations', 'immutability operations', 'wall/CPU timing'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'training-archive', 'original-archive', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    try:
        result = audit(args)
    except Exception as error:
        result = dict(schema='hepta.ndu.hcsn-vjp.independent-artifact-audit.v1', passed=False,
                      error_type=type(error).__name__, error=str(error))
    root = Path(__file__).parent
    result['checker_source_sha256'] = {name: digest((root/name).read_bytes()) for name in
        ('audit_forward_artifact.py', 'audit_vjp_numeric.py', 'audit_vjp_artifact.py')}
    with args.output.open('x') as output:
        json.dump(result, output, indent=2, sort_keys=True, allow_nan=False)
        output.write('\n')
    large = ('kernel_comparisons', 'bridge_comparisons', 'structural_comparisons', 'finite_differences')
    print(json.dumps({k: v for k, v in result.items() if k not in large}, sort_keys=True))
    if not result['passed']:
        raise SystemExit(1)
