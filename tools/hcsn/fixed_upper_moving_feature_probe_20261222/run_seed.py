"""Sealed fixed-body moving-feature probe; four new heads and three saved baselines."""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import json
from pathlib import Path
import platform
import re
import time
import zipfile
import numpy as np
import scipy
import mpmath

from assembly import (HERE, BASE, ARMS, KEYS, Budget, BudgetExpired, Ledger, make_network,
                      initialize, extract, design, standardize, feature_diagnostics,
                      geometry_diagnostics, array_identity, pack_trace, last_retained_head)
from prepare import ensure, sha, load_data
from readout import Head, newton, classification
import saved_baselines


def protocol():
    raw = (HERE/'PROTOCOL.json').read_bytes()
    return json.loads(raw), sha(raw)


def sources(spec):
    expected = spec['science_source_sha256']
    current = {name: sha((BASE/name).read_bytes()) for name in expected}
    ensure(current == expected, 'scientific dependency or baseline contract changed')
    return {**current, 'fixed_upper_moving_feature_probe_20261222/PROTOCOL.json':
            sha((HERE/'PROTOCOL.json').read_bytes())}


def score(raw, heads, parameters, data, outputs, result, budget):
    for name, weights in heads.items():
        result['metrics'][name] = {}
        for split in ('fit', 'development'):
            budget.check()
            values = raw[split][name]
            matrix = design(values, parameters['mean_'+name], parameters['scale_'+name])
            logits = matrix@weights
            outputs[name+'_'+split+'_features'] = values
            outputs[name+'_'+split+'_logits'] = logits
            result['metrics'][name][split], _ = classification(logits, data[split+'_y'])


def diagnostics(raw, parameters, outputs, result, spec, budget):
    result['diagnostics'] = {}
    for split in ('fit', 'development'):
        result['diagnostics'][split] = {}
        for name in ARMS:
            budget.check()
            values = raw[split][name]
            matrix = design(values, parameters['mean_'+name], parameters['scale_'+name])
            result['diagnostics'][split][name] = feature_diagnostics(values, matrix)
        result['diagnostics'][split]['geometry'] = geometry_diagnostics(
            outputs['moving_'+split+'_mr_jacobians'], outputs['moving_'+split+'_states'],
            spec['network']['physics']['upper'])


