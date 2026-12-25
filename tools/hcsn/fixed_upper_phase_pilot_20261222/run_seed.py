"""One sealed two-state phase pilot seed; no development selection or retries."""
import os
for _thread_variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable] = '1'
import argparse
import json
import math
from pathlib import Path
import platform
import re
import sys
import time
import zipfile
import numpy as np
import scipy
import mpmath

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PILOT = BASE/'fixed_upper_pilot_20261222'
sys.path.insert(0, str(PILOT))
from prepare import ensure, load_data, sha
from readout import Head, classification, newton
sys.path.insert(0, str(BASE/'fixed_upper_phase_network_20261222'))
from network import PhaseNetwork, PhaseCell
from phase import FixedUpperModel


class BudgetExpired(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds):
        self.until = time.perf_counter()+seconds

    def check(self):
        if time.perf_counter() >= self.until:
            raise BudgetExpired('science deadline reached; remaining time reserved for artifacts')


class Ledger:
    def __init__(self):
        self.phases, self.work = {}, {}

    def measured(self, name, function, *args):
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            return function(*args)
        finally:
            self.phases[name] = dict(wall_seconds=time.perf_counter()-wall,
                                     cpu_seconds=time.process_time()-cpu)

    def add(self, phase, work):
        row = self.work.setdefault(phase, {})
        for key, value in work.items():
            if key == 'trainable_parameters':
                row[key] = value
            else:
                row[key] = row.get(key, 0)+value


def sources(spec):
    names = [*spec['dependencies'], 'fixed_upper_phase_pilot_20261222/PROTOCOL.json',
             'fixed_upper_phase_pilot_20261222/run_seed.py']
    return {name: sha((BASE/name).read_bytes()) for name in names}


def make_network(config):
    cell = PhaseCell(model=FixedUpperModel(**config['physics']), boundary=config['boundary'],
                     restoring=config['restoring'], damping=config['damping'],
                     epsilon=config['epsilon'], gamma=config['gamma'])
    network = PhaseNetwork(widths=tuple(config['widths']), input_dim=config['input_dim'],
        dt=config['dt'], substeps=config['substeps'], risk_weights=config['risk_weight'],
        cells=tuple(tuple(cell for _ in range(n)) for n in config['widths']))
    initial = tuple(np.tile(config['initial_state'], (n, 1)) for n in config['widths'])
    return network, initial


def initialize(network, seed, critical_input=.8674255121664852):
    rng = np.random.Generator(np.random.PCG64(seed))
    body = {}
    previous = network.input_dim
    for layer, width in enumerate(network.widths):
        matrix = .2*rng.standard_normal((width, previous))/math.sqrt(previous)
        reference = np.zeros(previous) if layer == 0 else np.full(previous, .3)
        bias = critical_input-matrix@reference+.05*rng.standard_normal(width)
        body[f'U_{layer}'], body[f'bias_{layer}'] = matrix, bias
        previous = width
    return body, .05*rng.standard_normal((7, 10))


def statistics(values):
    return values.mean(axis=0), np.maximum(values.std(axis=0, ddof=0), 1e-4)


def design(values, mean, scale):
    return np.column_stack(((values-mean)/scale, np.ones(len(values))))


def features(network, inputs, body, initial, budget, ledger, phase, outputs):
    values, states, channels = [], [], []
    try:
        for index, sample in enumerate(inputs):
            budget.check()
            ledger.work.setdefault(phase, {})['attempted_rows'] = index+1
            sequence = network.run(sample, body, initial)
            ledger.add(phase, sequence.work)
            values.append(sequence.channels[-1].reshape(-1))
            states.append(np.stack(sequence.states, axis=1))
            channels.append(np.stack(sequence.layer_channels, axis=1))
            ledger.work[phase]['completed_rows'] = len(values)
        return np.array(values).reshape(-1, 6)
    finally:
        outputs[phase+'_features'] = np.array(values).reshape(-1, 6)
        outputs[phase+'_states'] = np.array(states).reshape(-1, inputs.shape[1]+1, 2, 3, 2)
        outputs[phase+'_channels'] = np.array(channels).reshape(-1, inputs.shape[1], 2, 3, 2)


def reservoir(inputs, matrix, budget, ledger, phase, outputs):
    state, history = np.zeros((len(inputs), 6)), []
    try:
        for t in range(inputs.shape[1]):
            budget.check()
            ledger.work.setdefault(phase, {})['attempted_timesteps'] = t+1
            state = .5*state+.5*np.tanh(inputs[:, t]@matrix.T+.2*state)
            history.append(state.copy())
            ledger.work[phase]['completed_timesteps'] = len(history)
        outputs[phase+'_features'] = state.copy()
        return state
    finally:
        outputs[phase+'_history'] = (np.stack(history, axis=1) if history
                                      else np.empty((len(inputs), 0, 6)))


