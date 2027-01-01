"""Refine a fixed physical-time objective and its exact discrete temporal VJP.

No fitting or learned endpoint selection. This is a numerical convergence
diagnostic, not a proof of a continuous PDE gradient limit.
"""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_temporal_20261222'))
from temporal import TemporalCell

SOURCE_IDS = {
    'fixed_upper_cost_20261222/fixed_upper.py': '7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3',
    'fixed_upper_temporal_20261222/temporal.py': 'e38177df93e32522774393d252a81ece313314dda2e6af9e6b72e3a30b9f3e93',
}
HORIZON = .8
PARAMETERS = np.array([.28, .30, .05, .03])
CONFIGURATIONS = ((16,.025),(32,.0125),(64,.00625),(128,.003125),(256,.0015625))
FD_CONFIGURATIONS = (0,3)
FD_STEP = 2e-6


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scaled(a,b):
    a,b=np.asarray(a),np.asarray(b)
    return float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)),initial=0))


def objective(bins,dt,parameters,reverse):
    cell = TemporalCell(bins=bins,dt=dt,relaxation=5.)
    count = round(HORIZON/dt)
    if abs(count*dt-HORIZON)>1e-12:
        raise ValueError('inexact physical horizon')
    initial = cell.model.solve_cost(float(parameters[0]))
    state = cell.initial(initial.boundary)
    traces, targets, records = [], [], []
    value, events, mass_error, minimum = 0.,0.,0.,1.
    for index in range(count):
        t=index*dt
        basis=np.array([1.,math.sin(2*math.pi*t/HORIZON),math.cos(2*math.pi*t/HORIZON)])
        cost=float(parameters[1:]@basis)
        target=cell.model.solve_cost(cost)
        step=cell.step(state,target.boundary)
        observation=cell.observations(step.after)
        seed=dt*np.array([math.cos(.7*(t+dt)),-.4*math.sin(.2+1.1*(t+dt))])
        value+=float(seed@observation.value)+.13*step.events
        state=step.after
        events+=step.events
        mass_error=max(mass_error,abs(float(state.active.sum()+state.refractory.sum())-1))
        minimum=min(minimum,float(state.active.min()),float(state.refractory.min()))
        if reverse:
            traces.append((step,observation,seed,basis,target.db_dcost))
        targets.append(cost)
        records.append([t+dt,state.boundary,*observation.value,step.events])
    age=dt*(np.arange(cell.ages)+1)
    terminal_a=.31*cell.y**2
    terminal_q=.11*np.cos(age)
    value+=.2*state.boundary+float(terminal_a@state.active+terminal_q@state.refractory)
    gradient=np.zeros(4)
    adjoint_residual=0.
    if reverse:
        bar=dict(boundary=.2,active=terminal_a.copy(),refractory=terminal_q.copy())
        for step,observation,seed,basis,db_dcost in reversed(traces):
            obsbar=cell.observation_pullback(observation,seed)
            for key in bar:
                bar[key]+=obsbar[key]
            back=cell.pullback(step,**bar,events=.13)
            gradient[1:]+=back['target_boundary']*db_dcost*basis
            adjoint_residual=max(adjoint_residual,back['adjoint_residual'])
            bar={key:back[key] for key in bar}
        _,deposit_b=cell.reset_deposit(initial.boundary)
        gradient[0]=(bar['boundary']+bar['active']@deposit_b)*initial.db_dcost
    if mass_error>5e-11 or minimum<0:
        raise ArithmeticError('invalid probability law under refinement')
    return dict(bins=bins,dt=dt,steps=count,delay=cell.model.delay,delay_bins=cell.ages,
        objective=float(value),gradient=gradient.tolist() if reverse else None,
        accumulated_events=float(events),terminal_boundary=state.boundary,
        maximum_mass_error=mass_error,minimum_mass=minimum,
        maximum_adjoint_residual=float(adjoint_residual),
        forward_solves=cell.forward_solves,adjoint_solves=cell.adjoint_solves),{
        'trajectory':np.array(records),'target_costs':np.array(targets),
        'terminal_active':state.active,'terminal_refractory':state.refractory,
        'initial_active':cell.initial(initial.boundary).active}

