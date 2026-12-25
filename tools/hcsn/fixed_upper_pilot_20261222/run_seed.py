"""Execute exactly one sealed PenDigits pilot seed; retain negative and partial results."""
import os
for _thread_variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable] = '1'
import argparse
import json
import math
from pathlib import Path
import platform
import sys
import time
import zipfile
import numpy as np
import scipy
import mpmath
from prepare import HERE, PROTOCOL_SHA, ensure, load_data, protocol, sha
from readout import Head, classification, newton, ridge

BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_closed_loop_20261222'))
from closed_loop import ClosedLoop


class BudgetExpired(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds):
        self.until = time.perf_counter()+seconds

    def check(self):
        if time.perf_counter() >= self.until:
            raise BudgetExpired('seed computational budget exhausted; reserved time is for preserving artifacts')


class Ledger:
    def __init__(self):
        self.phases, self.work = {}, {}

    def measured(self, name, function, *args):
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            return function(*args)
        finally:
            self.phases[name] = dict(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)

    def add(self, phase, work):
        row = self.work.setdefault(phase, {})
        for key, value in work.items():
            if key == 'cells':
                row[key] = value
            elif key.startswith('maximum_'):
                row[key] = max(row.get(key, 0), value)
            else:
                row[key] = row.get(key, 0)+value


def sources():
    names = ['fixed_upper_cost_20261222/fixed_upper.py', 'fixed_upper_cost_20261222/coupled.py',
             'fixed_upper_temporal_20261222/temporal.py', 'fixed_upper_closed_loop_20261222/closed_loop.py',
             'fixed_upper_pilot_20261222/prepare.py', 'fixed_upper_pilot_20261222/readout.py',
             'fixed_upper_pilot_20261222/run_seed.py', 'fixed_upper_pilot_20261222/PROTOCOL.json']
    return {name: sha((BASE/name).read_bytes()) for name in names}


