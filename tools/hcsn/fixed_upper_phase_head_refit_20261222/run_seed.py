"""One sealed head refit on a pinned saved joint body; zero neural evaluations."""
import os
for _thread_key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_key] = '1'
import argparse
import json
from pathlib import Path
import platform
import re
import sys
import time
import zipfile
import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_phase_pilot_20261222'))
import analysis_common as common
sys.path.insert(0, str(BASE/'fixed_upper_pilot_20261222'))
from readout import Head, classification, newton

NEW_ARM = 'phase_joint_head_refit_ce_newton'
SEEDS = (11, 29, 47, 71, 101)


class BudgetExpired(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds):
        self.until = time.perf_counter()+seconds

    def check(self):
        if time.perf_counter() >= self.until:
            raise BudgetExpired('scientific deadline reached; artifact reserve begins')


class Timings:
    def __init__(self):
        self.phases = {}

    def measure(self, label, function, *args):
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            return function(*args)
        finally:
            self.phases[label] = dict(wall_seconds=time.perf_counter()-wall,
                                     cpu_seconds=time.process_time()-cpu)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_identity(spec):
    names = [*spec['dependencies'], 'fixed_upper_phase_head_refit_20261222/PROTOCOL.json',
             'fixed_upper_phase_head_refit_20261222/run_seed.py']
    return {name: common.sha((BASE/name).read_bytes()) for name in names}


def array_identity(arrays):
    return {name: dict(shape=list(value.shape), dtype=str(value.dtype),
        sha256=common.sha(np.ascontiguousarray(value).tobytes())) for name, value in arrays.items()}


def design(features, parameters):
    mean, scale = parameters['phase_mean'], parameters['phase_scale']
    require(mean.shape == (6,) and scale.shape == (6,) and np.all(scale > 0), 'saved scale shape or sign')
    require(features.ndim == 2 and features.shape[1] == 6, 'saved feature width')
    return np.column_stack(((features-mean)/scale, np.ones(len(features))))


def fit_problem(parameters, outputs, settings):
    prior = parameters['head0']
    require(prior.shape == (7, 10), 'saved prior shape')
    features, labels = outputs['phase_joint_fit_features'], outputs['fit_y']
    require(features.shape == (128, 6) and labels.shape == (128,), 'fixed fit shape')
    return Head(design(features, parameters), labels, prior, settings['lambda'])


def retain_source(saved, parameters, outputs):
    original_parameters, original_outputs = saved['parameters'], saved['outputs']
    body_names = sorted(k for k in original_parameters if k.startswith(('body0_', 'body_joint_')))
    for name in body_names+['head0', 'head_phase_joint_adam', 'head_phase_frozen_ce_newton',
                            'phase_mean', 'phase_scale', 'initial_state']:
        parameters[name] = original_parameters[name].copy()
    for name in ('fit_x', 'fit_y', 'fit_ids', 'development_x', 'development_y', 'development_ids'):
        outputs[name] = original_outputs[name].copy()
    for source in ('phase_initial', 'phase_joint'):
        for split in ('fit', 'development'):
            name = source+'_'+split+'_features'
            outputs[name] = original_outputs[name].copy()
    for arm in ('phase_joint_adam', 'phase_frozen_ce_newton'):
        for split in ('fit', 'development'):
            name = arm+'_'+split+'_logits'
            outputs[name] = original_outputs[name].copy()


def last_retained_head(trace):
    accepted = [row for row in trace.get('trials', []) if row.get('accepted')]
    if accepted:
        return np.asarray(accepted[-1]['weights'], dtype=float)
    if trace.get('states'):
        return np.asarray(trace['states'][-1]['weights'], dtype=float)
    return None


def endpoint_score(parameters, outputs):
    metrics = {}
    for arm, feature_source, head_name in (
        ('saved_phase_joint_adam', 'phase_joint', 'head_phase_joint_adam'),
        (NEW_ARM, 'phase_joint', 'head_'+NEW_ARM),
        ('saved_phase_frozen_ce_newton', 'phase_initial', 'head_phase_frozen_ce_newton')):
        metrics[arm] = {}
        for split in ('fit', 'development'):
            z = design(outputs[feature_source+'_'+split+'_features'], parameters)
            logits = z@parameters[head_name]
            if arm.startswith('saved_'):
                original_name = arm[len('saved_'):]+'_'+split+'_logits'
                require(np.allclose(logits, outputs[original_name], atol=2e-12, rtol=2e-12),
                        'saved comparator logits differ')
            else:
                outputs[arm+'_'+split+'_logits'] = logits
            metrics[arm][split] = classification(logits, outputs[split+'_y'])[0]
    return metrics


