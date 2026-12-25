"""One fixed 200-update fit and all planned paired tables; no adaptive selection."""
import math
import resource
import time
import numpy as np
from qualification_records import save_tree
from training_math import Adam, PLAN, SEEDS, ARMS, digest, evaluate, paired, require
from training_records import Trajectory


def run_fit(model, parameters, seed, arm, points, records, started, cpu_started, initialization_seconds):
    name = str(seed)+'_'+arm
    before = dict(records.stats)
    forward_work_before, reverse_work_before = dict(records.work), dict(records.reverse_work)
    adam, trajectory = Adam(parameters, arm), Trajectory(parameters)
    diagnostics, errors, completed = {}, [], False
    result = None
    try:
        for split, grid in points.items():
            rows, means, _ = evaluate(model, parameters, grid, records, gradient=False, phase=name+':initial:'+split)
            diagnostics['initial_'+split] = dict(rows=rows, means=means)
        records.emit(dict(event='fit_initial', seed=seed, arm=arm,
                          parameters={k: digest(v) for k, v in parameters.items()}, diagnostics=diagnostics))
        for step in range(1, PLAN['steps']+1):
            records.clock()
            step_before = dict(records.stats)
            rows, means, gradient = evaluate(model, parameters, points['training'], records,
                                              gradient=True, phase=name+':step:'+str(step))
            trajectory.gradient(gradient, step)
            before_parameters = {k: digest(v) for k, v in parameters.items()}
            adam.update(parameters, gradient, step)
            records.stats['optimizer_updates'] += 1
            trajectory.updated(parameters, adam, step)
            records.emit(dict(event='optimizer_update', seed=seed, arm=arm, step=step,
                              loss=-means['internal_J'], metrics=means, rows=rows,
                              gradient={k: digest(v) for k, v in gradient.items()},
                              before_parameters=before_parameters,
                              after_parameters={k: digest(v) for k, v in parameters.items()},
                              adam_clocks=adam.steps, counts_before=step_before, counts_after=dict(records.stats)))
            records.clock()
        for split, grid in points.items():
            rows, means, _ = evaluate(model, parameters, grid, records, gradient=False, phase=name+':final:'+split)
            diagnostics['final_'+split] = dict(rows=rows, means=means)
        require(trajectory.completed_steps == list(range(1, 201)) and trajectory.gradient_steps == list(range(1, 201)),
                'exactly 200 gradients and updates')
        require(all(len(rows) == 201 for rows in trajectory.parameters.values())
                and all(len(rows) == 200 for rows in trajectory.gradients.values()), 'full parameter/gradient trajectories')
        expected_active = set(parameters)-({'actor.preference'} if arm == 'preference_blind' else set())
        require(set(adam.steps) == expected_active and set(adam.first) == expected_active
                and set(adam.second) == expected_active and all(s == 200 for s in adam.steps.values()),
                'every active Adam clock, no blind v state')
        counts = {k: records.stats[k]-before[k] for k in before}
        require(counts == dict(forward_attempts=1848, forward_completed=1848, reverse_attempts=1800,
                               reverse_completed=1800, body_steps=5544, optimizer_updates=200), 'fixed complete fit work')
        completed = True
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__, message=str(exc)))
        raise
    finally:
        counts = {k: records.stats[k]-before[k] for k in before}
        result = dict(seed=seed, arm=arm, completed=completed, actual_updates=counts['optimizer_updates'],
                      counts=counts, diagnostics=diagnostics, errors=errors,
                      completed_forward_work={k: v-forward_work_before.get(k, 0) for k, v in records.work.items()},
                      completed_reverse_work={k: v-reverse_work_before.get(k, 0) for k, v in records.reverse_work.items()},
                      adam_tensor_updates=sum(adam.steps.values()),
                      adam_scalar_updates=sum(adam.steps[k]*parameters[k].size for k in adam.names),
                      wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu_started,
                      initialization_seconds=initialization_seconds,
                      timing_scope='fit entry through summary; checkpoint and final-event I/O remain in whole-main time',
                      process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      peak_scope='process cumulative high-water mark; not isolated fit allocation',
                      parameter_change={k: dict(maximum_absolute=float(np.max(np.abs(v-trajectory.parameters[k][0]))),
                                               squared_l2=float(np.sum((v-trajectory.parameters[k][0])**2)))
                                        for k, v in parameters.items()},
                      body_counters=records.body_counters()[name])
        save_tree(records.output, 'FIT_'+name, dict(result=result, trajectory=trajectory.arrays(parameters),
                   final_parameters=parameters, final_adam=adam.state(), configuration=model.configuration()))
        records.emit(dict(event='fit_final', **result))
    records.clock()
    return result


def comparisons(fits):
    require(len(fits) == 6 and all(f['completed'] for f in fits), 'all six fixed fits complete')
    by_key = {(f['seed'], f['arm']): f for f in fits}
    require(set(by_key) == {(s, a) for s in SEEDS for a in ARMS}, 'exact fit keys')
    tables = []
    for seed in SEEDS:
        for stage in ('initial', 'final'):
            for split in ('training', 'development'):
                rows = [by_key[seed, arm]['diagnostics'][stage+'_'+split]['rows'] for arm in ARMS]
                tables.append(dict(seed=seed, stage=stage, split=split, **paired(rows[1], rows[0])))
    for stage in ('initial', 'final'):
        for split in ('training', 'development'):
            averages = []
            for arm in ARMS:
                groups = [by_key[seed, arm]['diagnostics'][stage+'_'+split]['rows'] for seed in SEEDS]
                averaged = []
                for rows in zip(*groups):
                    first = rows[0]
                    require(all((r['index'], r['input'], r['u0']) == (first['index'], first['input'], first['u0'])
                                for r in rows), 'same input before averaging the three initializations')
                    averaged.append(dict(index=first['index'], input=first['input'], u0=first['u0'],
                        **{k: math.fsum(r[k] for r in rows)/3 for k in ('internal_J', 'external_G', 'external_return')}))
                averages.append(averaged)
            tables.append(dict(seed='mean_of_three_initializations', stage=stage, split=split,
                               **paired(averages[1], averages[0])))
    gaps = []
    for fit in fits:
        for stage in ('initial', 'final'):
            a = fit['diagnostics'][stage+'_training']['means']
            b = fit['diagnostics'][stage+'_development']['means']
            gaps.append(dict(seed=fit['seed'], arm=fit['arm'], stage=stage,
                              **{k: a[k]-b[k] for k in a}, direction='training minus fixed development grid'))
    require(len(tables) == 16 and len(gaps) == 12, 'all fixed comparisons and train-development gaps')
    return dict(pairs=tables, train_development_gaps=gaps,
                aggregation='average three initialization values per input before pairing; no independent-sample claim')