def execute(seed, data_dir, out, expected_protocol_sha, frozen_commit):
    start, cpu = time.perf_counter(), time.process_time()
    spec, protocol_sha = protocol()
    ensure(spec['status'] == 'sealed_before_new_fitting', 'root must review and publish before real forward or fitting')
    ensure(protocol_sha == expected_protocol_sha, 'explicit frozen protocol identity differs')
    ensure(re.fullmatch('[0-9a-f]{40}', frozen_commit or ''), 'published commit identity required')
    ensure(seed in spec['seeds'], 'seed outside fixed protocol')
    ensure(tuple(a['name'] for a in spec['arms']) == ARMS, 'fixed arm order differs')
    source_ids = sources(spec)
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(spec['limits']['science_deadline_seconds'], start)
    ledger, trace, parameters, outputs = Ledger(), {}, {}, {}
    environment = dict(python=platform.python_version(), numpy=np.__version__,
                       scipy=scipy.__version__, mpmath=mpmath.__version__,
                       platform=platform.platform(),
                       blas_thread_environment={key: os.environ[key] for key in
                           ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')})
    result = dict(schema='hepta.hcsn.fixed-H.moving-feature-results.v1', seed=seed, status='running',
                  protocol_sha256=protocol_sha, frozen_commit=frozen_commit, source_sha256=source_ids,
                  request_id=spec['execution']['request_id_template'].format(seed=seed),
                  selected_environment_id=spec['execution']['environment_id'], environment=environment,
                  metrics={}, optimizer_status={}, body_bp_calls=0, body_updates=0,
                  newly_fitted_arms=list(ARMS), saved_baseline_arms=list(saved_baselines.NAMES),
                  interpretation=spec['interpretation'])
    try:
        for key, expected in spec['execution']['versions'].items():
            ensure(environment[key] == expected, 'selected same-host environment version differs: '+key)
        ensure(sha((data_dir/'DATA.npz').read_bytes()) == spec['data']['data_sha256'], 'data archive changed')
        ensure(sha((data_dir/'DATA_MANIFEST.json').read_bytes()) == spec['data']['manifest_sha256'],
               'data manifest changed')
        arrays, manifest = load_data(data_dir)
        result['data_manifest'] = manifest
        result['input_arrays'] = {key: array_identity(value) for key, value in arrays.items()}
        outputs.update(arrays)
        network = ledger.measured('network_construction', make_network, spec)
        body, initial, init = ledger.measured('initialization', initialize, network, seed, spec['initialization'])
        result['initialization'] = init
        result['network_configuration'] = network.configuration()
        result['frozen_body_signature'] = network.parameter_signature(body)
        parameters.update({'body_'+key+'_'+str(layer): value
                           for key in KEYS for layer, value in enumerate(body[key])})
        parameters['initial_state'] = np.stack(initial)
        body_ids = {name: array_identity(value) for name, value in parameters.items()}
        result['parameter_counts'] = dict(fixed_body=78, hidden_state_coordinates=18,
            learned_heads={a['name']: a['head_parameters'] for a in spec['arms']},
            saved_reservoir_fixed_matrix=30, saved_input_flat40_fixed_body=0)
        result['construction_cost_inverse_calls_from_qualified_source'] = 4
        fit = ledger.measured('moving_fit', extract, network, initial, arrays['fit_x'], body,
                              budget, ledger, 'moving_fit', outputs)
        designs = ledger.measured('fit_standardization', standardize, fit, parameters)
        heads = {}
        for name in ARMS:
            budget.check()
            trace[name] = {}
            heads[name] = ledger.measured(name+'_optimization', newton,
                Head(designs[name], arrays['fit_y'], parameters['prior_'+name], spec['frozen_ce']['lambda']),
                spec['frozen_ce'], trace[name], budget.check)
            parameters['head_'+name] = heads[name]
        result['all_fit_endpoints_locked_before_development'] = True
        result['fit_endpoints_lock_elapsed_seconds'] = time.perf_counter()-start
        budget.check()
        result['first_development_feature_start_elapsed_seconds'] = time.perf_counter()-start
        development = ledger.measured('moving_development', extract, network, initial,
            arrays['development_x'], body, budget, ledger, 'moving_development', outputs)
        raw = dict(fit=fit, development=development)
        ledger.measured('new_endpoint_scoring', score, raw, heads, parameters, arrays, outputs, result, budget)
        saved_raw, saved_parameters, saved_logits, saved_metrics, receipt = ledger.measured(
            'saved_baseline_validation', saved_baselines.load, seed, arrays, spec, budget)
        parameters.update({'baseline_'+key: value for key, value in saved_parameters.items()})
        outputs.update(saved_logits)
        for split in ('fit', 'development'):
            outputs.update({name+'_'+split+'_features': value for name, value in saved_raw[split].items()})
        result['metrics'].update(saved_metrics)
        result['saved_baseline_receipt'] = receipt
        ledger.measured('fixed_diagnostics', diagnostics, raw, parameters, outputs, result, spec, budget)
        ensure({name: array_identity(parameters[name]) for name in body_ids} == body_ids, 'fixed body or initial changed')
        ensure(network.parameter_signature(body) == result['frozen_body_signature'], 'fixed body signature changed')
        ensure(sources(spec) == source_ids, 'scientific source changed during run')
        result['status'] = 'completed'
    except Exception as error:
        result.update(status='budget_exhausted' if isinstance(error, BudgetExpired) else 'failed',
                      error=dict(type=type(error).__name__, message=str(error)))
        for entry in trace.values():
            if entry.get('status') == 'running':
                entry.update(status=result['status'], error=result['error'])
    finally:
        for name, entry in trace.items():
            retained = last_retained_head(entry)
            if retained is not None:
                parameters['last_retained_head_'+name] = retained
        result.update(optimizer_status={name: item.get('status') for name, item in trace.items()},
                      phases=ledger.phases, work=ledger.work,
                      compute_envelope=dict(wall_seconds=time.perf_counter()-start,
                                            cpu_seconds=time.process_time()-cpu))
        packed = pack_trace(trace, parameters)
        result['parameter_arrays'] = {key: array_identity(value) for key, value in parameters.items()}
        result['output_arrays'] = {key: array_identity(value) for key, value in outputs.items()}
        result['trace_encoding'] = spec['recording']['dense_optimizer_arrays']
        (out/'TRACE.json').write_text(json.dumps(packed, indent=2, allow_nan=False)+'\n')
        np.savez_compressed(out/'PARAMETERS.npz', **parameters)
        np.savez_compressed(out/'OUTPUTS.npz', **outputs)
        result['output_sha256'] = {name: sha((out/name).read_bytes()) for name in
                                   ('TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')}
        (out/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        names = spec['recording']['members']
        ensure(sum((out/name).stat().st_size for name in names) <= spec['limits']['artifacts_bytes'],
               'artifact budget exceeded; complete local evidence retained')
        artifact = out/spec['execution']['artifact_template'].format(seed=seed)
        with zipfile.ZipFile(artifact, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                archive.write(out/name, arcname=name)
        result['artifact_sha256'] = sha(artifact.read_bytes())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    args = parser.parse_args()
    report = execute(args.seed, args.data, args.out, args.protocol_sha256, args.frozen_commit)
    print(json.dumps({key: report.get(key) for key in ('seed', 'status', 'error', 'artifact_sha256')}))
    raise SystemExit(0 if report['status'] == 'completed' else 1)