def run():
    start,cpu=time.perf_counter(),time.process_time()
    identities={name:sha((BASE/name).read_bytes()) for name in SOURCE_IDS}
    assert identities==SOURCE_IDS
    levels,tensors,finite=[],{},[]
    forward=adjoint=0
    for index,(bins,dt) in enumerate(CONFIGURATIONS):
        tick=time.perf_counter()
        report,arrays=objective(bins,dt,PARAMETERS,True)
        forward+=report['forward_solves'];adjoint+=report['adjoint_solves']
        for key,value in arrays.items():
            tensors['level_'+str(index)+'_'+key]=value
        report['wall_seconds']=time.perf_counter()-tick
        levels.append(report)
        if index in FD_CONFIGURATIONS:
            derivative=[]
            for coordinate in range(4):
                delta=np.zeros(4);delta[coordinate]=FD_STEP
                high,_=objective(bins,dt,PARAMETERS+delta,False)
                low,_=objective(bins,dt,PARAMETERS-delta,False)
                forward+=high['forward_solves']+low['forward_solves']
                derivative.append((high['objective']-low['objective'])/(2*FD_STEP))
            error=scaled(report['gradient'],derivative)
            finite.append(dict(level=index,bins=bins,dt=dt,step=FD_STEP,
                gradient=report['gradient'],central_difference=derivative,maximum_scaled_error=error))
            if error>2e-7:
                raise ArithmeticError('discrete finite-difference check failed')
        print(json.dumps({key:report[key] for key in ('bins','dt','objective','gradient','wall_seconds')}),flush=True)
    differences=[]
    for coarse,fine in zip(levels[:-1],levels[1:]):
        difference=np.asarray(coarse['gradient'])-fine['gradient']
        differences.append(dict(coarse_bins=coarse['bins'],fine_bins=fine['bins'],
            absolute_objective_difference=abs(coarse['objective']-fine['objective']),
            gradient_difference=difference.tolist(),
            gradient_l2_difference=float(np.linalg.norm(difference)),
            event_difference=abs(coarse['accumulated_events']-fine['accumulated_events'])))
    ratios=[]
    for coarse,fine in zip(differences[:-1],differences[1:]):
        a,b=coarse['gradient_l2_difference'],fine['gradient_l2_difference']
        ratios.append(None if b==0 else a/b)
    assert identities=={name:sha((BASE/name).read_bytes()) for name in SOURCE_IDS}
    return dict(schema='hepta.hcsn.fixed-H.temporal-gradient-refinement.v1',status='passed',
        protocol=dict(physical_horizon=HORIZON,parameters=PARAMETERS.tolist(),
            initial='B3 approximation to a fixed physical reset Dirac at cost theta0',
            target_cost='theta1+theta2*sin(2*pi*t/T)+theta3*cos(2*pi*t/T), sampled at step start',
            running_observation='dt*(cos(.7*t_next)*Call-.4*sin(.2+1.1*t_next)*Risk)',
            event_weight=.13,terminal='0.2*b + .31*(y^2 dot active) + .11*(cos(remaining_age) dot refractory)',
            physical_refractory_duration=.1,relaxation=5.,
            configuration_selection='fixed before execution; all five retained',
            finite_difference_levels=list(FD_CONFIGURATIONS),finite_difference_step=FD_STEP),
        source_sha256=identities,script_sha256=sha(Path(__file__).read_bytes()),
        levels=levels,discrete_finite_differences=finite,adjacent_differences=differences,
        adjacent_gradient_difference_ratios=ratios,
        observed_gradient_differences_decrease=all(b['gradient_l2_difference']<a['gradient_l2_difference']
                                                 for a,b in zip(differences[:-1],differences[1:])),
        work=dict(forward_solves=forward,adjoint_solves=adjoint,parameter_updates=0,data_samples_used=0),
        timing=dict(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),
            numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
        interpretation=['exact derivative of each frozen finite-step model',
            'fixed physical horizon and refractory duration, not fixed step count',
            'B3 initialization chain and reset-geometry terms are included',
            'simultaneous spatial and temporal refinement; no separate order claim',
            'observed decreasing differences are a numerical diagnostic, not a continuous PDE gradient theorem',
            'no independent continuum solver, training, representation comparison or speedup claim']),tensors


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.npz').exists():
        raise FileExistsError('fresh report and tensor paths required')
    report,arrays=run()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(args.output.with_suffix('.npz'),**arrays)
    report['tensor_artifact']=dict(filename=args.output.with_suffix('.npz').name,
        sha256=sha(args.output.with_suffix('.npz').read_bytes()),
        arrays={key:dict(shape=list(value.shape),dtype=str(value.dtype),sha256=sha(value.tobytes()))
                for key,value in arrays.items()})
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],ratios=report['adjacent_gradient_difference_ratios'],
        maximum_fd_error=max(r['maximum_scaled_error'] for r in report['discrete_finite_differences']),
        decreasing=report['observed_gradient_differences_decrease'],timing=report['timing'])))