def execute(seed, out, protocol_sha256, frozen_commit, environment_id):
    start, cpu = time.perf_counter(), time.process_time()
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    spec = common.base.strict_json(protocol_raw)
    require(common.sha(protocol_raw) == protocol_sha256, 'explicit new protocol digest differs')
    require(spec['status'] == 'sealed_before_new_fitting', 'candidate cannot fit a real seed')
    require(re.fullmatch(r'[0-9a-f]{40}', frozen_commit) is not None, 'explicit frozen commit required')
    require(seed in SEEDS and spec['seeds'] == list(SEEDS), 'fixed seed set differs')
    require(environment_id == spec['transport']['environment_id'], 'sealed environment differs')
    require(spec['transport']['selected_route'] == 'rog', 'sealed route differs')
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(spec['limits']['per_seed_wall_seconds']-spec['limits']['packaging_reserve_seconds'])
    timings, trace, parameters, outputs = Timings(), {}, {}, {}
    source_ids = source_identity(spec)
    result = dict(schema='hepta.hcsn.fixed-H.phase-head-refit-results.v1',
        seed=seed, status='running', protocol_sha256=protocol_sha256, frozen_commit=frozen_commit,
        request_id=spec['request']['id_template'].format(seed=seed), source_sha256=source_ids,
        execution=dict(route='rog', environment_id=environment_id),
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
            blas_thread_environment={key: os.environ[key] for key in
                ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')}),
        original_experiment=spec['source_experiment'], development_exposed=True,
        work=dict(neural_forward=0, neural_reverse=0, body_parameter_updates=0),
        metrics={}, interpretation=spec['interpretation'])
    model = None
    try:
        require(all(source_ids[name] == digest for name, digest in spec['dependencies'].items()),
                'frozen dependency changed')
        budget.check()
        saved = timings.measure('source_validation', common.load_seed, seed)
        require(saved['artifact_sha256'] == spec['source_experiment']['artifacts'][str(seed)],
                'original trained artifact differs')
        result.update(original_artifact_sha256=saved['artifact_sha256'],
                      original_input_arrays=saved['result']['input_arrays'],
                      original_data_manifest=saved['result']['data_manifest'])
        timings.measure('retain_source_arrays', retain_source, saved, parameters, outputs)
        result['retained_array_sha256_before_fitting'] = array_identity({**parameters, **outputs})
        model = timings.measure('assemble_fixed_problem', fit_problem, parameters, outputs, spec['frozen_ce'])
        trace[NEW_ARM] = {}
        weights = timings.measure('head_refit_optimization', newton, model, spec['frozen_ce'], trace[NEW_ARM], budget.check)
        parameters['head_'+NEW_ARM] = weights
        result.update(fit_endpoint_locked=True, fit_endpoint_lock_elapsed_seconds=time.perf_counter()-start)
        budget.check()
        result['first_new_endpoint_scoring_elapsed_seconds'] = time.perf_counter()-start
        result['metrics'] = timings.measure('endpoint_scoring', endpoint_score, parameters, outputs)
        values = {}
        for label, head in (('saved_joint', parameters['head_phase_joint_adam']),
                            ('refit', parameters['head_'+NEW_ARM])):
            logits = model.x@head
            m, probability = classification(logits, model.labels)
            prior_penalty = .5*float(np.sum((head-parameters['head0'])**2))
            residual = probability.copy()
            residual[np.arange(len(model.labels)), model.labels] -= 1
            gradient = model.x.T@residual+head-parameters['head0']
            values[label] = dict(penalized_sum_ce=m['sum_ce']+prior_penalty,
                gradient_l2=float(np.linalg.norm(gradient)), gradient_inf=float(np.max(np.abs(gradient))),
                prior_penalty=prior_penalty)
        result['fixed_body_objective_comparison'] = values
        result['unchanged_body_sum_penalty'] = .05*sum(float(np.sum(
            (parameters['body_joint_'+name]-parameters['body0_'+name])**2))
            for name in ('U_0', 'U_1', 'bias_0', 'bias_1'))
        require(source_identity(spec) == source_ids, 'source changed during seed')
        original_path = common.HERE/'results'/('PHASE_SEED_'+str(seed)+'.zip')
        require(common.sha(original_path.read_bytes()) == saved['artifact_sha256'],
                'original artifact changed during seed')
        require(all(array_identity({name: {**parameters, **outputs}[name]})[name] == descriptor
                    for name, descriptor in result['retained_array_sha256_before_fitting'].items()),
                'a retained body, statistic, prior or source output changed')
        result['status'] = 'completed'
    except Exception as exc:
        result.update(status='budget_exhausted' if isinstance(exc, BudgetExpired) else 'failed',
                      error=dict(type=type(exc).__name__, message=str(exc)))
    finally:
        retained = last_retained_head(trace.get(NEW_ARM, {}))
        if retained is not None:
            parameters['head_refit_last_retained'] = retained
        result.update(optimizer_status=trace.get(NEW_ARM, {}).get('status'),
            phases=timings.phases, compute_envelope=dict(
                wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu),
            parameter_arrays=array_identity(parameters), output_arrays=array_identity(outputs))
        if model is not None:
            result['work']['readout_counts'] = model.counts.copy()
        (out/'TRACE.json').write_text(json.dumps(trace, indent=2, allow_nan=False)+'\n')
        np.savez_compressed(out/'PARAMETERS.npz', **parameters)
        np.savez_compressed(out/'OUTPUTS.npz', **outputs)
        result['output_sha256'] = {name: common.sha((out/name).read_bytes()) for name in
                                  ('TRACE.json','PARAMETERS.npz','OUTPUTS.npz')}
        (out/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        path = out/spec['request']['artifact_template'].format(seed=seed)
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in spec['recording']['outer_members']:
                archive.write(out/name, name)
        require(path.stat().st_size <= spec['limits']['artifacts_bytes'], 'artifact exceeds size budget')
        print(json.dumps(dict(seed=seed,status=result['status'],optimizer_status=result['optimizer_status'],
                              artifact=str(path),sha256=common.sha(path.read_bytes()))))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    parser.add_argument('--environment-id', required=True)
    args = parser.parse_args()
    report = execute(args.seed, args.out, args.protocol_sha256, args.frozen_commit, args.environment_id)
    raise SystemExit(0 if report['status'] == 'completed' else 1)
