"""Predeclared refinement through C1 contacts of the moving-phase reference."""
import os
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import argparse
from dataclasses import replace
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
from scipy.integrate import solve_ivp

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_moving_phase_20261222'))
from moving import MovingPhase


def sha(value):
    return hashlib.sha256(value).hexdigest()


def scaled(a, b):
    return float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)), initial=0.))


def continuous_reference(operator, before, control, settings):
    target = operator.model.solve_cost(float(control[1]))
    initial = np.r_[before[:2], np.array([[1.,0.,0.,0.,0.],
                                        [0.,1.,0.,0.,0.]]).ravel()]
    def boundary(t):
        q = math.exp(-operator.relaxation*t)
        alpha = -math.expm1(-operator.relaxation*t)
        return before[2]+alpha*(target.boundary-before[2]),q,alpha
    def rhs(t, augmented):
        xy = augmented[:2]
        sensitivity = augmented[2:].reshape(2,5)
        b,q,alpha = boundary(t)
        c,p,cx,px,cb,pb,_ = operator.channels(float(xy[0]),b)
        fx = -operator.damping-operator.restoring*cx-operator.risk_weight*px
        fb = -operator.restoring*cb-operator.risk_weight*pb
        matrix = np.array([[fx,-1.],[operator.epsilon,-operator.epsilon*operator.gamma]])
        tangent = matrix@sensitivity
        tangent[0] += np.array([0.,0.,fb*q,1.,fb*alpha*target.db_dcost])
        field = [control[0]-operator.damping*xy[0]-operator.restoring*c-
                 operator.risk_weight*p-xy[1],
                 operator.epsilon*(xy[0]-operator.gamma*xy[1])]
        return np.r_[field,tangent.ravel()]
    def lower(t, augmented):
        return augmented[0]-boundary(t)[0]
    def upper(t, augmented):
        return augmented[0]-operator.model.upper
    solution = solve_ivp(rhs,(0.,operator.dt),initial,method='DOP853',
        rtol=settings['rtol'],atol=settings['atol'],
        max_step=operator.dt/settings['max_step_divisor'],
        events=(lower,upper),dense_output=True)
    if not solution.success:
        raise ArithmeticError('continuous augmented reference failed: '+solution.message)
    b,q,alpha = boundary(operator.dt)
    after = np.r_[solution.y[:2,-1],b]
    state_jacobian = np.vstack((solution.y[2:,-1].reshape(2,5),
        [0.,0.,q,0.,alpha*target.db_dcost]))
    observation = operator.observation(after)
    full_jacobian = np.vstack((state_jacobian,observation.jacobian@state_jacobian))
    event_rows = []
    for kind,events in zip(('lower','upper'),solution.t_events):
        for t in events:
            y = solution.sol(t)
            bt,_,_ = boundary(float(t))
            xdot = rhs(float(t),y)[0]
            speed = xdot-operator.relaxation*(target.boundary-bt) if kind=='lower' else xdot
            event_rows.append(dict(contact=kind,time=float(t),speed=float(speed),
                x=float(y[0]),v=float(y[1]),boundary=float(bt),
                contact_residual=float(y[0]-bt if kind=='lower' else y[0]-operator.model.upper)))
    return dict(value=np.r_[after,observation.value],jacobian=full_jacobian,
                events=event_rows,rhs_evaluations=solution.nfev,
                settings=settings,accepted_steps=len(solution.t)-1)


