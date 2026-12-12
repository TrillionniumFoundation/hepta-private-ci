"""Execute conditional closed-loop programming with the real Hepta finite law.

The teacher supplies complete control trajectories. The compiled object is
five controller weights, not a frozen task readout. Autonomous candidate runs
recompute their own full probability law and dual values after every step.
"""
from __future__ import annotations
import hashlib
import importlib
import json
from pathlib import Path
import sys
import time
import numpy as np

from closed_loop_compiler import (compile_controller, target_preactivation,
                                   CompilationRefused)

HERE=Path(__file__).resolve().parent
CONTROLLER_ROOT=HERE.parent/'math_work'/'implicit_dual'
sys.path.insert(0,str(CONTROLLER_ROOT))
from controller import Controller, PRICES
import dense_oracle


def native_step(ctl,law,u):
    base=PRICES.BASE.Network('moving_boundary',ctl.dt,PRICES.SOURCE/'geometry.npz')
    up,down,_,_=base.rates(np.array(u))
    active=PRICES.BASE.solve(up,down,law[:ctl.grid],ctl.dt)
    event=ctl.dt*down[0]*active[0]
    next_law=np.r_[active+base.geo['reset']*law[ctl.grid],law[ctl.grid+1:],event]
    return next_law,float(event)


def rollout(ctl,theta,inputs,initial,oracle=False):
    law=initial.copy()
    rows,controls,states,events=[],[],[law.copy()],[]
    for x in inputs:
        drive_features=np.r_[1.,x]
        drive=float(theta[:-2]@drive_features)
        if oracle:
            outcome=dense_oracle.solve(drive,law,theta[-2:],ctl.discount,ctl.dt,ctl.limit)
            u=float(outcome[0])
            observations=outcome[1:]
            p,event,_=dense_oracle.transition(u,ctl.dt)
            emitted=float(law[:ctl.grid]@event)
            new=law@p
        else:
            outcome=ctl.solve(drive,law,theta[-2:])
            u=outcome['control']
            observations=outcome['observables']
            new,emitted=native_step(ctl,law,u)
        rows.append(np.r_[drive_features,observations])
        controls.append(u)
        events.append(emitted)
        law=new
        states.append(law.copy())
    return {'design':np.array(rows),'controls':np.array(controls),
            'states':np.array(states),'events':np.array(events)}


def compare_run(target,actual):
    return {'maximum_control_error':float(np.max(abs(target['controls']-actual['controls']))),
            'maximum_state_l1_error':float(np.max(np.sum(abs(target['states']-actual['states']),axis=1))),
            'event_count_error':float(abs(target['events'].sum()-actual['events'].sum())),
            'mass_error':float(np.max(abs(actual['states'].sum(1)-1))),
            'minimum_probability':float(actual['states'].min())}


def noisy_replay_bound(ctl,theta,target,actual):
    contraction=float(abs(theta[-2:])@ctl.value_derivative_bounds)
    # Probability tangent vectors have zero sum, so [0,1] value fields gain 1/2.
    state_lipschitz=float(sum(abs(theta[-2:]))/(2*(1-contraction)))
    preactivation=target_preactivation(target['controls'],ctl.limit)
    defects=abs(target['design']@theta-preactivation)
    state_bound=0.
    state_bounds=[state_bound]
    control_bounds=[]
    for defect in defects:
        # 1e-11 is an explicit numerical root/linear-algebra allowance, not an
        # interval arithmetic claim. Exact theorem has no such allowance.
        control_bound=state_lipschitz*state_bound+(float(defect)+1e-11)/(1-contraction)
        state_bound += ctl.kernel_derivative_bound*control_bound
        control_bounds.append(control_bound)
        state_bounds.append(state_bound)
    observed_state=np.sum(abs(target['states']-actual['states']),axis=1)
    observed_control=abs(target['controls']-actual['controls'])
    return {'contraction_bound':contraction,'state_to_control_lipschitz_bound':state_lipschitz,
            'maximum_target_preactivation_defect':float(defects.max()),
            'final_state_l1_bound':float(state_bounds[-1]),
            'final_state_l1_error':float(observed_state[-1]),
            'maximum_control_bound':float(max(control_bounds)),
            'maximum_control_error':float(observed_control.max()),
            'all_state_bounds_hold_numerically':bool(np.all(observed_state<=np.array(state_bounds)+1e-12)),
            'all_control_bounds_hold_numerically':bool(np.all(observed_control<=np.array(control_bounds)+1e-12))}


