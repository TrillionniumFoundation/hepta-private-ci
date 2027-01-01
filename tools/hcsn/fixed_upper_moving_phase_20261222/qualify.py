"""Deterministic qualification of exact-boundary/RK4 moving phase dynamics."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import time
from unittest.mock import patch
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from moving import BASE, MovingPhase, FixedUpperModel
import sys
sys.path.insert(0, str(BASE/'fixed_upper_phase_20261222'))
from phase import PhaseCell


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scaled(a,b):
    return float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)),initial=0.))


def step_jacobian(operator, record):
    rows = []
    for k in range(7):
        terminal, output = np.zeros(3), np.zeros(4)
        if k < 3:
            terminal[k] = 1.
        else:
            output[k-3] = 1.
        bar = operator.pullback(record,terminal=terminal,output=output)
        rows.append(np.r_[bar['state'],bar['control']])
    return np.array(rows)


def continuous_reference(operator, before, control):
    """DOP853 state and variational ODE, with the exact prescribed b(t)."""
    target = operator.model.solve_cost(float(control[1]))
    initial = np.r_[before[:2],np.array([[1.,0.,0.,0.,0.],[0.,1.,0.,0.,0.]]).ravel()]
    def rhs(t,state):
        xy, sensitivity = state[:2],state[2:].reshape(2,5)
        q, alpha = math.exp(-operator.relaxation*t),-math.expm1(-operator.relaxation*t)
        boundary = before[2]+alpha*(target.boundary-before[2])
        c,p,cx,px,cb,pb,_ = operator.channels(float(xy[0]),boundary)
        fx = -operator.damping-operator.restoring*cx-operator.risk_weight*px
        fb = -operator.restoring*cb-operator.risk_weight*pb
        matrix = np.array([[fx,-1.],[operator.epsilon,-operator.epsilon*operator.gamma]])
        direct = np.array([0.,0.,fb*q,1.,fb*alpha*target.db_dcost])
        tangent = matrix@sensitivity
        tangent[0] += direct
        field = [control[0]-operator.damping*xy[0]-operator.restoring*c-
                 operator.risk_weight*p-xy[1],operator.epsilon*(xy[0]-operator.gamma*xy[1])]
        return np.r_[field,tangent.ravel()]
    result = solve_ivp(rhs,(0.,operator.dt),initial,method='DOP853',
                      rtol=3e-13,atol=1e-14,max_step=operator.dt/128,dense_output=True)
    assert result.success
    q,alpha = math.exp(-operator.relaxation*operator.dt),-math.expm1(-operator.relaxation*operator.dt)
    after = np.r_[result.y[:2,-1],before[2]+alpha*(target.boundary-before[2])]
    jacobian = np.vstack((result.y[2:,-1].reshape(2,5),[0.,0.,q,0.,alpha*target.db_dcost]))
    observation = operator.observation(after)
    output_jacobian = np.vstack((jacobian,observation.jacobian@jacobian))
    return np.r_[after,observation.value],output_jacobian,result.nfev


def run():
    begin,cpu = time.perf_counter(),time.process_time()
    names = ['fixed_upper_cost_20261222/fixed_upper.py','fixed_upper_phase_20261222/phase.py',
             'fixed_upper_moving_phase_20261222/moving.py','fixed_upper_moving_phase_20261222/qualify.py']
    sources = {name:sha((BASE/name).read_bytes()) for name in names}
    operator = MovingPhase()
    b = operator.model.solve_cost(.3).boundary
    before,control = np.array([-.18,.06,b]),np.array([.93,.57])
    inverse_calls = []
    original_inverse = FixedUpperModel.solve_cost
    def tracked(model,cost):
        inverse_calls.append(float(cost))
        return original_inverse(model,cost)
    with patch.object(FixedUpperModel,'solve_cost',tracked):
        record = operator.step(before,control)
        analytic = step_jacobian(operator,record)
        operator.observation(record.after)
    assert inverse_calls == [float(control[1])]
    hfd = 2e-6
    packed = np.r_[before,control]
    numerical = np.empty_like(analytic)
    for k in range(5):
        delta = np.zeros(5);delta[k] = hfd
        hi,lo = packed+delta,packed-delta
        high,low = operator.step(hi[:3],hi[3:]),operator.step(lo[:3],lo[3:])
        numerical[:,k] = (np.r_[high.after,high.observation.value]-
                          np.r_[low.after,low.observation.value])/(2*hfd)
    step_error = scaled(analytic,numerical)
    assert step_error < 2e-7
    actual_fields = operator.channels(before[0],before[2])[:2]
    target_fields = operator.channels(before[0],record.target_boundary)[:2]
    actual_target_gap = float(np.max(np.abs(actual_fields-target_fields)))
    assert actual_target_gap > 1e-3
    tensors = dict(step_analytic_jacobian=analytic,step_fd_jacobian=numerical,
        step_stage_boundaries=record.stage_boundaries,step_stage_actual_costs=record.stage_actual_costs)
    shape_cases = []
    b = operator.model.solve_cost(.42).boundary
    for name,x in (('below',b-.2),('lower_join',b),('interior',b+.35),
                    ('upper_join',operator.model.upper),('above',operator.model.upper+.2)):
        c,p,cx,px,cb,pb,_ = operator.channels(x,b)
        reference = np.array([[cx,cb],[px,pb]])
        differences = np.column_stack(((operator.channels(x+hfd,b)[:2]-operator.channels(x-hfd,b)[:2])/(2*hfd),
                                       (operator.channels(x,b+hfd)[:2]-operator.channels(x,b-hfd)[:2])/(2*hfd)))
        raw_error = scaled(reference,differences)
        row = dict(case=name,raw_central_scaled_error=raw_error)
        if name.endswith('join'):
            point = np.array([x,b])
            origin = operator.channels(x,b)[:2]
            left,right = np.empty((2,2)),np.empty((2,2))
            for coordinate in range(2):
                delta = np.zeros(2);delta[coordinate] = hfd
                evaluate = lambda value:operator.channels(value[0],value[1])[:2]
                right[:,coordinate] = (-3*origin+4*evaluate(point+delta)-evaluate(point+2*delta))/(2*hfd)
                left[:,coordinate] = (3*origin-4*evaluate(point-delta)+evaluate(point-2*delta))/(2*hfd)
            error = max(scaled(reference,left),scaled(reference,right))
            row.update(scheme='left and right second-order one-sided probes; raw central retained',
                       left_scaled_error=scaled(reference,left),right_scaled_error=scaled(reference,right))
            tensors[name+'_shape_left_fd'],tensors[name+'_shape_right_fd'] = left,right
            if name == 'upper_join':
                fields = operator.model.fields(b)
                row['predicted_leading_raw_call_x'] = -fields.call_curvature(operator.model.upper)/fields.call(operator.model.upper)*hfd/4
        else:
            error = raw_error
            row['scheme'] = 'central difference'
        assert error < 2e-7
        row['maximum_scaled_error'] = error
        shape_cases.append(row)
        tensors[name+'_shape_jacobian'],tensors[name+'_shape_fd'] = reference,differences
    count = 12
    clock = np.arange(count)
    controls = np.column_stack((.88+.08*np.sin(.41*clock),.42+.12*np.cos(.27*clock)))
    initial = np.array([-.2,-.16,operator.model.solve_cost(.26).boundary])
    seeds = .2*np.cos(.29*np.arange(count*4).reshape(count,4))
    terminal = np.array([.1,-.2,.15])
    sequence = operator.run(initial,controls)
    bars = operator.vjp(sequence,outputs=seeds,terminal=terminal)
    gradient = np.r_[bars['initial'],bars['controls'].ravel()]
    def objective(arguments):
        result = operator.run(arguments[:3],arguments[3:].reshape(count,2))
        return float(np.sum(result.outputs*seeds)+result.states[-1]@terminal)
    arguments = np.r_[initial,controls.ravel()]
    finite = np.empty_like(arguments)
    for k in range(len(arguments)):
        delta = np.zeros_like(arguments);delta[k] = hfd
        finite[k] = (objective(arguments+delta)-objective(arguments-delta))/(2*hfd)
    sequence_error = scaled(gradient,finite)
    assert sequence_error < 2e-7
    tensors.update(sequence_states=sequence.states,sequence_controls=controls,
        sequence_outputs=sequence.outputs,sequence_gradient=gradient,sequence_fd=finite,
        sequence_stage_boundaries=np.array([s.stage_boundaries for s in sequence.steps]),
        sequence_stage_actual_costs=np.array([s.stage_actual_costs for s in sequence.steps]))

    invariant_state = np.array([-.2,-.2,operator.boundary_box[0]])
    invariant_states,closed_errors = [invariant_state.copy()],[]
    for index in range(20):
        held = [.85+.05*math.sin(index),operator.cost_box[index%2]]
        item = operator.step(invariant_state,held)
        expected = item.target_boundary+(invariant_state[2]-item.target_boundary)*math.exp(-operator.relaxation*operator.dt)
        closed_errors.append(abs(item.after[2]-expected))
        assert np.min(item.stage_boundaries) >= operator.boundary_box[0]
        assert np.max(item.stage_boundaries) <= operator.boundary_box[1]
        assert np.min(item.stage_actual_costs) >= operator.cost_box[0]-2e-12
        assert np.max(item.stage_actual_costs) <= operator.cost_box[1]+2e-12
        invariant_state = item.after
        invariant_states.append(invariant_state)
    assert max(closed_errors) < 2e-14
    tensors['invariant_states'] = np.array(invariant_states)

    held_cost = operator.model.fields(-.5).cost
    stationary_boundary = operator.model.solve_cost(held_cost).boundary
    phase = PhaseCell(model=operator.model,boundary=stationary_boundary,restoring=operator.restoring,
                      damping=operator.damping,epsilon=operator.epsilon,gamma=operator.gamma)
    hopf = phase.hopf(-.2)
    equilibrium_operator = replace(operator,risk_weight=hopf['critical_risk_weight'])
    equilibrium = np.array([-.2,-.2/operator.gamma,stationary_boundary])
    held = np.array([phase.equilibrium_drive(-.2,hopf['critical_risk_weight']),held_cost])
    eq_step = equilibrium_operator.step(equilibrium,held)
    jacobian3 = equilibrium_operator.continuous_state_jacobian(equilibrium)
    planar = jacobian3[:2,:2]
    continuous_eigenvalues = np.linalg.eigvals(jacobian3)
    assert np.max(np.abs(eq_step.after-equilibrium)) < 2e-13
    assert np.max(np.abs(jacobian3[2]-[0.,0.,-operator.relaxation])) == 0
    assert abs(np.trace(planar)) < 2e-13 and abs(np.linalg.det(planar)-hopf['omega_squared']) < 2e-13
    discrete = step_jacobian(equilibrium_operator,eq_step)[:3,:3]
    hs = operator.dt/operator.substeps
    r4 = np.eye(2)+hs*planar+(hs*planar)@(hs*planar)/2+np.linalg.matrix_power(hs*planar,3)/6+np.linalg.matrix_power(hs*planar,4)/24
    expected_planar = np.linalg.matrix_power(r4,operator.substeps)
    assert scaled(discrete[:2,:2],expected_planar) < 2e-13
    assert np.max(np.abs(discrete[2]-[0.,0.,math.exp(-operator.relaxation*operator.dt)])) < 2e-13
    tensors['continuous_equilibrium_jacobian'],tensors['discrete_equilibrium_jacobian'] = jacobian3,discrete

    reference_operator = replace(operator,dt=.8)
    reference_value,reference_jacobian,reference_evaluations = continuous_reference(reference_operator,before,control)
    refinement = []
    for substeps in (1,2,4,8,16,32):
        fine = replace(reference_operator,substeps=substeps)
        item = fine.step(before,control)
        values = np.r_[item.after,item.observation.value]
        derivative = step_jacobian(fine,item)
        primal_error = float(np.linalg.norm(values-reference_value))
        tangent_error = float(np.linalg.norm(derivative-reference_jacobian))
        gap = item.stage_states[:,:,0]-item.stage_boundaries
        assert np.min(gap) > .01 and np.max(item.stage_states[:,:,0]) < fine.model.upper-.01
        refinement.append(dict(substeps=substeps,substep_dt=fine.dt/substeps,
            primal_l2_error=primal_error,gradient_l2_error=tangent_error,
            minimum_stage_margin=float(np.min(gap))))
        tensors['refine_'+str(substeps)+'_jacobian'] = derivative
        tensors['refine_'+str(substeps)+'_value'] = values
    assert refinement[-1]['primal_l2_error'] < refinement[0]['primal_l2_error']/64
    assert refinement[-1]['gradient_l2_error'] < refinement[0]['gradient_l2_error']/64
    tensors['continuous_reference_value'],tensors['continuous_reference_jacobian'] = reference_value,reference_jacobian
    a0 = np.array([[-operator.damping,-1.],[operator.epsilon,-operator.epsilon*operator.gamma]])
    metric = np.diag([operator.epsilon,1.])
    hh = operator.dt/operator.substeps
    hh_a = hh*a0
    g = np.eye(2)+hh_a+hh_a@hh_a/2+np.linalg.matrix_power(hh_a,3)/6+np.linalg.matrix_power(hh_a,4)/24
    zz = hh*complex(-operator.damping,math.sqrt(operator.epsilon))
    q = abs(1+zz+zz**2/2+zz**3/6+zz**4/24)
    assert operator.damping == operator.epsilon*operator.gamma and q < 1
    assert scaled(g.T@metric@g,q*q*metric) < 2e-13
    qs = [hh/6*(np.eye(2)+hh_a+hh_a@hh_a/2+np.linalg.matrix_power(hh_a,3)/4),
          hh/6*(2*np.eye(2)+hh_a+hh_a@hh_a/2),
          hh/6*(2*np.eye(2)+hh_a),hh/6*np.eye(2)]
    norms = [float(math.sqrt((v@np.array([1.,0.]))@metric@(v@np.array([1.,0.])))) for v in qs]
    drive_bound = 2.
    force_bound = drive_bound+operator.restoring+operator.risk_weight
    absorbing_radius = sum(norms)*force_bound/(1-q)

    rejected = []
    def reject(name,fn):
        try:
            fn()
        except (ValueError,TypeError):
            rejected.append(name)
        else:
            raise AssertionError('invalid call accepted: '+name)
    reject('boundary_outside_box',lambda:operator.step([-.2,-.2,operator.boundary_box[0]-.01],control))
    reject('target_cost_outside_box',lambda:operator.step(before,[.9,operator.cost_box[0]-.01]))
    reject('nonfinite_input',lambda:operator.step(before,[math.nan,.4]))
    reject('cross_dt_trace',lambda:replace(operator,dt=.11).pullback(record))
    reject('cross_relaxation_sequence',lambda:replace(operator,relaxation=3.).vjp(sequence))
    reject('readonly_trace',lambda:record.after.setflags(write=True))
    reject('wrong_observation_seed',lambda:operator.vjp(sequence,outputs=np.zeros((count,3))))
    reject('invalid_substeps',lambda:replace(operator,substeps=0))
    assert sources == {name:sha((BASE/name).read_bytes()) for name in names}
    ratios = lambda key:[a[key]/b[key] if b[key] else None for a,b in zip(refinement[:-1],refinement[1:])]
    report = dict(schema='hepta.hcsn.fixed-H.moving-phase.qualification.v1',status='passed',
        sources_sha256=sources,configuration=operator.configuration(),
        previous_failed_attempt=dict(job_id='1a2a116ba20-d253-f52f',
            qualifier_sha256='b8dd462ec8d47754ceb5c7c10d263bf9a783ec7e1ea43db19d51ed5ca698ae51',
            archive='qualify_attempt_1.py.txt',
            failure='raw upper C1 central FD 5.78825e-6 exceeded 5e-6 gate',
            correction='use left/right second-order one-sided checks at C1 joins; retain raw central data',
            dynamics_and_parameters_changed=False),
        inverse_contract=dict(calls_for_one_step_with_all_vjps_and_observation=inverse_calls,
            expected_count=1,constructor_endpoint_inverses=2,
            note='stage channels use direct actual-boundary fields, never target-cost substitution'),
        step_derivative=dict(output_order=['x_plus','v_plus','b_plus','Call','Risk','margin','boundary'],
            input_order=['old_x','old_v','old_b','u','K'],fd_step=hfd,maximum_scaled_error=step_error,
            maximum_actual_vs_target_channel_difference=actual_target_gap,
            target_cost=float(control[1]),stage_actual_cost_range=[float(record.stage_actual_costs.min()),
                                                                   float(record.stage_actual_costs.max())]),
        shape_derivatives=shape_cases,
        sequence_derivative=dict(steps=count,coordinates=len(arguments),fd_step=hfd,
            maximum_scaled_error=sequence_error),
        invariant_box=dict(alternating_endpoint_steps=20,maximum_closed_boundary_error=max(closed_errors)),
        continuous_hopf=dict(fixed_cost=held_cost,fixed_boundary=stationary_boundary,
            continuous_eigenvalues=[[float(z.real),float(z.imag)] for z in continuous_eigenvalues],
            planar_cubic=hopf['radial_cubic'],extra_eigenvalue=-operator.relaxation,
            equilibrium_step_residual=float(np.max(np.abs(eq_step.after-equilibrium))),
            discrete_planar_jacobian_error=scaled(discrete[:2,:2],expected_planar),
            discrete_boundary_multiplier=math.exp(-operator.relaxation*operator.dt),
            scope='constant held u,K; no instantaneous own-state control feedback'),
        refinement=dict(macro_duration=.8,levels=refinement,
            primal_error_ratios=ratios('primal_l2_error'),gradient_error_ratios=ratios('gradient_l2_error'),
            reference='DOP853 state plus variational ODE with exact prescribed b(t)',
            reference_rtol=3e-13,reference_atol=1e-14,reference_rhs_evaluations=reference_evaluations),
        discrete_boundedness=dict(linear_matrix=a0.tolist(),metric=metric.tolist(),
            substep=hh,linear_substep_norm=q,stage_force_coefficient_norms=norms,
            input_bound=drive_bound,uniform_risk_amplitude_bound=1.,
            weighted_absorbing_radius=absorbing_radius,
            scope='bounded inputs and this stable linear RK4 part; not trajectory contraction'),
        rejected_calls=rejected,
        work=dict(successful_step_calls=11+(1+2*len(arguments))*count+20+1+6,
            target_inverses_inside_successful_steps=11+(1+2*len(arguments))*count+20+1+6,
            successful_step_pullbacks=7+count+7+6*7,real_data_samples=0,parameter_updates=0),
        timing=dict(wall_seconds=time.perf_counter()-begin,cpu_seconds=time.process_time()-cpu),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
        interpretation=['new three-state phase dynamics; no probability law, reset or refractory queue',
            'K is a target control; channel derivatives use actual K_H(b)',
            'margin carries phase while an independently controlled boundary alone does not',
            'C1 contacts, exact b clock and finite-step derivative have distinct numerical contracts',
            'continuous Hopf inheritance does not identify the exact finite-RK4 threshold',
            'refinement is numerical consistency on one path, not a global error theorem',
            'no dataset fitting, multimodal result or training-time comparison'])
    return report,tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    tensor = args.output.with_suffix('.npz')
    if args.output.exists() or tensor.exists():
        raise FileExistsError('fresh JSON and NPZ paths required')
    report,arrays = run()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(tensor,**arrays)
    report['tensor_artifact'] = dict(filename=tensor.name,sha256=sha(tensor.read_bytes()),
        arrays={name:dict(shape=list(value.shape),dtype=str(value.dtype),sha256=sha(value.tobytes()))
                for name,value in arrays.items()})
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],step=report['step_derivative'],
        sequence=report['sequence_derivative'],refinement=report['refinement'],
        timing=report['timing'])))