def batch_gradient(network, initial, inputs, labels, body, head, body0, head0,
                   mean, scale, budget, ledger, detail):
    gradients = {key: np.zeros_like(value) for key, value in body.items()}
    head_gradient = np.zeros_like(head)
    detail['sample_ce'] = []
    for sample, label in zip(inputs, labels):
        budget.check()
        sequence = network.run(sample, body, initial)
        ledger.add('joint_forward', sequence.work)
        z = np.r_[(sequence.channels[-1].reshape(-1)-mean)/scale, 1.]
        metrics, probability = classification((z@head)[None, :], np.array([label]))
        detail['sample_ce'].append(metrics['mean_ce'])
        delta = probability[0].copy()
        delta[label] -= 1
        head_gradient += np.outer(z, delta)/len(inputs)
        seed = np.zeros_like(sequence.channels)
        seed[-1] = ((head[:6]@delta)/scale/len(inputs)).reshape(3, 2)
        backward = network.pullback(sequence, channels=seed)
        ledger.add('joint_reverse', backward.work)
        for key in gradients:
            gradients[key] += backward.parameters[key]
    head_gradient += (head-head0)/128
    for key in gradients:
        gradients[key] += .1/128*(body[key]-body0[key])
    penalty = float(np.sum((head-head0)**2)/256
                    +.05/128*sum(np.sum((body[k]-body0[k])**2) for k in body))
    value = float(np.mean(detail['sample_ce']))+penalty
    ensure(math.isfinite(value) and np.isfinite(head_gradient).all()
           and all(np.isfinite(v).all() for v in gradients.values()), 'nonfinite joint objective/gradient')
    detail.update(mean_ce=float(np.mean(detail['sample_ce'])), regularization=penalty, objective=value)
    return value, gradients, head_gradient


def joint_train(network, initial, arrays, state, body0, head0, mean, scale,
                seed, settings, trace, budget, ledger):
    rng = np.random.Generator(np.random.PCG64(seed+20000))
    names = sorted(body0)+['head']
    first = {key: np.zeros_like(head0 if key == 'head' else body0[key]) for key in names}
    second = {key: value.copy() for key, value in first.items()}
    beta1, beta2 = settings['adam_beta']
    trace.update(status='running', updates=[], initial_body={k: v.tolist() for k, v in body0.items()},
                 initial_head=head0.tolist())
    per_epoch = 128//settings['batch_size']
    for update in range(settings['updates']):
        budget.check()
        if update % per_epoch == 0:
            order = rng.permutation(128)
        start = update % per_epoch*settings['batch_size']
        indices = order[start:start+settings['batch_size']]
        record = dict(update=update+1, fit_indices=indices.tolist(),
            row_ids=arrays['fit_ids'][indices].tolist(),
            body_before={k: v.tolist() for k, v in state['body'].items()},
            head_before=state['head'].tolist(), status='running')
        trace['updates'].append(record)
        _, gb, gh = batch_gradient(network, initial, arrays['fit_x'][indices], arrays['fit_y'][indices],
            state['body'], state['head'], body0, head0, mean, scale, budget, ledger, record)
        all_gradients = {**gb, 'head': gh}
        norm = math.sqrt(sum(float(np.sum(g*g)) for g in all_gradients.values()))
        ensure(math.isfinite(norm), 'nonfinite global gradient norm')
        factor = min(1.0, settings['global_gradient_clip_l2']/norm) if norm else 1.0
        record.update(body_gradient={k: v.tolist() for k, v in gb.items()}, head_gradient=gh.tolist(),
                      gradient_l2=norm, clip_factor=factor)
        proposed = {}
        for key in names:
            gradient = all_gradients[key]*factor
            first[key] = beta1*first[key]+(1-beta1)*gradient
            second[key] = beta2*second[key]+(1-beta2)*gradient*gradient
            mhat, vhat = first[key]/(1-beta1**(update+1)), second[key]/(1-beta2**(update+1))
            rate = settings['head_lr'] if key == 'head' else settings['controller_lr']
            current = state['head'] if key == 'head' else state['body'][key]
            proposed[key] = current-rate*mhat/(np.sqrt(vhat)+settings['epsilon'])
        ensure(all(np.isfinite(v).all() for v in proposed.values()), 'nonfinite Adam candidate')
        state['body'] = {key: proposed[key] for key in sorted(body0)}
        state['head'] = proposed['head']
        record.update(body_after={k: v.tolist() for k, v in state['body'].items()},
                      head_after=state['head'].tolist(), status='accepted_fixed_adam_update')
    trace['status'] = 'fixed_budget_completed'