def run():
    start,cpu = time.perf_counter(),time.process_time()
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    source_names = [*protocol['frozen_dependencies'],
                    'fixed_upper_moving_contacts_20261222/contact_study.py',
                    'fixed_upper_moving_contacts_20261222/PROTOCOL.json']
    sources = {name:sha((BASE/name).read_bytes()) for name in source_names}
    for name,expected in protocol['frozen_dependencies'].items():
        if sources[name] != expected:
            raise ValueError('qualified dependency changed: '+name)
    base_operator = MovingPhase(dt=protocol['macro_duration'])
    b0 = base_operator.model.solve_cost(protocol['initial_boundary_cost']).boundary
    work = dict(successful_steps=0,successful_step_pullbacks=0,
                reference_rhs_evaluations=0,real_data_rows=0,parameter_updates=0)
    def step(operator,before,control):
        trace = operator.step(before,control)
        work['successful_steps'] += 1
        return trace
    def full_jacobian(operator,trace):
        rows = []
        for row in range(7):
            terminal,output = np.zeros(3),np.zeros(4)
            if row<3:
                terminal[row]=1.
            else:
                output[row-3]=1.
            adjoint=operator.pullback(trace,terminal=terminal,output=output)
            work['successful_step_pullbacks'] += 1
            rows.append(np.r_[adjoint['state'],adjoint['control']])
        return np.array(rows)
    arrays,fixtures = {},[]
    gates = protocol['gates']
    for spec in protocol['fixtures']:
        name=spec['name']
        x0 = b0-.03 if name=='lower' else base_operator.model.upper-.03
        before=np.array([x0,spec['v'],b0])
        control=np.array([spec['drive'],spec['target_cost']])
        references=[continuous_reference(base_operator,before,control,setting)
                    for setting in protocol['reference']]
        for ref in references:
            work['reference_rhs_evaluations'] += ref['rhs_evaluations']
        reference=references[-1]
        value_disagreement=float(np.linalg.norm(references[0]['value']-reference['value']))
        gradient_disagreement=float(np.linalg.norm(references[0]['jacobian']-reference['jacobian']))
        events=[event for event in reference['events'] if event['contact']==name]
        levels,fd_results = [],[]
        arrays[name+'_initial']=before
        arrays[name+'_control']=control
        for index,ref in enumerate(references):
            arrays[name+f'_reference_{index}_value']=ref['value']
            arrays[name+f'_reference_{index}_jacobian']=ref['jacobian']
        for substeps in protocol['substeps']:
            operator=replace(base_operator,substeps=substeps)
            trace=step(operator,before,control)
            jacobian=full_jacobian(operator,trace)
            value=np.r_[trace.after,trace.observation.value]
            stage_x=trace.stage_states[:,:,0]
            lower_distance=stage_x-trace.stage_boundaries
            upper_distance=stage_x-operator.model.upper
            row=dict(substeps=substeps,h=operator.dt/substeps,
                value_l2_error=float(np.linalg.norm(value-reference['value'])),
                gradient_l2_error=float(np.linalg.norm(jacobian-reference['jacobian'])),
                gradient_maximum_scaled_error=scaled(jacobian,reference['jacobian']),
                minimum_stage_contact_distance=float(np.minimum(abs(lower_distance),abs(upper_distance)).min()),
                contact_grid_fractions=[float((event['time']/operator.dt*substeps)%1) for event in events])
            levels.append(row)
            prefix=name+f'_{substeps}_'
            arrays[prefix+'value']=value
            arrays[prefix+'jacobian']=jacobian
            arrays[prefix+'stage_states']=trace.stage_states
            arrays[prefix+'stage_boundaries']=trace.stage_boundaries
            if substeps in protocol['finite_difference']['substeps']:
                packed=np.r_[before,control]
                numerical=np.empty_like(jacobian)
                width=protocol['finite_difference']['width']
                for coordinate in range(5):
                    delta=np.zeros(5);delta[coordinate]=width
                    plus,minus=packed+delta,packed-delta
                    high=step(operator,plus[:3],plus[3:])
                    low=step(operator,minus[:3],minus[3:])
                    numerical[:,coordinate]=(np.r_[high.after,high.observation.value]-
                                             np.r_[low.after,low.observation.value])/(2*width)
                fd_results.append(dict(substeps=substeps,width=width,
                    maximum_scaled_error=scaled(jacobian,numerical)))
                arrays[prefix+'fd_jacobian']=numerical
        ratios={}
        for key in ('value_l2_error','gradient_l2_error'):
            ratios[key]=[left[key]/right[key] if right[key] else None
                         for left,right in zip(levels[:-1],levels[1:])]
        checks=dict(
            one_transversal_required_contact=len(events)==gates['required_contact_count'] and
                all(abs(event['speed'])>=gates['minimum_crossing_speed'] for event in events),
            reference_value_agreement=value_disagreement<gates['reference_value_disagreement'],
            reference_gradient_agreement=gradient_disagreement<gates['reference_jacobian_disagreement'],
            value_refines=levels[-1]['value_l2_error']<
                gates['finest_to_coarsest_value_ratio_max']*levels[0]['value_l2_error'],
            gradient_refines=levels[-1]['gradient_l2_error']<
                gates['finest_to_coarsest_jacobian_ratio_max']*levels[0]['gradient_l2_error'],
            finite_difference=all(row['maximum_scaled_error']<
                protocol['finite_difference']['scaled_error_gate'] for row in fd_results))
        fixtures.append(dict(name=name,initial=before.tolist(),control=control.tolist(),
            references=[{key:value for key,value in ref.items()
                         if key not in ('value','jacobian')} for ref in references],
            reference_value_disagreement=value_disagreement,
            reference_jacobian_disagreement=gradient_disagreement,
            levels=levels,successive_error_ratios=ratios,finite_difference=fd_results,checks=checks))
    unchanged=sources=={name:sha((BASE/name).read_bytes()) for name in source_names}
    checks=dict(source_identity=unchanged,
        all_predeclared_fixture_checks=all(all(fixture['checks'].values()) for fixture in fixtures))
    report=dict(schema='hepta.hcsn.fixed-H.moving-contact-study.qualification.v1',
        status='passed' if all(checks.values()) else 'failed',
        sources_sha256=sources,protocol=protocol,configuration=base_operator.configuration(),
        checks=checks,fixtures=fixtures,work=work,
        timing=dict(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
            platform=platform.platform()),
        interpretation=[
            'two predeclared transverse C1 contact paths; no fit or parameter search',
            'finite-difference checks concern the exact finite RK4 map',
            'continuous reference sensitivity solves the variational ODE and is continuous through contacts',
            'reference tolerance agreement is numerical evidence, not an interval error enclosure',
            'contact position relative to each grid may produce nonmonotone errors and ratios',
            'interior fourth-order observations are not asserted for contact-crossing paths'])
    return report,arrays


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    tensor=args.output.with_suffix('.npz')
    if args.output.exists() or tensor.exists():
        raise FileExistsError('fresh JSON and NPZ output paths required')
    report,arrays=run()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(tensor,**arrays)
    report['tensor_artifact']=dict(filename=tensor.name,sha256=sha(tensor.read_bytes()),
        arrays={name:dict(shape=list(a.shape),dtype=str(a.dtype),sha256=sha(a.tobytes()))
                for name,a in arrays.items()})
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],
        fixtures=[dict(name=f['name'],checks=f['checks'],
            reference_value_disagreement=f['reference_value_disagreement'],
            reference_jacobian_disagreement=f['reference_jacobian_disagreement'],
            events=f['references'][-1]['events'],levels=f['levels'],
            ratios=f['successive_error_ratios'],finite_difference=f['finite_difference'])
            for f in report['fixtures']],work=report['work'],timing=report['timing'])))
    raise SystemExit(0 if report['status']=='passed' else 1)