def initialize(network, seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    defaults = network.default_parameters()
    body = {key: defaults[key]+.15*rng.standard_normal(defaults[key].shape) for key in sorted(defaults)}
    return body, .05*rng.standard_normal((7, 10))


def features(network, inputs, body, budget, ledger, phase):
    values = []
    for index, sample in enumerate(inputs):
        budget.check()
        ledger.work.setdefault(phase, {})['attempted_rows'] = index+1
        sequence = network.run(sample, body)
        ledger.add(phase, sequence.work)
        values.append(sequence.features[-1].reshape(-1))
        ledger.work[phase]['completed_rows'] = len(values)
    return np.array(values)


def reservoir(inputs, matrix, budget):
    state = np.zeros((len(inputs), 6))
    for t in range(inputs.shape[1]):
        budget.check()
        state = .5*state+.5*np.tanh(inputs[:, t]@matrix.T+.2*state)
    return state


def statistics(x):
    return x.mean(axis=0), np.maximum(x.std(axis=0, ddof=0), 1e-4)


def design(x, mean, scale):
    return np.column_stack(((x-mean)/scale, np.ones(len(x))))


def batch_gradient(network, inputs, labels, body, head, body0, head0, mean, scale,
                   budget, ledger, detail):
    gradients = {key: np.zeros_like(value) for key, value in body.items()}
    head_gradient = np.zeros_like(head)
    detail['sample_ce'] = []
    for sample, label in zip(inputs, labels):
        budget.check()
        seq = network.run(sample, body)
        ledger.add('joint_forward', seq.work)
        z = np.r_[(seq.features[-1].reshape(-1)-mean)/scale, 1.]
        metrics, probability = classification((z@head)[None, :], np.array([label]))
        detail['sample_ce'].append(metrics['mean_ce'])
        delta = probability[0]
        delta[label] -= 1
        head_gradient += np.outer(z, delta)/len(inputs)
        seed = np.zeros_like(seq.features)
        seed[-1] = ((head[:6]@delta)/scale/len(inputs)).reshape(network.n, 2)
        backward = network.vjp(seq, observations=seed)
        ledger.add('joint_reverse', backward['work'])
        for key in gradients:
            gradients[key] += backward['parameters'][key]
    head_gradient += (head-head0)/128
    for key in gradients:
        gradients[key] += .1/128*(body[key]-body0[key])
    penalty = float(np.sum((head-head0)**2)/256+.05/128*sum(np.sum((body[k]-body0[k])**2) for k in body))
    value = float(np.mean(detail['sample_ce']))+penalty
    ensure(math.isfinite(value) and np.isfinite(head_gradient).all()
           and all(np.isfinite(v).all() for v in gradients.values()), 'nonfinite joint objective or gradient')
    detail.update(mean_ce=float(np.mean(detail['sample_ce'])), regularization=penalty, objective=value)
    return value, gradients, head_gradient


def joint_train(network, arrays, state, body0, head0, mean, scale, seed, settings, trace, budget, ledger):
    rng = np.random.Generator(np.random.PCG64(seed+20000))
    names = sorted(body0)+['head']
    first = {key: np.zeros_like(head0 if key == 'head' else body0[key]) for key in names}
    second = {key: value.copy() for key, value in first.items()}
    beta1, beta2 = settings['adam_beta']
    trace.update(status='running', updates=[], initial_body={k: v.tolist() for k, v in body0.items()}, initial_head=head0.tolist())
    per_epoch = 128//settings['batch_size']
    for update in range(settings['updates']):
        budget.check()
        if update % per_epoch == 0:
            order = rng.permutation(128)
        start = update % per_epoch*settings['batch_size']
        indices = order[start:start+settings['batch_size']]
        record = dict(update=update+1, fit_indices=indices.tolist(), row_ids=arrays['fit_ids'][indices].tolist(),
            body_before={k: v.tolist() for k, v in state['body'].items()}, head_before=state['head'].tolist(), status='running')
        trace['updates'].append(record)
        _, gb, gh = batch_gradient(network, arrays['fit_x'][indices], arrays['fit_y'][indices],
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


def execute(seed, data_dir, out):
    start, cpu = time.perf_counter(), time.process_time()
    spec = protocol()
    ensure(seed in spec['seeds'], 'seed is not in the sealed protocol')
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(spec['limits']['per_seed_wall_seconds']-spec['limits']['packaging_reserve_seconds'])
    ledger, trace, parameters, outputs = Ledger(), {}, {}, {}
    source_ids = sources()
    result = dict(schema='hepta.hcsn.fixed-H.pilot-results.v1', seed=seed, status='running',
        protocol_sha256=PROTOCOL_SHA, source_sha256=source_ids, metrics={}, optimizer_status={},
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                         mpmath=mpmath.__version__, platform=platform.platform(),
                         blas_thread_environment={k: os.environ[k] for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}),
        interpretation=spec['interpretation'])
    joint_state = None
    try:
        arrays, manifest = load_data(data_dir)
        result['data_manifest'] = manifest
        cfg = spec['network']
        network = ClosedLoop(bins=cfg['bins'], delay_bins=cfg['delay_bins'], input_size=cfg['input_size'], relaxation=cfg['relaxation'])
        body0, head0 = initialize(network, seed)
        joint_state = dict(body={k: v.copy() for k, v in body0.items()}, head=head0.copy())
        parameters.update({'body0_'+k: v for k, v in body0.items()})
        parameters['head_hcsn_initial'] = head0
        outputs.update({k: arrays[k] for k in ('fit_y', 'fit_ids', 'development_y', 'development_ids')})
        result['parameters'] = dict(body=sum(v.size for v in body0.values()), head=head0.size,
                                    body_shapes={k: list(v.shape) for k, v in body0.items()})
        result['setup_scalar_inverse_calls'] = network.controller.scalar_solves_total
        raw_fit = ledger.measured('initial_hcsn_fit_features', features, network, arrays['fit_x'], body0, budget, ledger, 'initial_fit_forward')
        mean, scale = statistics(raw_fit)
        x = design(raw_fit, mean, scale)
        outputs['hcsn_initial_fit_features'] = raw_fit
        parameters.update(hcsn_mean=mean, hcsn_scale=scale)
        rng = np.random.Generator(np.random.PCG64(seed+10000))
        matrix = rng.standard_normal((6, 5))/math.sqrt(5)
        rfit = ledger.measured('reservoir_fit_features', reservoir, arrays['fit_x'], matrix, budget)
        rmean, rscale = statistics(rfit)
        rx = design(rfit, rmean, rscale)
        outputs['reservoir_fit_features'] = rfit
        parameters.update(reservoir_B=matrix, reservoir_mean=rmean, reservoir_scale=rscale)
        heads = {'hcsn_initial': head0.copy()}
        for arm, design_matrix in (('hcsn_frozen_ce_newton', x), ('matched_tanh_reservoir_ce_newton', rx)):
            trace[arm] = {}
            heads[arm] = ledger.measured(arm+'_optimization', newton,
                Head(design_matrix, arrays['fit_y'], head0, spec['frozen_ce']['lambda']), spec['frozen_ce'], trace[arm], budget.check)
            parameters['head_'+arm] = heads[arm]
        trace['hcsn_frozen_ridge'] = {}
        heads['hcsn_frozen_ridge'] = ledger.measured('hcsn_frozen_ridge_optimization', ridge,
            Head(x, arrays['fit_y'], head0, spec['ridge']['lambda']), trace['hcsn_frozen_ridge'], budget.check)
        parameters['head_hcsn_frozen_ridge'] = heads['hcsn_frozen_ridge']
        trace['hcsn_joint_adam'] = {}
        ledger.measured('joint_optimization', joint_train, network, arrays, joint_state, body0, head0,
                        mean, scale, seed, spec['joint'], trace['hcsn_joint_adam'], budget, ledger)
        heads['hcsn_joint_adam'] = joint_state['head'].copy()
        parameters['head_hcsn_joint_adam'] = heads['hcsn_joint_adam']
        result['all_fit_endpoints_locked_before_development'] = True
        # No development feature extraction or score was performed above this point.
        dev = ledger.measured('initial_hcsn_development_features', features, network, arrays['development_x'], body0, budget, ledger, 'initial_dev_forward')
        outputs['hcsn_initial_development_features'] = dev
        joint_fit = ledger.measured('joint_fit_evaluation_features', features, network, arrays['fit_x'], joint_state['body'], budget, ledger, 'joint_fit_evaluation_forward')
        outputs['hcsn_joint_fit_features'] = joint_fit
        joint_dev = ledger.measured('joint_development_features', features, network, arrays['development_x'], joint_state['body'], budget, ledger, 'joint_dev_forward')
        outputs['hcsn_joint_development_features'] = joint_dev
        rdev = ledger.measured('reservoir_development_features', reservoir, arrays['development_x'], matrix, budget)
        outputs.update(hcsn_initial_fit_features=raw_fit, hcsn_initial_development_features=dev,
            hcsn_joint_fit_features=joint_fit, hcsn_joint_development_features=joint_dev,
            reservoir_fit_features=rfit, reservoir_development_features=rdev)
        designs = {'hcsn_initial': (x, design(dev, mean, scale)),
                   'hcsn_frozen_ce_newton': (x, design(dev, mean, scale)),
                   'hcsn_frozen_ridge': (x, design(dev, mean, scale)),
                   'hcsn_joint_adam': (design(joint_fit, mean, scale), design(joint_dev, mean, scale)),
                   'matched_tanh_reservoir_ce_newton': (rx, design(rdev, rmean, rscale))}
        for arm in spec['arms']:
            result['metrics'][arm] = {}
            for split, features_for_head in zip(('fit', 'development'), designs[arm]):
                logits = features_for_head@heads[arm]
                metrics, _ = classification(logits, arrays[split+'_y'])
                result['metrics'][arm][split] = metrics
                outputs[arm+'_'+split+'_logits'] = logits
            parameters['head_'+arm] = heads[arm]
        parameters.update(reservoir_B=matrix, hcsn_mean=mean, hcsn_scale=scale, reservoir_mean=rmean, reservoir_scale=rscale)
        parameters.update({'body0_'+k: v for k, v in body0.items()})
        outputs.update({k: arrays[k] for k in ('fit_y', 'fit_ids', 'development_y', 'development_ids')})
        result['optimizer_status'] = {k: v.get('status') for k, v in trace.items()}
        ensure(sources() == source_ids, 'a source file changed during the experiment')
        result['status'] = 'completed'
    except Exception as error:
        result.update(status='budget_exhausted' if isinstance(error, BudgetExpired) else 'failed',
                      error=dict(type=type(error).__name__, message=str(error)))
        for entry in trace.values():
            if entry.get('status') == 'running':
                entry.update(status=result['status'], error=result['error'])
    finally:
        if joint_state is not None:
            parameters.update({'body_joint_'+k: v for k, v in joint_state['body'].items()})
            parameters['head_joint_last_retained'] = joint_state['head']
        result.update(phases=ledger.phases, work=ledger.work,
            compute_envelope=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu))
        (out/'TRACE.json').write_text(json.dumps(trace, indent=2, allow_nan=False)+'\n')
        np.savez(out/'PARAMETERS.npz', **parameters)
        np.savez(out/'OUTPUTS.npz', **outputs)
        result['output_sha256'] = {name: sha((out/name).read_bytes()) for name in ('TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')}
        (out/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        names = ('RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz')
        ensure(sum((out/name).stat().st_size for name in names) <= spec['limits']['artifacts_bytes'], 'artifact size budget exceeded')
        with zipfile.ZipFile(out/f'SEED_{seed}.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                archive.write(out/name, arcname=name)
        result['bundle_sha256'] = sha((out/f'SEED_{seed}.zip').read_bytes())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = execute(args.seed, args.data, args.out)
    print(json.dumps({k: report.get(k) for k in ('seed', 'status', 'error', 'bundle_sha256')}))
    raise SystemExit(0 if report['status'] == 'completed' else 1)