def solver_checks(ctl):
    checks={}
    a=np.array([[1.,0.,0.,0.,0.]])
    original=np.array([0.,3.,-2.,5.,-4.])
    c=compile_controller(a,np.array([2.]),original,*ctl.value_derivative_bounds,maximum_contraction=.79)
    # Independent Euclidean projection onto a two-dimensional weighted l1 ball.
    h=ctl.value_derivative_bounds
    lo,hi=0.,float(max(abs(original[-2:])/h))
    for _ in range(100):
        mid=(lo+hi)/2
        val=np.sign(original[-2:])*np.maximum(abs(original[-2:])-mid*h,0)
        if abs(val)@h>c.optimization_contraction_budget:lo=mid
        else:hi=mid
    expected=np.r_[2.,original[1:3],np.sign(original[-2:])*np.maximum(abs(original[-2:])-hi*h,0)]
    checks['active_constraint_projection_max_error']=float(np.max(abs(c.parameters-expected)))
    checks['active_constraint_projection_bound']=c.contraction_bound
    checks['active_constraint_used']=bool(c.active_constraints)
    runtime_same_budget=Controller(discount=ctl.discount,dt=ctl.dt,limit=ctl.limit,budget=.79)
    active_result=runtime_same_budget.solve(float(c.parameters[0]),runtime_same_budget.reset_law,c.parameters[-2:])
    checks['active_constraint_same_budget_runtime_accepted']=bool(np.isfinite(active_result['control']))
    checks['strict_inner_optimization_budget']=c.optimization_contraction_budget
    try:
        compile_controller(np.eye(5),np.array([0.,0.,0.,5.,5.]),np.zeros(5),*h,maximum_contraction=.79)
        checks['incompatible_gain_target_refused']=False
    except CompilationRefused:checks['incompatible_gain_target_refused']=True
    try:
        compile_controller(np.eye(5),np.array([1.,0.,0.,0.,0.]),np.zeros(5),*h,maximum_delta_l2=.5)
        checks['trust_budget_refused']=False
    except CompilationRefused:checks['trust_budget_refused']=True
    try:
        compile_controller(np.vstack([a,a]),np.array([1.,2.]),np.zeros(5),*h)
        checks['inconsistent_target_refused']=False
    except CompilationRefused:checks['inconsistent_target_refused']=True
    try:
        target_preactivation(np.array([ctl.limit]),ctl.limit)
        checks['saturated_target_refused']=False
    except CompilationRefused:checks['saturated_target_refused']=True
    assert checks['active_constraint_projection_max_error']<1e-10
    assert all(v for k,v in checks.items() if k.endswith('_refused'))
    return checks


