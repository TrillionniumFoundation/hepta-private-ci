"""Fixed phase physics replay: no optimizer, no new fit, no selected endpoint."""
import argparse
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
import analysis_common as common

TOLERANCE = 2e-9
SELECTION = dict(updates=[1, 60], fit_endpoint_rows=[0, 127],
                 development_endpoint_rows=[0, 255], bodies=['initial', 'joint'])


def check(label, actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ValueError(label+': shape or finiteness mismatch')
    error = float(np.max(np.abs(actual-expected)/(1+np.abs(actual)+np.abs(expected)), initial=0))
    return dict(label=label, maximum_scaled_error=error, passed=error <= TOLERANCE)


def make_network(config):
    sys.path.insert(0, str(common.BASE/'fixed_upper_phase_network_20261222'))
    from network import PhaseNetwork, PhaseCell
    from phase import FixedUpperModel
    cell = PhaseCell(model=FixedUpperModel(**config['physics']), boundary=config['boundary'],
        restoring=config['restoring'], damping=config['damping'], epsilon=config['epsilon'], gamma=config['gamma'])
    return PhaseNetwork(widths=tuple(config['widths']), input_dim=config['input_dim'],
        dt=config['dt'], substeps=config['substeps'], risk_weights=config['risk_weight'],
        cells=tuple(tuple(cell for _ in range(n)) for n in config['widths']))


def replay_seed(seed):
    start = time.perf_counter()
    response = dict(seed=seed, status='running', checks=[],
                    work=dict(forward_sequences=0, reverse_sequences=0, parameter_updates=0))
    checks, work = response['checks'], response['work']
    try:
        saved = common.load_seed(seed)
        response['artifact_sha256'] = saved['artifact_sha256']
        o, p, spec = saved['outputs'], saved['parameters'], saved['protocol']
        network = make_network(spec['network'])
        initial = tuple(p['initial_state'][layer].copy() for layer in range(2))
        expected_initial = np.tile(spec['network']['initial_state'], (2, 3, 1))
        checks.append(check('initial_state', np.stack(initial), expected_initial))
        names = sorted(key[6:] for key in p if key.startswith('body0_'))
        body0 = {key: p['body0_'+key] for key in names}
        head0, mean, scale = p['head0'], p['phase_mean'], p['phase_scale']
        updates = saved['trace']['phase_joint_adam']['updates']
        if len(updates) != 60:
            raise ValueError('all 60 retained steps required')
        rng = np.random.Generator(np.random.PCG64(seed+20000))
        expected_batches = {}
        for index, row in enumerate(updates):
            if index % 8 == 0:
                order = rng.permutation(128)
            batch = order[(index % 8)*16:(index % 8+1)*16]
            expected_batches[index+1] = batch
            if row['update'] != index+1:
                raise ValueError('retained Adam update order differs')
            checks.append(check('batch_'+str(index+1), row['fit_indices'], batch))
            checks.append(check('row_ids_'+str(index+1), row['row_ids'], o['fit_ids'][batch]))
        response['selected_updates'] = []
        for update in SELECTION['updates']:
            row = updates[update-1]
            batch = expected_batches[update]
            body = {key: np.asarray(row['body_before'][key], dtype=float) for key in names}
            head = np.asarray(row['head_before'], dtype=float)
            gb = {key: np.zeros_like(value) for key, value in body.items()}
            gh, losses = np.zeros_like(head), []
            for sample, label in zip(o['fit_x'][batch], o['fit_y'][batch]):
                sequence = network.run(sample, body, initial)
                work['forward_sequences'] += 1
                z = np.r_[(sequence.channels[-1].reshape(-1)-mean)/scale, 1.]
                scores = z@head
                log_partition = np.logaddexp.reduce(scores)
                probability = np.exp(scores-log_partition)
                losses.append(float(log_partition-scores[label]))
                residual = probability.copy()
                residual[label] -= 1
                gh += np.outer(z, residual)/len(batch)
                channel_seed = np.zeros_like(sequence.channels)
                channel_seed[-1] = ((head[:-1]@residual)/(scale*len(batch))).reshape(3, 2)
                backward = network.pullback(sequence, channels=channel_seed)
                work['reverse_sequences'] += 1
                for key in names:
                    gb[key] += backward.parameters[key]
            gh += (head-head0)/128
            for key in names:
                gb[key] += .1/128*(body[key]-body0[key])
            penalty = float(np.sum((head-head0)**2)/256+
                            .05/128*sum(np.sum((body[key]-body0[key])**2) for key in names))
            norm = float(np.sqrt(sum(np.sum(g*g) for g in gb.values())+np.sum(gh*gh)))
            prefix = 'update_'+str(update)+'/'
            checks.append(check(prefix+'sample_ce', losses, row['sample_ce']))
            checks.append(check(prefix+'mean_ce', np.mean(losses), row['mean_ce']))
            checks.append(check(prefix+'regularization', penalty, row['regularization']))
            checks.append(check(prefix+'objective', np.mean(losses)+penalty, row['objective']))
            checks.append(check(prefix+'head_gradient', gh, row['head_gradient']))
            for key in names:
                checks.append(check(prefix+key+'_gradient', gb[key], row['body_gradient'][key]))
            checks.append(check(prefix+'gradient_l2', norm, row['gradient_l2']))
            checks.append(check(prefix+'clip_factor', min(1., 5./norm) if norm else 1., row['clip_factor']))
            response['selected_updates'].append(dict(update=update, fit_indices=batch.tolist(),
                row_ids=o['fit_ids'][batch].tolist(), replay_sample_ce=losses,
                replay_body_gradient={key: gb[key].tolist() for key in names},
                replay_head_gradient=gh.tolist(), replay_gradient_l2=norm))

        for body_prefix, source, arms in (
            ('body0_', 'phase_initial', ('phase_initial', 'phase_frozen_ce_newton')),
            ('body_joint_', 'phase_joint', ('phase_joint_adam',))):
            body = {key: p[body_prefix+key] for key in names}
            for split, indices in (('fit', SELECTION['fit_endpoint_rows']),
                                   ('development', SELECTION['development_endpoint_rows'])):
                for index in indices:
                    sequence = network.run(o[split+'_x'][index], body, initial)
                    work['forward_sequences'] += 1
                    prefix = source+'/'+split+'/'+str(index)+'/'
                    features = sequence.channels[-1].reshape(-1)
                    checks.append(check(prefix+'features', features, o[source+'_'+split+'_features'][index]))
                    checks.append(check(prefix+'states', np.stack(sequence.states, axis=1),
                                        o[source+'_'+split+'_states'][index]))
                    checks.append(check(prefix+'channels', np.stack(sequence.layer_channels, axis=1),
                                        o[source+'_'+split+'_channels'][index]))
                    z = np.r_[(features-mean)/scale, 1.]
                    for arm in arms:
                        checks.append(check(prefix+arm+'_logits', z@p['head_'+arm],
                                            o[arm+'_'+split+'_logits'][index]))
        response['status'] = 'passed' if all(c['passed'] for c in checks) else 'failed_checks'
        response['maximum_scaled_error'] = max(c['maximum_scaled_error'] for c in checks)
        response['counts_match_fixed_selection'] = work == dict(forward_sequences=40, reverse_sequences=32,
                                                                parameter_updates=0)
        if not response['counts_match_fixed_selection']:
            response['status'] = 'failed_work_count'
    except Exception as exc:
        response.update(status='failed', error=type(exc).__name__+': '+str(exc))
    response['wall_seconds'] = time.perf_counter()-start
    return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=common.HERE/'results'/'PHASE_PHYSICS_REPLAY.json')
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    _, source_ids = common.protocol()
    reports = [replay_seed(seed) for seed in common.SEEDS]
    _, after = common.protocol()
    result = dict(schema='hepta.hcsn.fixed-H.phase-physics-replay.v1',
        status='passed' if after == source_ids and all(r['status'] == 'passed' for r in reports) else 'failed',
        identity=common.common_identity(), qualified_source_sha256=source_ids,
        script_sha256=common.sha(Path(__file__).read_bytes()), sources_unchanged=after == source_ids,
        fixed_selection=SELECTION, planned_seeds=list(common.SEEDS), seeds=reports,
        tolerance_scaled=TOLERANCE, parameter_updates=0, optimizer_calls=0, new_fits=0,
        scope=['Independent CE, head and channel-cotangent aggregation on exactly two saved minibatches per seed.',
               'Reuses qualified frozen phase forward/RK4 VJP; this is not a second independent physical integrator.',
               'Checks every saved batch identity, plus fixed eight endpoint trajectories/channels/features per seed.',
               'No new endpoint optimization, data or hyperparameter selection; exposed development remains exposed.',
               'All times here measure verification overhead, not scientific training speed.'],
        environment=dict(python=platform.python_version(), numpy=np.__version__),
        timing=dict(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu))
    with args.output.open('x') as target:
        json.dump(result, target, indent=2, sort_keys=True, allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(status=result['status'], sha256=common.sha(args.output.read_bytes()),
        seeds=[{key:row.get(key) for key in ('seed','status','maximum_scaled_error','work')} for row in reports])))
    if result['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
