"""Read-only algebra and saved-trajectory audit of the fixed phase pilot."""
from collections import Counter
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent/'fixed_upper_pilot_20261222'
COMMIT = '584d0060d1eb6c97df0f05bbf76b2685d8fb9352'
PROTOCOL_SHA = '4befadfe60e0246ac78ab2f23a97ce3209b152a6b3f9727556907483ae834303'
RUNNER_SHA = 'ca69a31573ab403ba7345e7a03f2d456d58dd00c03d8558103ec6e11a9138920'
ENVIRONMENT_ID = 'rog-python3.14.4-numpy2.3.5-scipy1.16.3-blas1'
BASE_SHA = '6d337122126056f582d2ce80f115d33f7f740a1a6afcaf9c4933e8fcd8b25bac'
base_path = PILOT/'audit_results.py'
if hashlib.sha256(base_path.read_bytes()).hexdigest() != BASE_SHA:
    raise ValueError('independent algebra auditor identity changed')
loader = importlib.util.spec_from_file_location('phase_pilot_independent_algebra', base_path)
base = importlib.util.module_from_spec(loader)
sys.modules[loader.name] = base
loader.loader.exec_module(base)
sha, strict_json, Audit = base.sha, base.strict_json, base.Audit
ARMS = ('phase_initial', 'phase_frozen_ce_newton', 'phase_joint_adam',
        'matched_tanh_reservoir_ce_newton')
BODY = ('U_0', 'U_1', 'bias_0', 'bias_1')
MEMBERS = {'RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz'}
PHASES = {'phase_initial_fit', 'phase_fit_standardization', 'reservoir_fit',
          'reservoir_fit_standardization', 'phase_frozen_ce_newton_optimization',
          'matched_tanh_reservoir_ce_newton_optimization', 'joint_optimization',
          'phase_joint_fit', 'phase_initial_development', 'phase_joint_development',
          'reservoir_development', 'endpoint_scoring'}


def initializer(seed, spec):
    rng = np.random.Generator(np.random.PCG64(seed))
    body = {}
    for layer, previous in enumerate((5, 3)):
        matrix = rng.standard_normal((3, previous))*(.2/math.sqrt(previous))
        noise = rng.standard_normal(3)
        reference = np.zeros(previous) if layer == 0 else np.array([.3, .3, .3])
        body[f'U_{layer}'] = matrix
        body[f'bias_{layer}'] = spec['network']['critical_input']-matrix@reference+.05*noise
    head = .05*rng.standard_normal((7, 10))
    reservoir = np.random.Generator(np.random.PCG64(seed+10000)).standard_normal((6, 5))/math.sqrt(5)
    return body, head, reservoir


def initialization(audit, seed, parameters, outputs, data, result, spec, complete):
    body, head, matrix = initializer(seed, spec)
    expected = {**{'body0_'+k: v for k, v in body.items()}, 'head0': head,
                'head_phase_initial': head, 'initial_state': np.full((2, 3, 2), -.2),
                'reservoir_B': matrix}
    for name, value in expected.items():
        if name in parameters:
            audit.close('initial/'+name, parameters[name], value)
    for name, value in data.items():
        if name in outputs:
            audit.require('data/'+name, np.array_equal(outputs[name], value))
    if 'input_arrays' in result or complete:
        ids = {k: dict(shape=list(a.shape), dtype=str(a.dtype),
                       sha256=sha(np.ascontiguousarray(a).tobytes())) for k, a in data.items()}
        audit.require('data/array_identities', result.get('input_arrays') == ids)
    for split in ('fit', 'development'):
        name = 'reservoir_'+split
        if name+'_history' not in outputs:
            continue
        history, rows = outputs[name+'_history'], len(data[split+'_x'])
        audit.require(name+'/history_shape', history.ndim == 3 and
                      history.shape[0] == rows and history.shape[2] == 6 and 0 <= history.shape[1] <= 8)
        state, expected_history = np.zeros((rows, 6)), []
        for t in range(history.shape[1]):
            state = .5*state+.5*np.tanh(np.einsum('ni,ji->nj', data[split+'_x'][:, t], matrix)+.2*state)
            expected_history.append(state.copy())
        independent = np.stack(expected_history, axis=1) if expected_history else np.empty((rows, 0, 6))
        audit.close(name+'/recurrence', history, independent)
        if complete:
            audit.require(name+'/complete_history', history.shape[1] == 8)
        if name+'_features' in outputs:
            audit.require(name+'/feature_available', history.shape[1] == 8)
            audit.close(name+'/final_features', outputs[name+'_features'], history[:, -1])
    return dict(phase='conditional on retained states/channels; no neural physics replay',
                reservoir='full retained recurrence recomputed without fitting')