def main():
    started=time.perf_counter()
    ctl=Controller(discount=.3,dt=.025,limit=30.,budget=.8)
    teacher=np.array([-5.,9.,-6.,.6,-.8])
    original=np.array([-4.,7.,-4.,.1,.1])
    rng=np.random.Generator(np.random.PCG64(20261208))
    inputs=[rng.uniform(-1,1,size=(18,2)) for _ in range(3)]
    initials=[rng.dirichlet(np.ones(ctl.states)) for _ in inputs]
    teacher_runs=[rollout(ctl,teacher,x,p) for x,p in zip(inputs,initials)]
    design=np.concatenate([r['design'] for r in teacher_runs])
    targets=np.concatenate([r['controls'] for r in teacher_runs])
    compiled=compile_controller(design,target_preactivation(targets,ctl.limit),original,
                               *ctl.value_derivative_bounds,maximum_contraction=.79,
                               maximum_delta_l2=10.)
    candidate=compiled.parameters
    exact_replays=[]
    old_replays=[]
    for x,p,teacher_run in zip(inputs,initials,teacher_runs):
        exact_replays.append(compare_run(teacher_run,rollout(ctl,candidate,x,p,oracle=True)))
        old_replays.append(compare_run(teacher_run,rollout(ctl,original,x,p,oracle=True)))
    heldout=[]
    for _ in range(2):
        x=rng.uniform(-1.5,1.5,size=(25,2)); p=rng.dirichlet(np.ones(ctl.states))
        heldout.append(compare_run(rollout(ctl,teacher,x,p),rollout(ctl,candidate,x,p,oracle=True)))
    quantized=candidate.astype(np.float32).astype(np.float64)
    quantized_results=[]
    for x,p,teacher_run in zip(inputs,initials,teacher_runs):
        actual=rollout(ctl,quantized,x,p,oracle=True)
        quantized_results.append(noisy_replay_bound(ctl,quantized,teacher_run,actual))
    checks=solver_checks(ctl)
    assert compiled.design_rank==5
    assert np.max(abs(candidate-teacher))<1e-7
    assert max(x['maximum_control_error'] for x in exact_replays+heldout)<1e-8
    assert all(x['all_state_bounds_hold_numerically'] and x['all_control_bounds_hold_numerically'] for x in quantized_results)
    files=[HERE/'closed_loop_compiler.py',Path(__file__),CONTROLLER_ROOT/'controller.py',
           CONTROLLER_ROOT/'dense_oracle.py',CONTROLLER_ROOT/'UPSTREAM_MANIFEST.json']
    report={
        'scope':'conditional programming of one implicit Hepta finite-law controller from supplied complete teacher control traces; no encoder or task-accuracy claim',
        'status':'completed','inputs':{'training_sequences':3,'training_steps_each':18,
                                     'heldout_sequences':2,'heldout_steps_each':25,'state_count':ctl.states,
                                     'parameter_count':5,'teacher_targets':'generated by known five-parameter controller on the pinned full reset/age process'},
        'configuration':{'dt':ctl.dt,'discount':ctl.discount,'limit':ctl.limit,'gain_budget':.79,
                         'value_derivative_bounds':ctl.value_derivative_bounds.tolist(),
                         'kernel_derivative_bound':ctl.kernel_derivative_bound},
        'teacher_parameters':teacher.tolist(),'original_parameters':original.tolist(),
        'compiled_parameters':candidate.tolist(),'maximum_parameter_recovery_error':float(np.max(abs(candidate-teacher))),
        'compile':{'design_rank':compiled.design_rank,'preactivation_residual':compiled.maximum_preactivation_residual,
                   'contraction_bound':compiled.contraction_bound,'minimum_delta_l2':compiled.minimum_delta_l2,
                   'linear_systems':compiled.inspected_systems,
                   'requested_contraction_budget':compiled.requested_contraction_budget,
                   'optimization_contraction_budget':compiled.optimization_contraction_budget},
        'baseline_replay':old_replays,'autonomous_compiled_replay':exact_replays,
        'heldout_autonomous_replay':heldout,'fp32_perturbation_bounds':quantized_results,
        'solver_checks':checks,
        'source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        'elapsed_seconds_context_only':time.perf_counter()-started,
        'limits':['Targets supply full internal controls; acquiring them from raw modalities remains open.',
                  'The proposed controller is a new use of the existing local reset-value operator, not a drop-in replacement already integrated into production.',
                  'The compiled weights change feedback into the hidden transition law; the experiment measures conditional realization, not task superiority.',
                  'Contraction is local in control at fixed complete law. The finite-horizon state bound does not assert uniform recurrent contraction.',
                  'This small numerical qualification is not a BP speed benchmark.',
                  'Floating-point residual and bound checks do not constitute outward-rounded interval arithmetic.']}
    (HERE/'closed_loop_results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'compile':report['compile'],'parameter_error':report['maximum_parameter_recovery_error'],
                      'maximum_autonomous_control_error':max(x['maximum_control_error'] for x in exact_replays+heldout),
                      'maximum_autonomous_state_error':max(x['maximum_state_l1_error'] for x in exact_replays+heldout),
                      'fp32_bounds_all_passed':all(x['all_state_bounds_hold_numerically'] and x['all_control_bounds_hold_numerically'] for x in quantized_results),
                      'solver_checks':checks,'elapsed_seconds':report['elapsed_seconds_context_only']},indent=2))


if __name__=='__main__':main()
