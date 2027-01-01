"""Fixed-body history representation probe; real fitting requires a sealed protocol."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
import importlib.util
import json
import math
from pathlib import Path
import platform
import re
import sys
import time
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/'fixed_upper_pilot_20261222'
sys.path.insert(0, str(PILOT))
from prepare import ensure, load_data, sha
from readout import Head, classification, newton

# Import the frozen initializer under a distinct name: this file is also run_seed.py.
_import_spec = importlib.util.spec_from_file_location('hcsn_frozen_pilot_runner_20261222', PILOT/'run_seed.py')
pilot = importlib.util.module_from_spec(_import_spec)
_import_spec.loader.exec_module(pilot)

FROZEN_SOURCE_IDS = {
    'fixed_upper_cost_20261222/fixed_upper.py': '7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3',
    'fixed_upper_cost_20261222/coupled.py': 'defd77da6fd2e5b01ec64eae5684bef5dee7fc3f1fb4088d61c0b917ea0339eb',
    'fixed_upper_temporal_20261222/temporal.py': 'e38177df93e32522774393d252a81ece313314dda2e6af9e6b72e3a30b9f3e93',
    'fixed_upper_closed_loop_20261222/closed_loop.py': '2de7e5ce765441ba11c8c9ee9a001998c3372f845a854685a529bb99e4dbc2a7',
    'fixed_upper_pilot_20261222/prepare.py': '4d555ab28145e56427cd1e5037e3c6d1182b9b8f6ee8d70e6d466551140c7f0c',
    'fixed_upper_pilot_20261222/readout.py': '23fd628d9e8e73eece05e0e10ce29e973a1609721947f8eb211c200959725410',
    'fixed_upper_pilot_20261222/run_seed.py': 'f1f03c31bdde933c3cc2a96889d2cada8ec86134cb1896857efce0798a5dd10e',
    'fixed_upper_pilot_20261222/PROTOCOL.json': '386c2f2fb3e8bf538934b9939c2c7e6c9a1c9435155b739077403ade588cce7f',
}


def protocol():
    raw = (HERE/'PROTOCOL.json').read_bytes()
    return json.loads(raw), sha(raw)


def sources():
    current = pilot.sources()
    ensure(current == FROZEN_SOURCE_IDS, 'a frozen pilot science dependency differs')
    return {**current, 'fixed_upper_history_probe_20261222/PROTOCOL.json': sha((HERE/'PROTOCOL.json').read_bytes()),
            'fixed_upper_history_probe_20261222/run_seed.py': sha(Path(__file__).read_bytes())}


def hcsn_history(network, inputs, body, budget, ledger, phase, outputs):
    values = []
    try:
        for index, sample in enumerate(inputs):
            budget.check()
            ledger.work.setdefault(phase, {})['attempted_rows'] = index+1
            sequence = network.run(sample, body)
            ledger.add(phase, sequence.work)
            values.append(sequence.features.copy())
            ledger.work[phase]['completed_rows'] = len(values)
    finally:
        outputs[phase] = np.asarray(values, dtype=float).reshape(len(values), inputs.shape[1], network.n, 2)
    return outputs[phase]


def reservoir_history(inputs, matrix, budget, ledger, phase, outputs):
    state, values = np.zeros((len(inputs), 6)), []
    try:
        for index in range(inputs.shape[1]):
            budget.check()
            ledger.work.setdefault(phase, {})['attempted_timesteps'] = index+1
            state = .5*state+.5*np.tanh(inputs[:, index]@matrix.T+.2*state)
            values.append(state.copy())
            ledger.work[phase]['completed_timesteps'] = len(values)
    finally:
        outputs[phase] = np.stack(values, axis=1) if values else np.empty((len(inputs), 0, 6))
    return outputs[phase]


def representations(hcsn, reservoir, inputs):
    n = len(inputs)
    ensure(hcsn.shape == (n, 8, 3, 2) and reservoir.shape == (n, 8, 6)
           and inputs.shape == (n, 8, 5), 'full eight-observation feature shapes required')
    return dict(hcsn_last6=hcsn[:, -1].reshape(n, 6), hcsn_history48=hcsn.reshape(n, 48),
                reservoir_last6=reservoir[:, -1], reservoir_history48=reservoir.reshape(n, 48),
                input_flat40=inputs.reshape(n, 40))


def standardize_fit(raw, arms, parameters):
    designs = {}
    for arm in arms:
        name, width = arm['name'], arm['features']
        values = raw[name]
        ensure(values.shape == (128, width) and np.isfinite(values).all(), 'invalid fit representation')
        mean, scale = values.mean(axis=0), np.maximum(values.std(axis=0, ddof=0), 1e-4)
        parameters['mean_'+name], parameters['scale_'+name] = mean, scale
        designs[name] = np.column_stack(((values-mean)/scale, np.ones(len(values))))
        parameters['prior_'+name] = np.zeros((width+1, 10))
    return designs


def pack_trace(value, arrays, path='trace'):
    """Replace dense numeric matrices with lossless binary64 NPZ references."""
    if isinstance(value, dict):
        return {key: pack_trace(child, arrays, path+'__'+key) for key, child in value.items()}
    if isinstance(value, list):
        if value and isinstance(value[0], list):
            matrix = np.asarray(value, dtype=np.float64)
            ensure(matrix.ndim == 2 and np.isfinite(matrix).all(), 'invalid dense trace matrix')
            ensure(path not in arrays, 'duplicate trace array name')
            arrays[path] = matrix
            return dict(npz='PARAMETERS.npz', key=path, shape=list(matrix.shape), dtype='float64')
        return [pack_trace(child, arrays, path+'__'+str(i)) for i, child in enumerate(value)]
    return value


def score(raw_fit, raw_dev, heads, parameters, arrays, outputs, result, budget):
    for name, weights in heads.items():
        result['metrics'][name] = {}
        for split, raw in (('fit', raw_fit), ('development', raw_dev)):
            budget.check()
            values = raw[name]
            mean, scale = parameters['mean_'+name], parameters['scale_'+name]
            design = np.column_stack(((values-mean)/scale, np.ones(len(values))))
            logits = design@weights
            result['metrics'][name][split], _ = classification(logits, arrays[split+'_y'])
            outputs[name+'_'+split+'_logits'] = logits


def execute(seed, data_dir, out, expected_protocol_sha, frozen_commit):
    start, cpu = time.perf_counter(), time.process_time()
    spec, protocol_sha = protocol()
    ensure(spec['status'] == 'sealed_before_new_fitting', 'root review/publication must seal this protocol before real fitting')
    ensure(protocol_sha == expected_protocol_sha, 'new probe protocol does not match the explicit frozen identity')
    ensure(isinstance(frozen_commit, str) and re.fullmatch('[0-9a-f]{40}', frozen_commit), 'published frozen commit identity required')
    ensure(seed in spec['seeds'], 'seed outside the fixed protocol')
    source_ids = sources()
    out.mkdir(parents=True, exist_ok=False)
    budget = pilot.Budget(spec['limits']['per_seed_wall_seconds']-spec['limits']['packaging_reserve_seconds'])
    ledger, trace, parameters, outputs = pilot.Ledger(), {}, {}, {}
    result = dict(schema='hepta.hcsn.fixed-H.history-probe-results.v1', seed=seed, status='running',
        frozen_commit=frozen_commit, protocol_sha256=protocol_sha, source_sha256=source_ids,
        request_id=spec['cloud']['request_id_template'].format(seed=seed),
        metrics={}, optimizer_status={}, body_bp_calls=0, interpretation=spec['interpretation'],
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=pilot.scipy.__version__,
                         mpmath=pilot.mpmath.__version__, platform=platform.platform(),
                         blas_thread_environment={k: os.environ[k] for k in
                             ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}))
    try:
        ensure(sha((data_dir/'DATA.npz').read_bytes()) == spec['data']['data_sha256'], 'probe data archive identity mismatch')
        ensure(sha((data_dir/'DATA_MANIFEST.json').read_bytes()) == spec['data']['manifest_sha256'], 'probe data manifest identity mismatch')
        arrays, manifest = load_data(data_dir)
        result['data_manifest'] = manifest
        result['input_arrays'] = {key: dict(shape=list(value.shape), dtype=str(value.dtype),
            sha256=sha(np.ascontiguousarray(value).tobytes())) for key, value in arrays.items()}
        outputs.update({key: arrays[key] for key in ('fit_y', 'fit_ids', 'development_y', 'development_ids')})
        outputs['fit_x'] = arrays['fit_x']
        cfg = spec['network']
        network = pilot.ClosedLoop(bins=cfg['bins'], delay_bins=cfg['delay_bins'],
                                  input_size=cfg['input_size'], relaxation=cfg['relaxation'])
        body, unused_head = pilot.initialize(network, seed)
        del unused_head
        parameters.update({'body0_'+key: value for key, value in body.items()})
        body_identity = {key: sha(value.tobytes()) for key, value in body.items()}
        matrix = np.random.Generator(np.random.PCG64(seed+10000)).standard_normal((6, 5))/math.sqrt(5)
        parameters['reservoir_B'] = matrix
        result['parameters'] = dict(frozen_body=sum(v.size for v in body.values()), frozen_reservoir_matrix=matrix.size,
            learned_heads={arm['name']: arm['head_parameters'] for arm in spec['arms']})
        result['setup_scalar_inverse_calls'] = network.controller.scalar_solves_total
        hf = ledger.measured('hcsn_fit_history', hcsn_history, network, arrays['fit_x'], body, budget,
                             ledger, 'hcsn_fit_history', outputs)
        rf = ledger.measured('reservoir_fit_history', reservoir_history, arrays['fit_x'], matrix, budget,
                             ledger, 'reservoir_fit_history', outputs)
        fit_raw = representations(hf, rf, arrays['fit_x'])
        designs = ledger.measured('fit_standardization', standardize_fit, fit_raw, spec['arms'], parameters)
        heads = {}
        for arm in spec['arms']:
            name = arm['name']
            budget.check()
            trace[name] = {}
            prior = parameters['prior_'+name]
            heads[name] = ledger.measured(name+'_optimization', newton,
                Head(designs[name], arrays['fit_y'], prior, spec['frozen_ce']['lambda']),
                spec['frozen_ce'], trace[name], budget.check)
            parameters['head_'+name] = heads[name]
        result['all_fit_endpoints_locked_before_development'] = True
        result['fit_endpoints_lock_elapsed_seconds'] = time.perf_counter()-start
        # No development representation, design or logit is computed above this point.
        budget.check()
        result['first_development_feature_start_elapsed_seconds'] = time.perf_counter()-start
        outputs['development_x'] = arrays['development_x']
        hd = ledger.measured('hcsn_development_history', hcsn_history, network, arrays['development_x'], body,
                             budget, ledger, 'hcsn_development_history', outputs)
        rd = ledger.measured('reservoir_development_history', reservoir_history, arrays['development_x'], matrix,
                             budget, ledger, 'reservoir_development_history', outputs)
        dev_raw = representations(hd, rd, arrays['development_x'])
        ledger.measured('endpoint_scoring', score, fit_raw, dev_raw, heads, parameters, arrays, outputs, result, budget)
        ensure({key: sha(value.tobytes()) for key, value in body.items()} == body_identity, 'fixed body changed')
        ensure(sources() == source_ids, 'science source changed during probe')
        result['status'] = 'completed'
    except Exception as error:
        result.update(status='budget_exhausted' if isinstance(error, pilot.BudgetExpired) else 'failed',
                      error=dict(type=type(error).__name__, message=str(error)))
        for entry in trace.values():
            if entry.get('status') == 'running':
                entry.update(status=result['status'], error=result['error'])
    finally:
        result.update(optimizer_status={key: value.get('status') for key, value in trace.items()},
                      phases=ledger.phases, work=ledger.work,
                      compute_envelope=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu))
        packed = pack_trace(trace, parameters)
        (out/'TRACE.json').write_text(json.dumps(packed, indent=2, allow_nan=False)+'\n')
        np.savez_compressed(out/'PARAMETERS.npz', **parameters)
        np.savez_compressed(out/'OUTPUTS.npz', **outputs)
        result['output_sha256'] = {name: sha((out/name).read_bytes()) for name in ('TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')}
        result['trace_encoding'] = spec['recording']['dense_optimizer_arrays']
        (out/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        names = spec['recording']['members']
        ensure(sum((out/name).stat().st_size for name in names) <= spec['limits']['artifacts_bytes'], 'artifact size budget exceeded; full local evidence retained')
        artifact = out/spec['cloud']['artifact_template'].format(seed=seed)
        with zipfile.ZipFile(artifact, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                archive.write(out/name, arcname=name)
        result['artifact_sha256'] = sha(artifact.read_bytes())
    return result


def synthetic_check():
    """Shape, CE derivative and trace-encoding checks; no data or physics runs."""
    spec, protocol_sha = protocol()
    source_ids = sources()
    rng = np.random.Generator(np.random.PCG64(202612225))
    h = rng.normal(size=(128, 8, 3, 2))
    r = rng.normal(size=(128, 8, 6))
    x = rng.normal(size=(128, 8, 5))
    h[:, 0, 0, 0], x[:, 0, 0] = 2., 3.
    raw = representations(h, r, x)
    parameters = {}
    designs = standardize_fit(raw, spec['arms'], parameters)
    ensure(np.array_equal(raw['hcsn_last6'], raw['hcsn_history48'][:, -6:]), 'HCSN time-major ordering mismatch')
    ensure(np.array_equal(raw['reservoir_last6'], raw['reservoir_history48'][:, -6:]), 'reservoir ordering mismatch')
    ensure(np.array_equal(raw['input_flat40'].reshape(128, 8, 5), x), 'input flatten ordering mismatch')
    ensure(parameters['scale_hcsn_history48'][0] == 1e-4 and parameters['scale_input_flat40'][0] == 1e-4,
           'constant feature floor not applied')
    labels, checks = rng.integers(0, 10, 128), []
    trace_fixture = {}
    for arm in spec['arms']:
        name = arm['name']
        design, prior = designs[name], parameters['prior_'+name]
        ensure(prior.size == arm['head_parameters'] and np.count_nonzero(prior) == 0, 'zero-head prior/parameter count mismatch')
        ensure(np.array_equal(design[:, -1], np.ones(128)), 'intercept missing')
        head = Head(design[:12], labels[:12], prior, spec['frozen_ce']['lambda'])
        weights = .05*rng.normal(size=prior.shape)
        value, probability = head.value(weights)
        gradient, hessian = head.gradient(weights, probability), head.hessian(probability)
        direction = rng.normal(size=prior.shape)
        direction /= np.linalg.norm(direction)
        step = 1e-5
        high, ph = head.value(weights+step*direction)
        low, pl = head.value(weights-step*direction)
        finite = (high['objective']-low['objective'])/(2*step)
        exact = float(np.sum(gradient*direction))
        hv_fd = (head.gradient(weights+step*direction, ph)-head.gradient(weights-step*direction, pl))/(2*step)
        hv = (hessian@direction.ravel()).reshape(weights.shape)
        ge = abs(exact-finite)/(1+abs(exact)+abs(finite))
        he = float(np.max(np.abs(hv-hv_fd)/(1+np.abs(hv)+np.abs(hv_fd))))
        ensure(max(ge, he) < 2e-7, 'synthetic finite-dimensional derivative check failed')
        checks.append(dict(arm=name, feature_shape=list(raw[name].shape), head_shape=list(prior.shape),
                           gradient_scaled_error=float(ge), hessian_vector_scaled_error=he))
        trace_fixture[name] = dict(states=[dict(weights=weights.tolist(), gradient=gradient.tolist(), objective=value['objective'])],
                                   solves=[dict(direction=direction.tolist())])
    arrays = {}
    packed = pack_trace(trace_fixture, arrays)
    def unpack(value):
        if isinstance(value, dict) and value.get('npz') == 'PARAMETERS.npz':
            a = arrays[value['key']]
            ensure(list(a.shape) == value['shape'] and str(a.dtype) == value['dtype'], 'trace reference metadata mismatch')
            return a.tolist()
        if isinstance(value, dict):
            return {key: unpack(child) for key, child in value.items()}
        if isinstance(value, list):
            return [unpack(child) for child in value]
        return value
    ensure(unpack(packed) == trace_fixture, 'dense trace encoding is not lossless')
    # A maximum-length successful line search may attempt 21 candidates per iteration.
    matrix_values = sum(arm['head_parameters'] for arm in spec['arms'])*(2*31+30+30*21)
    return dict(status='passed', protocol_sha256=protocol_sha, source_sha256=source_ids, checks=checks,
                dense_trace_roundtrip=True, maximum_trace_matrix_payload_bytes=8*matrix_values,
                real_data_read=False, physics_executed=False, fitting_performed=False, bp_performed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synthetic-check', action='store_true')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--data', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--protocol-sha256')
    parser.add_argument('--frozen-commit')
    args = parser.parse_args()
    if args.synthetic_check:
        print(json.dumps(synthetic_check(), indent=2, allow_nan=False))
    else:
        ensure(all(value is not None for value in
                   (args.seed, args.data, args.out, args.protocol_sha256, args.frozen_commit)),
               'seed, data, out, protocol SHA and frozen commit are required for real execution')
        report = execute(args.seed, args.data, args.out, args.protocol_sha256, args.frozen_commit)
        print(json.dumps({key: report.get(key) for key in ('seed', 'status', 'error', 'artifact_sha256')}))
        raise SystemExit(0 if report['status'] == 'completed' else 1)
