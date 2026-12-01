"""Separate, predeclared Louis-Newton follow-up to the frozen EM experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

STARTED = perf_counter()
import numpy as np
import scipy
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import study
import louis_geometry

IMPORT_SECONDS = perf_counter()-STARTED
ORIGINAL_SOURCE_SHA = '874b98985c73c3a3088edf32d1a97edd7106609aaed89eaa3e876ab64c6f2f57'
SEEDS = (63001,63017,63029,63043,63059)
DEVELOPMENT = SEEDS[:3]
MAX_STEPS = 30
MAX_LINE_TRIALS = 16
ARMIJO = 1e-4
NORM_CAP = 2.


def newton(observations,prices,base_loss):
    before=perf_counter()
    evaluator=louis_geometry.LouisEvaluator(observations,prices,base_loss)
    theta=np.zeros(6)
    state=evaluator.louis(theta)
    trace=[study.record(0,theta,state,perf_counter()-before)]
    status='iteration_limit'
    terminal_attempt=None
    score_consistency=objective_consistency=0.
    line_trials_total=0
    for iteration in range(1,MAX_STEPS+1):
        if abs(state['gradient']).max()<=1e-6:
            status='score_converged'
            break
        if perf_counter()-before > study.BUDGET_SECONDS:
            status='time_budget'
            break
        geometry=evaluator.louis(theta)
        score_consistency=max(score_consistency,float(abs(geometry['gradient']-state['gradient']).max()))
        objective_consistency=max(objective_consistency,abs(geometry['objective']-state['objective']))
        if score_consistency>1e-7 or objective_consistency>1e-8:
            status='oracle_inconsistency'
            break
        gradient=geometry['gradient']
        hessian=.5*(geometry['hessian']+geometry['hessian'].T)
        eigenvalues=np.linalg.eigvalsh(hessian)
        floor=max(1e-4,1e-3*float(abs(eigenvalues).max()))
        shift=max(floor-float(eigenvalues[0]),0.)
        shifted=hessian+shift*np.eye(6)
        raw_direction=np.linalg.solve(shifted,-gradient)
        residual=float(abs(shifted@raw_direction+gradient).max())
        raw_norm=float(np.linalg.norm(raw_direction))
        direction=raw_direction*min(1.,NORM_CAP/raw_norm)
        slope=float(gradient@direction)
        if not slope < 0:
            status='non_descent_direction'
            break
        old_objective=state['objective']
        attempts=[]
        accepted=False
        for backtrack in range(MAX_LINE_TRIALS):
            if perf_counter()-before > study.BUDGET_SECONDS:
                status='time_budget'
                break
            step=2.**(-backtrack)
            candidate=theta+step*direction
            line_trials_total+=1
            try:
                trial=evaluator.evaluate(candidate)
            except ArithmeticError as error:
                attempts.append(dict(step=step,error=str(error)))
                status='quadrature_failure'
                break
            bound=old_objective+ARMIJO*step*slope
            accepted=trial['objective']<=bound
            attempts.append(dict(step=step,objective=trial['objective'],armijo_bound=bound,
                                 accepted=bool(accepted)))
            if accepted:
                theta,state=candidate,trial
                break
        details=dict(hessian_min_eigenvalue=float(eigenvalues[0]),hessian_max_eigenvalue=float(eigenvalues[-1]),
                     spectral_floor=floor,spectral_shift=shift,raw_direction_norm=raw_norm,
                     direction=direction.tolist(),direction_norm=float(np.linalg.norm(direction)),
                     raw_linear_solve_residual=residual,directional_derivative=slope,line_trials=attempts)
        if not accepted:
            if status not in ('time_budget','quadrature_failure'):
                status='line_search_limit'
            terminal_attempt=details
            break
        entry=study.record(iteration,theta,state,perf_counter()-before)
        entry.update(details)
        entry.update(accepted_step=step,observed_drop=old_objective-state['objective'],
                     armijo_margin=old_objective+ARMIJO*step*slope-state['objective'])
        trace.append(entry)
    if abs(state['gradient']).max()<=1e-6:
        status='score_converged'
    return theta,dict(status=status,seconds=perf_counter()-before,trace=trace,
                      final_score_max=float(abs(state['gradient']).max()),final_objective=state['objective'],
                      terminal_attempt=terminal_attempt,line_trials_total=line_trials_total,
                      louis_vs_original_score_max_error=score_consistency,
                      louis_vs_original_objective_max_error=objective_consistency,
                      diagnostics=evaluator.diagnostics())


def observations(seed,archived,prices,base_loss):
    if seed in DEVELOPMENT:
        old=next(row for row in archived['runs'] if row['seed']==seed)
        train=np.asarray(old['train_observations'])
        held=np.asarray(old['held_observations'])
        assert study.digest(train)==old['train_metadata']['data_sha256']
        assert study.digest(held)==old['held_metadata']['data_sha256']
        info=dict(source='original_archived_observations',current_generation_seconds=0.,
                  train=old['train_metadata'],held=old['held_metadata'],old_em_quality_pass=old['quality_pass'])
    else:
        train,ti=study.simulate(seed,study.NTRAIN,prices,base_loss)
        held,hi=study.simulate(seed+100000,study.NHELD,prices,base_loss)
        info=dict(source='prespecified_new_seed',current_generation_seconds=ti['seconds']+hi['seconds'],train=ti,held=hi)
    return train,held,info


def run(seed,archived,prices,base_loss):
    train,held,data_info=observations(seed,archived,prices,base_loss)
    order=('newton','direct') if SEEDS.index(seed)%2==0 else ('direct','newton')
    fits={};weights={}
    for method in order:
        weights[method],fits[method]=(newton if method=='newton' else study.direct)(train,prices,base_loss)
        print(json.dumps(dict(seed=seed,method=method,status=fits[method]['status'],
                              seconds=fits[method]['seconds'],score=fits[method]['final_score_max'])),flush=True)
    before=perf_counter()
    evaluator=study.Evaluator(held,prices,base_loss)
    held_nll={name:evaluator.evaluate(value)['nll'] for name,value in [('zero',np.zeros(6)),('teacher',study.TEACHER),*weights.items()]}
    objective_gap=abs(fits['newton']['final_objective']-fits['direct']['final_objective'])
    held_gap=abs(held_nll['newton']-held_nll['direct'])
    armijo_pass=all(e.get('armijo_margin',0)>=-5e-8 and e.get('observed_drop',0)>=-5e-8 for e in fits['newton']['trace'])
    score_pass=all(f['final_score_max']<=1e-5 for f in fits.values())
    passed=score_pass and objective_gap<=1e-6 and held_gap<=1e-5 and armijo_pass
    return dict(seed=seed,group='development' if seed in DEVELOPMENT else 'prespecified_new_seed',
                quality_pass=bool(passed),score_pass=bool(score_pass),objective_gap=objective_gap,
                held_nll_gap=held_gap,armijo_pass=armijo_pass,held_nll=held_nll,
                held_evaluation_seconds=perf_counter()-before,data_info=data_info,
                train_observations=train.tolist(),held_observations=held.tolist(),run_order=order,
                fits=fits,weights={name:theta.tolist() for name,theta in weights.items()},
                direct_over_newton_seconds=fits['direct']['seconds']/fits['newton']['seconds'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=HERE/'newton_results.json')
    args=parser.parse_args()
    baseline=Path(study.__file__)
    assert hashlib.sha256(baseline.read_bytes()).hexdigest()==ORIGINAL_SOURCE_SHA
    archived_path=HERE/'results.json'
    archived=json.loads(archived_path.read_text())
    assert archived['source_sha256']==ORIGINAL_SOURCE_SHA
    geometry_checks_path=HERE/'louis_geometry_checks.json'
    geometry_checks=json.loads(geometry_checks_path.read_text())
    geometry=Path(louis_geometry.__file__)
    assert hashlib.sha256(geometry.read_bytes()).hexdigest()==geometry_checks['source_sha256']['louis_geometry.py']
    native=HERE.parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
    sys.path.insert(0,str(native))
    from native_graph import prices,BASE_LOSS
    paths=[Path(__file__),baseline,geometry,HERE/'NEWTON_PROTOCOL.zh.md',geometry_checks_path,
           HERE.parent/'quantization_bounds.py',native/'native_graph.py',native/'native_contract.py']
    report=dict(schema='hcsn-hidden-louis-newton-v1',source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                archived_data_source_sha256=hashlib.sha256(archived_path.read_bytes()).hexdigest(),
                environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
                constants=dict(seeds=SEEDS,development_seeds=DEVELOPMENT,ntrain=study.NTRAIN,nheld=study.NHELD,
                               ridge=study.RIDGE,max_accepted_steps=MAX_STEPS,max_line_trials=MAX_LINE_TRIALS,
                               direction_norm_cap=NORM_CAP,armijo=ARMIJO,method_budget_seconds=study.BUDGET_SECONDS),
                observed_training_only=True,production_derivatives='analytic latent posterior moments, no BP or finite differences',
                geometry_audit=geometry_checks,import_seconds=IMPORT_SECONDS,runs=[])
    with threadpool_limits(limits=1):
        for seed in SEEDS:
            row=run(seed,archived,prices,BASE_LOSS)
            report['runs'].append(row)
            report['elapsed_seconds']=perf_counter()-STARTED
            args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
            print(json.dumps({k:row[k] for k in ('seed','group','quality_pass','objective_gap','held_nll_gap','direct_over_newton_seconds')}),flush=True)
    report['elapsed_seconds']=perf_counter()-STARTED
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