def trajectories(audit, outputs, data, complete):
    for source in ('phase_initial', 'phase_joint'):
        for split in ('fit', 'development'):
            key = source+'_'+split
            names = [key+'_'+kind for kind in ('states', 'channels', 'features')]
            if not any(name in outputs for name in names):
                continue
            audit.require(key+'/trajectory_triplet', all(name in outputs for name in names))
            states, channels, features = [outputs[name] for name in names]
            rows = len(features)
            expected_rows = len(data[split+'_x'])
            audit.require(key+'/rows', rows == expected_rows if complete else rows <= expected_rows)
            audit.require(key+'/shapes', states.shape == (rows, 9, 2, 3, 2)
                          and channels.shape == (rows, 8, 2, 3, 2) and features.shape == (rows, 6))
            audit.close(key+'/fixed_initial', states[:, 0], np.full((rows, 2, 3, 2), -.2))
            audit.close(key+'/final_observation', features, channels[:, -1, -1].reshape(rows, 6))
    return 'State and channel values are retained trajectory inputs, not independently re-integrated.'


def standardization(audit, parameters, outputs):
    for source, prefix in (('phase_initial', 'phase'), ('reservoir', 'reservoir')):
        mean_key, scale_key = prefix+'_mean', prefix+'_scale'
        if mean_key not in parameters and scale_key not in parameters:
            continue
        raw = outputs[source+'_fit_features']
        audit.require(prefix+'/fit_rows', raw.shape == (128, 6))
        audit.close(prefix+'/mean', parameters[mean_key], raw.mean(axis=0))
        audit.close(prefix+'/scale', parameters[scale_key], np.maximum(raw.std(axis=0, ddof=0), 1e-4))


def predictions(audit, parameters, outputs, result, data):
    recomputed, missing = {}, []
    for arm in ARMS:
        source = ('reservoir' if arm.startswith('matched_') else
                  'phase_joint' if arm == 'phase_joint_adam' else 'phase_initial')
        prefix = 'reservoir' if source == 'reservoir' else 'phase'
        recomputed[arm] = {}
        for split in ('fit', 'development'):
            key = arm+'_'+split+'_logits'
            if key not in outputs:
                missing.append(key)
                continue
            z = base.design(outputs[source+'_'+split+'_features'],
                            parameters[prefix+'_mean'], parameters[prefix+'_scale'])
            logits = z@parameters['head_'+arm]
            audit.close('logits/'+key, outputs[key], logits)
            recomputed[arm][split] = base.metrics(logits, data[split+'_y'])[0]
            base.check_values(audit, 'metrics/'+key, result['metrics'][arm][split], recomputed[arm][split])
    return dict(recomputed=recomputed, missing=missing)


def newton_arm(audit, arm, trace, parameters, outputs, data, settings):
    source = 'reservoir' if arm.startswith('matched_') else 'phase_initial'
    prefix = 'reservoir' if source == 'reservoir' else 'phase'
    z = base.design(outputs[source+'_fit_features'], parameters[prefix+'_mean'], parameters[prefix+'_scale'])
    return base.audit_newton(audit, trace, z, data['fit_y'], parameters['head0'],
                             parameters.get('head_'+arm), settings)


