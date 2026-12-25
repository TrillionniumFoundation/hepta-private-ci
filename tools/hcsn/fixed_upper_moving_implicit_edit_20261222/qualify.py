"""Predeclared synthetic qualification of moving-boundary implicit editing."""
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import argparse
from dataclasses import replace
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import time
from unittest.mock import patch
import mpmath as mp
import numpy as np
import scipy
from implicit import MovingImplicit,MovingPhase
from moving import FixedUpperModel
from edit import prepare_targets,realize,verify_realization
from bounds import ExactFields,complete_budget

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def sha(raw):return hashlib.sha256(raw).hexdigest()


def scaled(a,b):
    return float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)),initial=0.))


def value(step):
    return np.r_[step.after,step.observation.value]


def full_jacobian(operator,step):
    rows=[]
    for k in range(7):
        terminal,output=np.zeros(3),np.zeros(4)
        if k<3:terminal[k]=1
        else:output[k-3]=1
        bar=operator.pullback(step,terminal=terminal,output=output)
        rows.append(np.r_[bar['state'],bar['control']])
    return np.array(rows)


def run():
    begin,cpu=time.perf_counter(),time.process_time()
    protocol=json.loads((HERE/'PROTOCOL.json').read_text())
    names=[*protocol['frozen_dependencies'],
        *['fixed_upper_moving_implicit_edit_20261222/'+name for name in
          ('implicit.py','bounds.py','edit.py','qualify.py','PROTOCOL.json')]]
    sources={name:sha((BASE/name).read_bytes()) for name in names}
    for name,digest in protocol['frozen_dependencies'].items():
        if sources[name]!=digest:raise ValueError('frozen dependency changed: '+name)
    op=MovingImplicit();p=op.phase;lo,hi=p.boundary_box
    arrays={};checks={};details={}
    work=dict(successful_steps=0,root_equation_evaluations=0,verification_pullbacks=0,
        synthetic_weight_edits=0,edit_step_calls=0,edit_pullback_calls=0,edit_cost_inverses=0,
        real_data_rows=0,real_data_parameter_updates=0)
    original_step,original_reverse=MovingImplicit.step,MovingImplicit.pullback
    energy_gaps=[];root_residuals=[]
    def tracked_step(self,*args,**kwargs):
        result=original_step(self,*args,**kwargs)
        work['successful_steps']+=1
        work['root_equation_evaluations']+=result.function_evaluations
        energy_gaps.append(result.energy_after-result.energy_upper)
        root_residuals.append(abs(result.root_residual))
        return result
    def tracked_reverse(self,*args,**kwargs):
        result=original_reverse(self,*args,**kwargs)
        work['verification_pullbacks']+=1
        return result
    def forbidden(*args,**kwargs):
        raise AssertionError('neural step/reverse and cost inverse are forbidden inside editing')
    def guarded_edit(features,before,pairs,prior):
        with patch.object(MovingImplicit,'step',forbidden),patch.object(MovingImplicit,'pullback',forbidden),patch.object(FixedUpperModel,'solve_cost',forbidden):
            result=realize(op,features,before,pairs,prior,strength=protocol['ridge_strength'])
        work['synthetic_weight_edits']+=1
        return result
    with patch.object(MovingImplicit,'step',tracked_step),patch.object(MovingImplicit,'pullback',tracked_reverse):
        ratios=[]
        for b in np.linspace(lo,hi,11):
            for x in (b-.2,b,b+.01,(b+p.model.upper)/2,p.model.upper-.01,p.model.upper,p.model.upper+.3):
                c,r,cx,px,cb,pb,_=p.channels(float(x),float(b))
                ratios.append([abs(cx)/op.constants['call_spatial_max'],
                    abs(px)/op.constants['risk_spatial_max'],
                    abs(cb)/op.constants['call_shape_max'],abs(pb)/op.constants['risk_shape_max']])
        ratios=np.array(ratios);arrays['field_bound_ratios']=ratios
        checks['uniform_field_bounds_sampled']=bool(np.max(ratios)<=1+1e-12)
        details['field_bound_maximum_ratios']=np.max(ratios,axis=0).tolist()
        b0=lo+.45*(hi-lo);target=lo+.62*(hi-lo)
        old=np.array([-.15,.04,b0]);control=np.array([1.1,target])
        derivative_rows=[];reference_rows=[]
        for name in protocol['derivative']['cases']:
            before,used=old.copy(),control.copy()
            if name!='interior':
                bn=op.boundary_endpoint(before[2],used[1])
                z=bn if name=='lower_contact' else p.model.upper
                before[0]=z-.03
                vn=(before[1]+op.h*p.epsilon*z)/op.constants['denominator']
                c,r,*_=p.channels(z,bn)
                used[0]=(z-before[0])/op.h+p.damping*z+p.restoring*c+p.risk_weight*r+vn
            step=op.step(before,used);analytic=full_jacobian(op,step)
            packed=np.r_[before,used];width=protocol['derivative']['width']
            central=np.empty_like(analytic);left=np.empty_like(analytic);right=np.empty_like(analytic)
            origin=value(step)
            for coordinate in range(5):
                delta=np.zeros(5);delta[coordinate]=width
                plus,minus=packed+delta,packed-delta
                a=value(op.step(plus[:3],plus[3:]));b=value(op.step(minus[:3],minus[3:]))
                central[:,coordinate]=(a-b)/(2*width)
                if name!='interior':
                    pp,mm=packed+2*delta,packed-2*delta
                    aa=value(op.step(pp[:3],pp[3:]));bb=value(op.step(mm[:3],mm[3:]))
                    right[:,coordinate]=(-3*origin+4*a-aa)/(2*width)
                    left[:,coordinate]=(3*origin-4*b+bb)/(2*width)
            raw=scaled(analytic,central)
            row=dict(case=name,raw_central_error=raw)
            if name=='interior':error=raw
            else:
                row.update(left_error=scaled(analytic,left),right_error=scaled(analytic,right))
                error=max(row['left_error'],row['right_error'])
                arrays[name+'_left_fd']=left;arrays[name+'_right_fd']=right
            row['qualified_scaled_error']=error;derivative_rows.append(row)
            arrays[name+'_analytic']=analytic;arrays[name+'_central_fd']=central
            with mp.workdps(90):
                exact=ExactFields(op)
                bnext=exact.q*mp.mpf(float(before[2]))+exact.alpha*mp.mpf(float(used[1]))
                oldmp=tuple(mp.mpf(float(v)) for v in before)
                drive=mp.mpf(float(used[0]))
                def equation(z):
                    c,r=exact.channels(z,bnext)
                    return exact.d*z+exact.h*exact.A*c+exact.h*exact.B*r-(oldmp[0]+exact.h*drive-exact.h*oldmp[1]/exact.den)
                z=mp.findroot(equation,tuple(mp.mpf(float(v)) for v in step.root_bracket),
                              solver='anderson',tol=mp.mpf('1e-65'),maxsteps=250,verify=True)
                vn=(oldmp[1]+exact.h*exact.epsilon*z)/exact.den
                c,r=exact.channels(z,bnext)
                reference=np.array(list(map(float,(z,vn,bnext,c,r,z-bnext,bnext))))
                reference_error=scaled(origin,reference)
                reference_rows.append(dict(case=name,maximum_scaled_error=reference_error))
                arrays[name+'_mp_reference']=reference
        checks['local_shape_and_state_vjp']=all(row['qualified_scaled_error']<protocol['derivative']['scaled_gate'] for row in derivative_rows)
        checks['independent_90_digit_root']=max(row['maximum_scaled_error'] for row in reference_rows)<2e-12
        details['local_derivatives']=derivative_rows;details['independent_roots']=reference_rows
        count=protocol['anchors'];index=np.arange(count)
        features=np.column_stack((np.sin(.37*index),np.cos(.21*index),((index%5)-2)/2))
        design=np.column_stack((features,np.ones(count)))
        prior=np.array(protocol['prior']);teacher=prior+np.array(protocol['teacher_delta'])
        boundary=lo+(hi-lo)*(.2+.6*index/(count-1))
        old_states=np.column_stack((boundary+.18+.05*np.sin(.31*index),
                                    .03*np.cos(.29*index),boundary))
        teacher_raw=design@teacher;teacher_controls=op.raw_control(teacher_raw)
        teacher_steps=[op.step(a,c) for a,c in zip(old_states,teacher_controls)]
        pairs=np.array([step.observation.value[[2,1]] for step in teacher_steps])
        edited=guarded_edit(features,old_states,pairs,prior)
        verified=verify_realization(op,edited,digits=protocol['high_precision_budget_digits'][0])
        inverse_error=scaled(edited.plan.raw_targets,teacher_raw)
        slack=protocol['numeric_comparison_slack']
        checks['teacher_inverse']=inverse_error<2e-11
        checks['teacher_state_and_pair_budgets']=verified['maximum_bound_excess']<=slack
        normal=design.T@edited.residual+edited.strength*(edited.theta-prior)
        smin=edited.singular_values[-1] if edited.rank==design.shape[1] else 0.
        parameter_bound=(np.linalg.norm(design,2)*np.linalg.norm(edited.plan.raw_targets-design@teacher)+
            edited.strength*np.linalg.norm(prior-teacher)+np.linalg.norm(normal))/(smin*smin+edited.strength)
        parameter_error=float(np.linalg.norm(edited.theta-teacher))
        checks['teacher_parameter_bound']=parameter_error<=parameter_bound+slack
        repeated=[]
        for i,step in enumerate(verified['steps']):
            repeated.append(complete_budget(op,edited.plan.before[i],edited.plan.desired_state[i],
                edited.plan.desired_observation[i],edited.plan.raw_targets[i],edited.plan.target_boundaries[i],
                edited.plan.before[i],verified['actual_raw'][i],step,digits=protocol['high_precision_budget_digits'][1]))
        bound80=np.array([budget['state']+budget['observation'] for budget in verified['budgets']])
        bound160=np.array([budget['state']+budget['observation'] for budget in repeated])
        precision_error=scaled(bound80,bound160)
        checks['budget_precision_agreement']=precision_error<1e-12
        residual_names=sorted(verified['budgets'][0]['residuals'])
        residual80=np.array([[budget['residuals'][key] for key in residual_names] for budget in verified['budgets']])
        details['teacher']=dict(inverse_scaled_error=inverse_error,normal_scaled_residual=edited.normal_scaled_residual,
            parameter_error=parameter_error,parameter_bound=float(parameter_bound),
            maximum_pair_error=float(np.max(verified['pair_error'])),
            maximum_pair_bound=float(np.max(verified['pair_bound'])),
            maximum_bound_excess=verified['maximum_bound_excess'],
            budget_precision_scaled_disagreement=precision_error,
            irreducible_control_target_norm=float(np.linalg.norm(edited.irreducible_target_residual)),
            budget_residual_names=residual_names,maximum_residual_by_name=dict(zip(residual_names,np.max(abs(residual80),axis=0).tolist())))
        arrays.update(features=features,prior=prior,teacher=teacher,teacher_raw=teacher_raw,
            old_states=old_states,desired_pairs=pairs,theta=edited.theta,
            recovered_raw_targets=edited.plan.raw_targets,desired_states=edited.plan.desired_state,
            desired_observations=edited.plan.desired_observation,
            required_targets=edited.plan.target_boundaries,ridge_residual=edited.residual,
            budget80=bound80,budget160=bound160,budget_residuals=residual80,
            teacher_states=verified['states'],teacher_observations=verified['observations'],
            teacher_state_errors=verified['state_error'],teacher_observation_errors=verified['observation_error'])
        shifted_old=old_states+np.array(protocol['old_state_drift'])
        drifted=verify_realization(op,edited,before=shifted_old)
        old_unqualified_excess=float(np.max(drifted['pair_error']-verified['pair_bound']))
        checks['state_drift_complete_budget']=drifted['maximum_bound_excess']<=slack
        checks['unchanged_state_bound_negative_control']=old_unqualified_excess>1e-4
        details['old_state_drift']=dict(delta=protocol['old_state_drift'],
            maximum_error=float(np.max(drifted['pair_error'])),
            maximum_new_bound=float(np.max(drifted['pair_bound'])),
            old_bound_violation=old_unqualified_excess,
            complete_bound_excess=drifted['maximum_bound_excess'])
        arrays.update(drifted_old_states=shifted_old,drifted_states=drifted['states'],
            drifted_pair_error=drifted['pair_error'],drifted_pair_bound=drifted['pair_bound'])
        changed_features=features+np.array(protocol['feature_drift'])
        feature_case=verify_realization(op,edited,features=changed_features)
        checks['feature_drift_full_control_residual']=feature_case['maximum_bound_excess']<=slack
        details['feature_drift']=dict(delta=protocol['feature_drift'],
            maximum_error=float(np.max(feature_case['pair_error'])),
            maximum_bound=float(np.max(feature_case['pair_bound'])),
            complete_bound_excess=feature_case['maximum_bound_excess'],
            affine_identity_roundoff=float(np.max(np.abs(feature_case['affine_decomposition_roundoff']))))
        arrays.update(changed_features=changed_features,feature_drift_pair_error=feature_case['pair_error'],
            feature_drift_pair_bound=feature_case['pair_bound'],
            feature_drift_raw_residual=feature_case['actual_raw_residual'])
        rank_one=guarded_edit(features[:1],old_states[:1],pairs[:1],prior)
        a=rank_one.design[0]
        closed=prior+a[:,None]*(rank_one.plan.raw_targets[0]-a@prior)/(rank_one.strength+a@a)
        rank_one_error=scaled(rank_one.theta,closed)
        checks['rank_one_closed_form']=rank_one_error<2e-12
        details['rank_one_closed_form_scaled_error']=rank_one_error
        arrays.update(rank_one_theta=rank_one.theta,rank_one_closed=closed)
        conflict_features=np.repeat(features[:1],2,axis=0)
        conflict_before=np.repeat(old_states[:1],2,axis=0)
        conflict_raw=np.array(protocol['contradictory_raw_controls'])
        conflict_controls=op.raw_control(conflict_raw)
        conflict_goals=np.array([op.step(a,c).observation.value[[2,1]]
            for a,c in zip(conflict_before,conflict_controls)])
        conflict=guarded_edit(conflict_features,conflict_before,conflict_goals,prior)
        conflict_result=verify_realization(op,conflict)
        floor=float(np.max(np.abs(conflict_goals[0]-conflict_goals[1]))/2)
        conflict_error=float(np.max(conflict_result['pair_error']))
        irreducible=float(np.linalg.norm(conflict.irreducible_target_residual))
        checks['contradictory_anchors_retained']=irreducible>1e-3 and conflict_error>=floor-slack
        checks['contradictory_anchor_bounds']=conflict_result['maximum_bound_excess']<=slack
        details['contradictory_anchors']=dict(irreducible_raw_target_norm=irreducible,
            unavoidable_pair_linf=floor,observed_pair_linf=conflict_error,
            maximum_pair_bound=float(np.max(conflict_result['pair_bound'])),
            complete_bound_excess=conflict_result['maximum_bound_excess'])
        arrays.update(conflict_features=conflict_features,conflict_before=conflict_before,
            conflict_goals=conflict_goals,conflict_theta=conflict.theta,
            conflict_residual=conflict.residual,conflict_irreducible=conflict.irreducible_target_residual,
            conflict_pair_error=conflict_result['pair_error'],conflict_pair_bound=conflict_result['pair_bound'])
        energy_sweep=[]
        for k in range(32):
            fraction=k/31
            before=np.array([-3+6*fraction,2*math.sin(.7*k),lo+(hi-lo)*fraction])
            control=np.array([3*math.sin(.43*k),lo+(hi-lo)*(1-fraction)])
            step=op.step(before,control)
            energy_sweep.append([step.energy_before,step.energy_after,step.energy_upper,
                *step.dynamic_residual,step.root_residual,step.boundary_residual])
        arrays['energy_sweep']=np.array(energy_sweep)
        zero=MovingImplicit(replace(p,restoring=0.,risk_weight=0.))
        zero_before=np.array([-.4,.12,b0]);zero_control=np.array([-.3,target])
        zero_step=zero.step(zero_before,zero_control)
        exact_z=(zero_before[0]+zero.h*zero_control[0]-
            zero.h*zero_before[1]/zero.constants['denominator'])/zero.constants['d']
        exact_v=(zero_before[1]+zero.h*p.epsilon*exact_z)/zero.constants['denominator']
        zero_error=scaled(zero_step.after,np.array([exact_z,exact_v,
            zero.boundary_endpoint(zero_before[2],zero_control[1])]))
        checks['zero_channel_linear_oracle']=zero_error<2e-14
        details['zero_channel_linear_scaled_error']=zero_error
        arrays['zero_channel_after']=zero_step.after
        rejection=[]
        def reject(name,call):
            try:call()
            except (ValueError,ArithmeticError) as error:
                rejection.append(dict(case=name,rejected=True,type=type(error).__name__,reason=str(error)))
            else:rejection.append(dict(case=name,rejected=False))
        sample=old_states[:1];sample_margin=float(pairs[0,0])
        reach_lo=op.boundary_endpoint(sample[0,2],lo)
        reach_hi=op.boundary_endpoint(sample[0,2],hi)
        for label,endpoint in [('lower',reach_lo),('upper',reach_hi)]:
            goal=np.array([[sample_margin,op.geometry.at_margin(sample_margin,endpoint).risk]])
            reject('strict_reachable_'+label,lambda goal=goal:prepare_targets(op,sample,goal))
        for label,endpoint in [('below',.5*(lo+reach_lo)),('above',.5*(hi+reach_hi))]:
            goal=np.array([[sample_margin,op.geometry.at_margin(sample_margin,endpoint).risk]])
            reject('outside_reachable_'+label,lambda goal=goal:prepare_targets(op,sample,goal))
        reject('risk_outside_image',lambda:prepare_targets(op,sample,np.array([[sample_margin,2.]])))
        reject('wrong_target_shape',lambda:prepare_targets(op,sample,np.zeros((1,3))))
        bad_state=sample.copy();bad_state[0,2]=hi+.1
        reject('old_boundary_outside_box',lambda:prepare_targets(op,bad_state,pairs[:1]))
        reject('nonpositive_regularizer',lambda:realize(op,features,old_states,pairs,prior,strength=0.))
        bad_features=features.copy();bad_features[0,0]=math.nan
        reject('nonfinite_features',lambda:realize(op,bad_features,old_states,pairs,prior))
        impossible_weight=2*op.constants['d']/(op.h*op.constants['risk_spatial_max'])
        reject('nonpositive_unique_root_margin',lambda:MovingImplicit(replace(p,risk_weight=impossible_weight)))
        other=MovingImplicit(replace(p,dt=p.dt*1.01))
        reject('cross_configuration_edit',lambda:verify_realization(other,edited))
        reject('cross_configuration_pullback',lambda:other.pullback(teacher_steps[0]))
        reject('mutable_weight_snapshot',lambda:edited.theta.setflags(write=True))
        checks['all_invalid_calls_rejected']=all(row['rejected'] for row in rejection)
        details['rejections']=rejection
        checks['residual_corrected_energy_bound']=max(energy_gaps)<=slack
        details['energy']=dict(maximum_gap=float(max(energy_gaps)),
            maximum_scalar_residual=float(max(root_residuals)),
            scope='finite binary64 evaluations with explicit dynamic residual correction; not interval arithmetic')
        arrays['all_energy_gaps']=np.array(energy_gaps)
        arrays['all_scalar_residuals']=np.array(root_residuals)
    checks['zero_neuron_updates_during_edit']=all(work[name]==0 for name in
        ('edit_step_calls','edit_pullback_calls','edit_cost_inverses'))
    checks['source_identity']=all(sha((BASE/name).read_bytes())==digest for name,digest in sources.items())
    checks={name:bool(value) for name,value in checks.items()}
    report=dict(schema='hepta.hcsn.fixed-H.moving-implicit-edit.qualification.v1',
        created_utc=datetime.now(timezone.utc).isoformat(),
        status='passed' if all(checks.values()) else 'failed',checks=checks,
        configuration=op.configuration(),protocol=protocol,sources=sources,
        details=details,work=work,
        elapsed_seconds=time.perf_counter()-begin,cpu_seconds=time.process_time()-cpu,
        environment=dict(python=platform.python_version(),platform=platform.platform(),
            numpy=np.__version__,scipy=scipy.__version__,mpmath=mp.__version__,
            executable=__import__('sys').executable,
            blas_threads={name:os.environ[name] for name in
                ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}),
        limitations=['Known internal next-state targets, not label-derived credit assignment.',
            'Endpoint implicit-Euler dynamics differ from the frozen moving-boundary RK4 model.',
            'Error budgets include target/actual residuals and old-state or feature drift.',
            'High precision and finite-difference agreement do not establish an interval floating-point certificate.',
            'No real dataset fitting or end-to-end speed comparison.'])
    return report,arrays


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    output=Path(args.output)
    archive=output.with_suffix('.npz')
    if output.exists() or archive.exists():raise FileExistsError('qualification artifacts are append-only')
    report,arrays=run()
    report['arrays']={name:dict(shape=list(value.shape),dtype=str(value.dtype),
        sha256=sha(np.ascontiguousarray(value).tobytes())) for name,value in arrays.items()}
    np.savez_compressed(archive,**arrays)
    report['archive']=dict(filename=archive.name,sha256=sha(archive.read_bytes()),
        bytes=archive.stat().st_size)
    output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],
        derivatives=report['details']['local_derivatives'],teacher=report['details']['teacher'],
        drift=report['details']['old_state_drift'],conflict=report['details']['contradictory_anchors'],
        work=report['work'],seconds=report['elapsed_seconds']),allow_nan=False))
    raise SystemExit(0 if report['status']=='passed' else 1)