def input_identity(arrays):
    return {key: dict(shape=list(value.shape), dtype=str(value.dtype),
                     sha256=sha(np.ascontiguousarray(value).tobytes()))
            for key, value in arrays.items()}


def endpoint_score(spec, arrays, heads, raw, means, outputs, result):
    for arm in spec['arms']:
        feature_key = ('reservoir' if arm.startswith('matched_') else
                       'phase_joint' if arm == 'phase_joint_adam' else 'phase_initial')
        mean, scale = means['reservoir' if feature_key == 'reservoir' else 'phase']
        result['metrics'][arm] = {}
        for split in ('fit', 'development'):
            logits = design(raw[feature_key+'_'+split], mean, scale)@heads[arm]
            metrics, _ = classification(logits, arrays[split+'_y'])
            outputs[arm+'_'+split+'_logits'] = logits
            result['metrics'][arm][split] = metrics


def execute(seed, data_dir, out, protocol_sha256, frozen_commit, execution_route, environment_id):
    start, cpu = time.perf_counter(), time.process_time()
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    spec = json.loads(protocol_raw)
    ensure(sha(protocol_raw) == protocol_sha256, 'protocol digest differs from explicit frozen identity')
    ensure(spec['status'] == 'sealed_before_new_fitting', 'candidate protocol cannot run a real seed')
    ensure(re.fullmatch(r'[0-9a-f]{40}', frozen_commit) is not None, 'explicit frozen commit required')
    ensure(seed in spec['seeds'], 'seed outside sealed protocol')
    ensure(execution_route in ('colab', 'kaggle', 'rog') and 0 < len(environment_id) <= 160,
           'explicit selected route and environment identity required')
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(spec['limits']['per_seed_wall_seconds']-spec['limits']['packaging_reserve_seconds'])
    ledger, trace, parameters, outputs = Ledger(), {}, {}, {}
    source_ids = sources(spec)
    result = dict(schema='hepta.hcsn.fixed-H.phase-pilot-results.v1', seed=seed, status='running',
        protocol_sha256=protocol_sha256, frozen_commit=frozen_commit, source_sha256=source_ids,
        request_id=spec['cloud']['request_id_template'].format(seed=seed),
        execution=dict(route=execution_route, environment_id=environment_id),
        metrics={}, optimizer_status={}, interpretation=spec['interpretation'],
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                         mpmath=mpmath.__version__, platform=platform.platform(),
                         blas_thread_environment={k: os.environ[k] for k in
                           ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}))
    joint_state = None
    try:
        ensure(all(source_ids[name] == digest for name, digest in spec['dependencies'].items()),
               'qualified dependency source changed')
        ensure(sha((data_dir/'DATA.npz').read_bytes()) == spec['data']['data_npz_sha256'],
               'selected data digest differs')
        ensure(sha((data_dir/'DATA_MANIFEST.json').read_bytes()) == spec['data']['manifest_sha256'],
               'data manifest digest differs')
        arrays, manifest = load_data(data_dir)
        result.update(data_manifest=manifest, input_arrays=input_identity(arrays))
        outputs.update({k: arrays[k] for k in ('fit_x', 'fit_y', 'fit_ids', 'development_y', 'development_ids')})
        network, initial = make_network(spec['network'])
        body0, head0 = initialize(network, seed, spec['network']['critical_input'])
        joint_state = dict(body={k: a.copy() for k, a in body0.items()}, head=head0.copy())
        parameters.update({'body0_'+k: a for k, a in body0.items()})
        parameters['head0'] = head0
        parameters['initial_state'] = np.array(initial)
        result['parameters'] = dict(body=sum(a.size for a in body0.values()), head=head0.size,
                                   body_shapes={k: list(a.shape) for k, a in body0.items()})
        ensure(result['parameters']['body'] == 30 and head0.size == 70, 'unexpected parameter space')
        result['network_configuration'] = network.configuration()
        raw = {}
        raw['phase_initial_fit'] = ledger.measured('phase_initial_fit', features, network, arrays['fit_x'],
            body0, initial, budget, ledger, 'phase_initial_fit', outputs)
        mean, scale = ledger.measured('phase_fit_standardization', statistics, raw['phase_initial_fit'])
        parameters.update(phase_mean=mean, phase_scale=scale)
        rng = np.random.Generator(np.random.PCG64(seed+10000))
        matrix = rng.standard_normal((6, 5))/math.sqrt(5)
        parameters['reservoir_B'] = matrix
        raw['reservoir_fit'] = ledger.measured('reservoir_fit', reservoir, arrays['fit_x'], matrix,
                                              budget, ledger, 'reservoir_fit', outputs)
        rmean, rscale = ledger.measured('reservoir_fit_standardization', statistics, raw['reservoir_fit'])
        parameters.update(reservoir_mean=rmean, reservoir_scale=rscale)
        heads = dict(phase_initial=head0.copy())
        parameters['head_phase_initial'] = head0.copy()
        for arm, values, center, std in (
            ('phase_frozen_ce_newton', raw['phase_initial_fit'], mean, scale),
            ('matched_tanh_reservoir_ce_newton', raw['reservoir_fit'], rmean, rscale)):
            trace[arm] = {}
            heads[arm] = ledger.measured(arm+'_optimization', newton,
                Head(design(values, center, std), arrays['fit_y'], head0, spec['frozen_ce']['lambda']),
                spec['frozen_ce'], trace[arm], budget.check)
            parameters['head_'+arm] = heads[arm]
        trace['phase_joint_adam'] = {}
        ledger.measured('joint_optimization', joint_train, network, initial, arrays, joint_state,
                        body0, head0, mean, scale, seed, spec['joint'], trace['phase_joint_adam'], budget, ledger)
        heads['phase_joint_adam'] = joint_state['head'].copy()
        parameters['head_phase_joint_adam'] = heads['phase_joint_adam']
        result.update(all_fit_endpoints_locked_before_development=True,
                      fit_endpoints_lock_elapsed_seconds=time.perf_counter()-start)
        raw['phase_joint_fit'] = ledger.measured('phase_joint_fit', features, network, arrays['fit_x'],
            joint_state['body'], initial, budget, ledger, 'phase_joint_fit', outputs)
        result['first_development_feature_start_elapsed_seconds'] = time.perf_counter()-start
        outputs['development_x'] = arrays['development_x']
        raw['phase_initial_development'] = ledger.measured('phase_initial_development', features, network,
            arrays['development_x'], body0, initial, budget, ledger, 'phase_initial_development', outputs)
        raw['phase_joint_development'] = ledger.measured('phase_joint_development', features, network,
            arrays['development_x'], joint_state['body'], initial, budget, ledger, 'phase_joint_development', outputs)
        raw['reservoir_development'] = ledger.measured('reservoir_development', reservoir,
            arrays['development_x'], matrix, budget, ledger, 'reservoir_development', outputs)
        ledger.measured('endpoint_scoring', endpoint_score, spec, arrays, heads, raw,
                        dict(phase=(mean, scale), reservoir=(rmean, rscale)), outputs, result)
        ensure(sources(spec) == source_ids, 'a source file changed during this seed')
        result['status'] = 'completed'
    except Exception as error:
        result.update(status='budget_exhausted' if isinstance(error, BudgetExpired) else 'failed',
                      error=dict(type=type(error).__name__, message=str(error)))
        for entry in trace.values():
            if entry.get('status') == 'running':
                entry.update(status=result['status'], error=result['error'])
    finally:
        if joint_state is not None:
            parameters.update({'body_joint_'+k: a for k, a in joint_state['body'].items()})
            parameters['head_joint_last_retained'] = joint_state['head']
        result.update(optimizer_status={k: v.get('status') for k, v in trace.items()},
            phases=ledger.phases, work=ledger.work,
            compute_envelope=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu))
        (out/'TRACE.json').write_text(json.dumps(trace, indent=2, allow_nan=False)+'\n')
        np.savez_compressed(out/'PARAMETERS.npz', **parameters)
        np.savez_compressed(out/'OUTPUTS.npz', **outputs)
        names = ('RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')
        result['output_sha256'] = {name: sha((out/name).read_bytes()) for name in names[1:]}
        (out/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        ensure(sum((out/name).stat().st_size for name in names) <= spec['limits']['artifacts_bytes'],
               'artifact size budget exceeded')
        artifact = out/spec['cloud']['artifact_template'].format(seed=seed)
        with zipfile.ZipFile(artifact, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                archive.write(out/name, arcname=name)
        result['bundle_sha256'] = sha(artifact.read_bytes())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    parser.add_argument('--execution-route', choices=('colab', 'kaggle', 'rog'), required=True)
    parser.add_argument('--environment-id', required=True)
    args = parser.parse_args()
    report = execute(args.seed, args.data, args.out, args.protocol_sha256, args.frozen_commit,
                     args.execution_route, args.environment_id)
    print(json.dumps({k: report.get(k) for k in ('seed', 'status', 'error', 'bundle_sha256')}))
    raise SystemExit(0 if report['status'] == 'completed' else 1)