def adam(audit, trace, seed, parameters, data, settings):
    aliases = dict(parameters)
    aliases['head_hcsn_initial'] = parameters['head0']
    if 'head_phase_joint_adam' in parameters:
        aliases['head_hcsn_joint_adam'] = parameters['head_phase_joint_adam']
    return base.audit_adam(audit, trace, seed, aliases, data, settings)


def durations(audit, result):
    phases, envelope = result['phases'], result['compute_envelope']
    complete = result['status'] == 'completed'
    audit.require('timing/phase_names', set(phases) == PHASES if complete else set(phases) <= PHASES)
    for clock in ('wall_seconds', 'cpu_seconds'):
        total = float(envelope[clock])
        values = [float(p[clock]) for p in phases.values()]
        audit.require('timing/envelope/'+clock, math.isfinite(total) and total >= 0)
        audit.require('timing/phases/'+clock, all(math.isfinite(v) and v >= 0 for v in values))
        audit.require('timing/sum/'+clock, math.fsum(values) <= total+1e-6*(1+total))
    if complete:
        lock, first = (result[k] for k in ('fit_endpoints_lock_elapsed_seconds',
                                          'first_development_feature_start_elapsed_seconds'))
        audit.require('timing/recorded_lock', math.isfinite(lock) and math.isfinite(first)
                      and 0 <= lock <= first <= envelope['wall_seconds'])
    return 'Durations and recorded lock times do not independently attest execution order.'


def configuration(audit, result, spec):
    cfg = spec['network']
    cell = dict(profile='hepta.hcsn.fixed-H.two-state-call-risk-phase.research.v1',
                physics=cfg['physics'], boundary=cfg['boundary'], restoring=cfg['restoring'],
                damping=cfg['damping'], epsilon=cfg['epsilon'], gamma=cfg['gamma'],
                extension='endpoint constants; globally C1, generally not C2')
    expected = dict(profile=cfg['profile'], widths=cfg['widths'], input_dim=cfg['input_dim'],
                    dt=cfg['dt'], substeps=cfg['substeps'],
                    cells=[[cell for _ in range(n)] for n in cfg['widths']],
                    risk_weights=[[cfg['risk_weight']]*n for n in cfg['widths']],
                    message='lower layer current macro-step endpoint x-b; b fixed',
                    schedule='ascending layers; each layer drive held across all RK4 substeps')
    audit.require('configuration/all_physics_and_clock', result['network_configuration'] == expected)


def work_counts(audit, result, data):
    if result['status'] != 'completed':
        return 'Partial work counts retained without inferring completed calls.'
    work = result['work']
    for source in ('phase_initial', 'phase_joint'):
        for split in ('fit', 'development'):
            name, count = source+'_'+split, len(data[split+'_x'])
            expected = dict(attempted_rows=count, completed_rows=count, trainable_parameters=30,
                            cell_rhs_evaluations=768*count, scalar_channel_evaluations=816*count,
                            rk4_cell_substeps=192*count)
            audit.require('work/'+name, work[name] == expected)
    audit.require('work/joint_forward', work['joint_forward'] == dict(
        cell_rhs_evaluations=768*960, scalar_channel_evaluations=816*960,
        rk4_cell_substeps=192*960, trainable_parameters=30))
    audit.require('work/joint_reverse', work['joint_reverse'] == dict(
        cell_jacobian_transposes=768*960, new_scalar_channel_evaluations=0,
        affine_pullbacks=16*960))
    for split in ('fit', 'development'):
        audit.require('work/reservoir_'+split, work['reservoir_'+split] ==
                      dict(attempted_timesteps=8, completed_timesteps=8))


