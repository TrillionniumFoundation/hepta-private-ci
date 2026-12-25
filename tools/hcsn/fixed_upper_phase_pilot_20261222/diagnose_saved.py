"""Read-only diagnostics for every retained phase pilot seed; no fitting."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import analysis_common as common


def scalar_summary(values):
    a = np.asarray(values, dtype=float)
    return dict(count=int(a.size), minimum=float(a.min()), maximum=float(a.max()),
                mean=float(a.mean()), population_std=float(a.std()))


def regimes(values, boundary, upper):
    values = np.asarray(values)
    def row(a):
        below, above = a <= boundary, a >= upper
        return dict(count=int(a.size), below_or_equal_count=int(below.sum()),
                    above_or_equal_count=int(above.sum()),
                    below_or_equal_fraction=float(below.mean()),
                    above_or_equal_fraction=float(above.mean()),
                    interior_fraction=float(((a > boundary) & (a < upper)).mean()),
                    minimum=float(a.min()), maximum=float(a.max()))
    return dict(all_cells=row(values), per_layer=[row(values[..., layer, :]) for layer in range(2)],
                per_cell=[[row(values[..., layer, cell]) for cell in range(3)] for layer in range(2)])


def matrix_diagnostics(features, mean, scale):
    n, width = features.shape
    centered = features - features.mean(axis=0)
    energy = np.sum(centered * centered, axis=0)
    denominator = np.sqrt(np.outer(energy, energy))
    covariance_sum = centered.T @ centered
    corr = [[float(covariance_sum[i, j]/denominator[i, j]) if denominator[i, j] > 0 else None
             for j in range(width)] for i in range(width)]
    z = common.base.design(features, mean, scale)
    singular = np.linalg.svd(z, compute_uv=False)
    tol = max(z.shape)*np.finfo(float).eps*singular[0]
    offdiag = [abs(corr[i][j]) for i in range(width) for j in range(i) if corr[i][j] is not None]
    rank = int(np.sum(singular > tol))
    return dict(rows=n, features=width, raw_mean=features.mean(axis=0).tolist(),
        raw_population_std=features.std(axis=0).tolist(), raw_minimum=features.min(axis=0).tolist(),
        raw_maximum=features.max(axis=0).tolist(), correlation=corr,
        call_risk_pair_correlations=[corr[2*i][2*i+1] for i in range(3)],
        maximum_absolute_offdiagonal_correlation=max(offdiag, default=None),
        exactly_constant_columns=np.flatnonzero(energy == 0).tolist(),
        design_singular_values=singular.tolist(), design_rank_tolerance=float(tol),
        design_numerical_rank=rank, design_columns=width+1,
        condition_number=float(singular[0]/singular[-1]) if rank == width+1 else None,
        standardization="saved initial fit mean and population scale, never refit on joint or development")


def endpoint_metrics(outputs, parameters, split, arm):
    labels = outputs[split+'_y']
    logits = outputs[arm+'_'+split+'_logits']
    metrics, probability = common.base.metrics(logits, labels)
    if arm == 'matched_tanh_reservoir_ce_newton':
        features = outputs['reservoir_'+split+'_features']
        mean, scale = parameters['reservoir_mean'], parameters['reservoir_scale']
    else:
        source = 'phase_joint' if arm == 'phase_joint_adam' else 'phase_initial'
        features = outputs[source+'_'+split+'_features']
        mean, scale = parameters['phase_mean'], parameters['phase_scale']
    z = common.base.design(features, mean, scale)
    head, prior = parameters['head_'+arm], parameters['head0']
    difference = float(np.max(np.abs(logits-z@head)))
    metrics['logits_from_saved_features_max_abs_error'] = difference
    if split == 'fit':
        delta = probability.copy()
        delta[np.arange(len(labels)), labels] -= 1
        gradient = z.T@delta+(head-prior)
        penalty = .5*float(np.sum((head-prior)**2))
        metrics.update(head_penalty_sum=penalty,
            penalized_sum_ce=metrics['mean_ce']*len(labels)+penalty,
            head_gradient_sum_inf=float(np.max(np.abs(gradient))),
            head_gradient_mean_l2=float(np.linalg.norm(gradient)/len(labels)))
    return metrics


def inspect_seed(seed):
    saved = common.load_seed(seed)
    o, p, spec = saved['outputs'], saved['parameters'], saved['protocol']
    names = sorted(key[6:] for key in p if key.startswith('body0_'))
    rows = []
    for record in saved['trace']['phase_joint_adam']['updates']:
        gb = np.concatenate([np.asarray(record['body_gradient'][key]).ravel() for key in names])
        gh = np.asarray(record['head_gradient']).ravel()
        norm = float(np.sqrt(gb@gb+gh@gh))
        expected_clip = min(1., 5./norm) if norm else 1.
        body_step = np.concatenate([(np.asarray(record['body_after'][key])-
                                     np.asarray(record['body_before'][key])).ravel() for key in names])
        head_step = np.asarray(record['head_after'])-np.asarray(record['head_before'])
        rows.append(dict(update=record['update'], fit_indices=record['fit_indices'],
            objective=record['objective'], mean_ce=record['mean_ce'], regularization=record['regularization'],
            body_gradient_l2=float(np.linalg.norm(gb)), head_gradient_l2=float(np.linalg.norm(gh)),
            global_gradient_l2=norm, saved_global_l2=record['gradient_l2'],
            clip_factor=record['clip_factor'], expected_clip_factor=expected_clip,
            was_clipped=record['clip_factor'] < 1., clipped_global_l2=norm*record['clip_factor'],
            body_step_l2=float(np.linalg.norm(body_step)), head_step_l2=float(np.linalg.norm(head_step)),
            global_norm_error=abs(norm-record['gradient_l2']),
            clip_factor_error=abs(expected_clip-record['clip_factor'])))
    if len(rows) != 60:
        raise ValueError('fixed completed pilot must retain all 60 updates')
    response = dict(seed=seed, artifact_sha256=saved['artifact_sha256'], metrics={},
                    states={}, feature_designs={}, updates=rows)
    for split in ('fit', 'development'):
        response['metrics'][split] = {arm: endpoint_metrics(o, p, split, arm) for arm in spec['arms']}
        for source in ('phase_initial', 'phase_joint'):
            tag = source+'_'+split
            x = o[tag+'_states'][..., 0]
            response['states'][tag] = dict(
                all_including_initial=regimes(x, spec['network']['boundary'], spec['network']['physics']['upper']),
                all_poststep=regimes(x[:, 1:], spec['network']['boundary'], spec['network']['physics']['upper']),
                last_step=regimes(x[:, -1], spec['network']['boundary'], spec['network']['physics']['upper']),
                per_poststep=[regimes(x[:, t], spec['network']['boundary'], spec['network']['physics']['upper'])
                              for t in range(1, x.shape[1])])
            response['feature_designs'][tag] = matrix_diagnostics(o[tag+'_features'], p['phase_mean'], p['phase_scale'])
        response['feature_designs']['reservoir_'+split] = matrix_diagnostics(
            o['reservoir_'+split+'_features'], p['reservoir_mean'], p['reservoir_scale'])
    response['gradient_summary'] = dict(
        clipped_updates=sum(row['was_clipped'] for row in rows),
        global_gradient_l2=scalar_summary([row['global_gradient_l2'] for row in rows]),
        body_gradient_l2=scalar_summary([row['body_gradient_l2'] for row in rows]),
        head_gradient_l2=scalar_summary([row['head_gradient_l2'] for row in rows]),
        clip_factor=scalar_summary([row['clip_factor'] for row in rows]),
        max_global_norm_error=max(row['global_norm_error'] for row in rows),
        max_clip_factor_error=max(row['clip_factor_error'] for row in rows))
    body_difference = np.concatenate([(p['body_joint_'+key]-p['body0_'+key]).ravel() for key in names])
    response['joint_body_displacement_l2'] = float(np.linalg.norm(body_difference))
    response['joint_body_fixed_sum_penalty'] = .05*float(body_difference@body_difference)
    response['status'] = 'completed'
    return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=common.HERE/'results'/'SAVED_PHASE_DIAGNOSTICS.json')
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    report = dict(schema='hepta.hcsn.fixed-H.phase-saved-diagnostics.v1',
        scope='Saved-array descriptive diagnostics; no physical forward, neural reverse, optimization, or selection.',
        development_exposed=True, planned_seeds=list(common.SEEDS), identity=common.common_identity(),
        source_sha256=common.sha(Path(__file__).read_bytes()), seeds=[])
    for seed in common.SEEDS:
        try:
            report['seeds'].append(inspect_seed(seed))
        except Exception as exc:
            report['seeds'].append(dict(seed=seed, status='failed', error=type(exc).__name__+': '+str(exc)))
    report['complete'] = all(x['status'] == 'completed' for x in report['seeds'])
    report['work'] = dict(neural_forward=0, neural_reverse=0, optimization_updates=0, refits=0)
    report['duration'] = dict(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    with args.output.open('x') as target:
        json.dump(report, target, indent=2, sort_keys=True, allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(complete=report['complete'], path=str(args.output),
                         sha256=common.sha(args.output.read_bytes()))))
    if not report['complete']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