def wrapper(audit, members, seed, sources):
    value = strict_json(members['WRAPPER_FAILURE.json'])
    audit.require('wrapper/schema', value['schema'] == 'hepta.hcsn.fixed-H.phase-pilot-wrapper-failure.v1')
    audit.require('wrapper/status', value['status'] == 'wrapper_failure' and value['scientific_success'] is False)
    audit.require('wrapper/seed', value['seed'] == seed)
    audit.require('wrapper/identities', value['protocol_sha256'] == PROTOCOL_SHA and
                  value['frozen_commit'] == COMMIT and value['source_sha256'] == sources)
    audit.require('wrapper/environment', value['execution'] == dict(route='rog', environment_id=ENVIRONMENT_ID))
    for name in ('stdout', 'stderr'):
        info, log = value['logs'][name], members[name+'.log']
        audit.require('wrapper/'+name+'/bytes', info['retained_bytes'] == len(log))
        if not info['truncated']:
            audit.require('wrapper/'+name+'/whole', info['total_bytes'] == len(log) and info['sha256'] == sha(log))
        else:
            audit.require('wrapper/'+name+'/truncated', info['total_bytes'] > len(log) == 65536)
    return value


def audit_seed(path, seed, spec, sources, data, manifest):
    report = dict(seed=seed, path=str(path), status='missing', eligible_for_complete_aggregate=False)
    if not path.exists():
        return report
    audit = Audit()
    try:
        if path.stat().st_size > base.LIMIT:
            raise ValueError('archive exceeds 16 MiB')
        raw = path.read_bytes()
        report['archive_sha256'] = sha(raw)
        members = base.read_zip(raw)
        report['members'] = {k: dict(bytes=len(v), sha256=sha(v)) for k, v in members.items()}
        if set(members) == {'WRAPPER_FAILURE.json', 'stdout.log', 'stderr.log'}:
            report.update(status='wrapper_failure', wrapper=audit.section('wrapper', wrapper, members, seed, sources))
            report['audit'] = audit.report()
            return report
        audit.require('archive/four_members', set(members) == MEMBERS)
        if set(members) != MEMBERS:
            raise ValueError('scientific artifact requires exactly four named members')
        result, trace = strict_json(members['RESULTS.json']), strict_json(members['TRACE.json'])
        parameters, outputs = base.read_npz(members['PARAMETERS.npz']), base.read_npz(members['OUTPUTS.npz'])
        report.update(status=result.get('status'), result=result,
                      parameter_keys=sorted(parameters), output_keys=sorted(outputs))
        complete = result['status'] == 'completed'
        audit.require('identity/schema', result['schema'] == 'hepta.hcsn.fixed-H.phase-pilot-results.v1')
        audit.require('identity/status', result['status'] in ('completed', 'failed', 'budget_exhausted'))
        audit.require('identity/seed', result['seed'] == seed)
        audit.require('identity/protocol_commit', result['protocol_sha256'] == PROTOCOL_SHA and result['frozen_commit'] == COMMIT)
        audit.require('identity/sources', result['source_sha256'] == sources)
        audit.require('identity/request', result['request_id'] == spec['cloud']['request_id_template'].format(seed=seed))
        audit.require('identity/environment', result['execution'] == dict(route='rog', environment_id=ENVIRONMENT_ID))
        audit.require('identity/payloads', result['output_sha256'] == {k: sha(members[k]) for k in MEMBERS-{'RESULTS.json'}})
        if 'data_manifest' in result or complete:
            audit.require('identity/data_manifest', result.get('data_manifest') == manifest)
        parameter_keys = ({'body0_'+k for k in BODY} | {'body_joint_'+k for k in BODY}
            | {'head_'+arm for arm in ARMS} | {'head0', 'initial_state', 'head_joint_last_retained',
               'phase_mean', 'phase_scale', 'reservoir_mean', 'reservoir_scale', 'reservoir_B'})
        output_keys = ({split+'_'+kind for split in ('fit', 'development') for kind in ('x', 'y', 'ids')}
            | {source+'_'+split+'_'+kind for source in ('phase_initial', 'phase_joint')
               for split in ('fit', 'development') for kind in ('features', 'states', 'channels')}
            | {'reservoir_'+split+'_'+kind for split in ('fit', 'development') for kind in ('features', 'history')}
            | {arm+'_'+split+'_logits' for arm in ARMS for split in ('fit', 'development')})
        for name, actual, expected in [('parameters', set(parameters), parameter_keys),
                                      ('outputs', set(outputs), output_keys),
                                      ('trace', set(trace), set(ARMS)-{'phase_initial'})]:
            audit.require('schema/'+name, actual == expected if complete else actual <= expected,
                          dict(missing=sorted(expected-actual), unexpected=sorted(actual-expected)))
        for name, value in parameters.items():
            audit.require('dtype/parameter/'+name, value.dtype == np.dtype('float64'))
        for name, value in outputs.items():
            expected = 'int64' if name.endswith(('_ids', '_y')) else 'float64'
            audit.require('dtype/output/'+name, value.dtype == np.dtype(expected))
        audit.section('initialization', initialization, seed, parameters, outputs, data, result, spec, complete)
        audit.section('trajectories', trajectories, outputs, data, complete)
        audit.section('standardization', standardization, parameters, outputs)
        prediction = audit.section('predictions', predictions, parameters, outputs, result, data)
        if prediction:
            report['recomputed_metrics'] = prediction['recomputed']
        for arm in ('phase_frozen_ce_newton', 'matched_tanh_reservoir_ce_newton'):
            if arm in trace:
                audit.section(arm, newton_arm, arm, trace[arm], parameters, outputs, data, spec['frozen_ce'])
        if 'phase_joint_adam' in trace:
            audit.section('adam', adam, trace['phase_joint_adam'], seed, parameters, data, spec['joint'])
        if 'network_configuration' in result or complete:
            audit.section('configuration', configuration, result, spec)
        audit.section('durations', durations, result)
        audit.section('work_counts', work_counts, result, data)
        if complete:
            audit.require('complete/all_predictions', prediction is not None and not prediction['missing'])
            audit.require('complete/endpoint_lock', result.get('all_fit_endpoints_locked_before_development') is True)
            audit.require('complete/parameter_count', result['parameters'] ==
                dict(body=30, head=70, body_shapes={'U_0': [3, 5], 'bias_0': [3], 'U_1': [3, 3], 'bias_1': [3]}))
            audit.require('complete/optimizer_status', result['optimizer_status'] ==
                          {k: v['status'] for k, v in trace.items()})
            audit.require('complete/environment_threads', set(result['environment']['blas_thread_environment'].values()) == {'1'})
        report['eligible_for_complete_aggregate'] = complete and not audit.errors
    except Exception as error:
        audit.errors.append(dict(check='archive_processing', exception=type(error).__name__, detail=str(error)))
        if report['status'] == 'missing':
            report['status'] = 'unreadable'
    report['audit'] = audit.report()
    return report


def run(results):
    raw = (HERE/'PROTOCOL.json').read_bytes()
    spec = strict_json(raw)
    if sha(raw) != PROTOCOL_SHA or spec['status'] != 'sealed_before_new_fitting':
        raise ValueError('local protocol differs from the pinned sealed protocol')
    if tuple(spec['seeds']) != base.SEEDS or tuple(spec['arms']) != ARMS:
        raise ValueError('fixed five-seed/four-arm contract changed')
    if sha((HERE/'run_seed.py').read_bytes()) != RUNNER_SHA:
        raise ValueError('runner identity differs from the frozen source')
    source_ids = {**spec['dependencies'], 'fixed_upper_phase_pilot_20261222/PROTOCOL.json': PROTOCOL_SHA,
                  'fixed_upper_phase_pilot_20261222/run_seed.py': RUNNER_SHA}
    data_raw, manifest_raw = (PILOT/'data/DATA.npz').read_bytes(), (PILOT/'data/DATA_MANIFEST.json').read_bytes()
    if sha(data_raw) != base.DATA_SHA or sha(manifest_raw) != base.MANIFEST_SHA:
        raise ValueError('pinned original data identity differs')
    data, manifest = base.read_npz(data_raw), strict_json(manifest_raw)
    reports = [audit_seed(results/('PHASE_SEED_'+str(seed)+'.zip'), seed, spec, source_ids, data, manifest)
               for seed in base.SEEDS]
    return dict(schema='hepta.hcsn.fixed-H.phase-pilot-audit.v1',
        created_utc=datetime.now(timezone.utc).isoformat(), auditor_sha256=sha(Path(__file__).read_bytes()),
        base_auditor_sha256=BASE_SHA, protocol_sha256=PROTOCOL_SHA, frozen_commit=COMMIT,
        runner_sha256=RUNNER_SHA, execution=dict(route='rog', environment_id=ENVIRONMENT_ID),
        local_scientific_sources_match={name: (HERE.parent/name).is_file() and
            sha((HERE.parent/name).read_bytes()) == digest for name, digest in source_ids.items()},
        data_sha256=base.DATA_SHA, data_manifest_sha256=base.MANIFEST_SHA,
        status_counts=dict(Counter(r['status'] for r in reports)), seeds=reports,
        aggregate=base.aggregate(reports, list(ARMS)),
        scope=dict(fitting_performed=False, physics_replayed=False, bp_replayed=False,
            phase='conditional on saved trajectory/state/channel values; source hashes are not execution attestation',
            reservoir='full retained recurrence independently recomputed',
            head='independent logaddexp CE, gradients, Kronecker Hessian, linear residuals and Armijo',
            adam='full PCG64 batches/global clip/moment/update replay using saved gradients',
            timing='durations do not attest execution order; different-host times are not directly comparable'),
        interpretation=spec['interpretation'])


def self_check():
    spec = strict_json((HERE/'PROTOCOL.json').read_bytes())
    body, head, _ = initializer(87321, spec)
    parameters = {**{'body0_'+k: v for k, v in body.items()},
                  **{'body_joint_'+k: v for k, v in body.items()},
                  'head0': head, 'head_phase_joint_adam': head,
                  'head_joint_last_retained': head}
    trace = dict(initial_body={k: v.tolist() for k, v in body.items()}, initial_head=head.tolist(),
                 updates=[], status='fixed_budget_completed')
    audit = Audit()
    adam(audit, trace, 87321, parameters, {'fit_ids': np.arange(128)},
         {**spec['joint'], 'updates': 0})
    if audit.errors or sum(v.size for v in body.values()) != 30 or head.size != 70:
        raise AssertionError(audit.errors)
    fake_parameters = dict(phase_mean=np.zeros(6), phase_scale=np.ones(6),
                           reservoir_mean=np.zeros(6), reservoir_scale=np.ones(6))
    fake_parameters.update({'head_'+arm: np.zeros((7, 10)) for arm in ARMS})
    fake_outputs = {source+'_'+split+'_features': np.zeros((2, 6))
                    for source in ('phase_initial', 'phase_joint', 'reservoir')
                    for split in ('fit', 'development')}
    fake_outputs.update({arm+'_'+split+'_logits': np.zeros((2, 10))
                         for arm in ARMS for split in ('fit', 'development')})
    uniform = dict(mean_ce=math.log(10), sum_ce=2*math.log(10), correct=1, rows=2, accuracy=.5)
    fake_result = dict(metrics={arm: {split: dict(uniform) for split in ('fit', 'development')} for arm in ARMS})
    predicted = predictions(audit, fake_parameters, fake_outputs, fake_result,
                            {'fit_y': np.array([0, 1]), 'development_y': np.array([0, 1])})
    if audit.errors or predicted['missing']:
        raise AssertionError(audit.errors)
    return dict(status='passed', adapter_checks=audit.checks, body_coordinates=30, head_coordinates=70,
                real_data_read=False, physics_replayed=False, bp_replayed=False, fitting_performed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=HERE/'results')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        print(json.dumps(self_check(), indent=2))
    else:
        if args.output is None:
            raise ValueError('a fresh output path is required')
        result = run(args.results)
        with args.output.open('x') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write('\n')
        print(json.dumps(dict(status_counts=result['status_counts'],
            verified_complete_seeds=result['aggregate']['verified_complete_seeds'],
            complete=result['aggregate']['complete_five_seed_aggregate'])))
        raise SystemExit(any(not row.get('audit', {}).get('passed', True) for row in result['seeds']))
