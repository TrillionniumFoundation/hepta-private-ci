"""Independent numerical qualifications of the HX-to-renewal bridge."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
from scipy.linalg import expm, expm_frechet
import model


def scaled(actual,reference):
    return float(np.max(np.abs(np.asarray(actual)-reference)/(1+np.abs(reference))))


def reference_step(state,channels,dt):
    c,p,h=channels
    a=np.array([[-.75,.75*.25*h,0,.75*(3*c+9*p)/16],
                [0,-(.5+h),0,.5],[0,h,0,0],[0,0,0,0]],dtype=float)
    z=np.r_[state,0.,1.]
    transition=expm(a*dt)
    value=(transition@z)[:3]
    perturbations=[]
    for column in range(3):
        da=np.zeros((4,4))
        if column==0: da[0,3]=.75*3/16
        elif column==1: da[0,3]=.75*9/16
        else: da[0,1]=.75*.25;da[1,1]=-1;da[2,1]=1
        perturbations.append((expm_frechet(a*dt,da*dt,compute_expm=False)@z)[:3])
    return value,transition[:3,:2],np.stack(perturbations,axis=1),(a@transition@z)[:3]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default=str(Path(__file__).with_name('RESULTS.local.json')))
    parser.add_argument('--oracle',default=str(Path(__file__).resolve().parents[1]/'rollover_oracle_20261228/oracle.py'))
    args=parser.parse_args()
    spec=importlib.util.spec_from_file_location('hx_renewal_independent_oracle',args.oracle)
    oracle=importlib.util.module_from_spec(spec);sys.modules[spec.name]=oracle;spec.loader.exec_module(oracle)
    rng=np.random.default_rng(29122026);started=time.perf_counter()
    report={'seed':29122026,'kernel_blob':model.KERNEL_BLOB,'profile':{'x':[model.X_MIN,model.X_MAX],'neural_duration':[0,model.DT_MAX]},
            'semantics':'Static qualified HX features driving a separate neural-time renewal model; F is not a physical hazard, G is not a vanilla put.'}
    profiles=[model.kernel.BASE.copy()]
    # A bounded subset plus explicit rejected cases. Full parameter-box
    # coverage is neither required nor claimed by these finite tests.
    for _ in range(40):
        p=model.kernel.BASE.copy()
        p[:3]=rng.uniform([.045,.015,.12],[.12,.12,.6])
        p[3:6]=rng.uniform([.05,.05,.001],[.75,.5,.07])
        p[6:]=rng.uniform([.15,2.,35.],[5.,9.,95.])
        profiles.append(p)
    accepted=[];rejected=[];oracle_errors=[];min_equity=math.inf;minimum_margins=np.full(2,np.inf)
    for index,p in enumerate(profiles):
        try:
            feature=model.features(p,.4)
        except ValueError as exc:
            rejected.append({'profile':index,'reason':str(exc)});continue
        accepted.append(p)
        op=oracle.Parameters(*map(float,p));ob=oracle.boundary(op)['boundary']
        minimum_margins=np.minimum(minimum_margins,feature['stopping_margins'])
        for x in np.geomspace(model.X_MIN,model.X_MAX,17):
            f=model.features(p,float(x));of,og=oracle.first_passage(op,float(x))
            oracle_errors.append(scaled(f['raw'][[0,2,3]],np.array([ob,of,og])))
            min_equity=min(min_equity,float(f['raw'][1]))
    assert len(accepted)>=10
    assert max(oracle_errors)<2e-8
    assert min_equity>=0
    report['hx_reference']={'profiles_requested':len(profiles),'admitted':len(accepted),'outside_sufficient_domain_or_original_kernel':rejected,
                            'points_per_admitted_profile':17,'max_scaled_b_F_G_error':max(oracle_errors),'minimum_sampled_equity':min_equity,
                            'minimum_stopping_margins':minimum_margins.tolist(),'domain_note':'The theorem is global under its assumptions; the numerical positivity grid is finite.'}
    # R11 is a different computation from the independent killed-resolvent
    # boundary oracle. Its normalized channel derivatives are also checked
    # against finite differences without reusing the quotient derivative.
    channel_fd=[]
    for x in (.003,.2,1.5):
        p=model.kernel.BASE.copy();actual=model.features(p,x)['channel_jacobian']
        for col in range(10):
            h=1e-5*max(1.,abs(p[col])) if col<9 else 1e-6
            plus=p.copy();minus=p.copy();xp=x;xm=x
            if col<9:plus[col]+=h;minus[col]-=h
            else:xp+=h;xm-=h
            fd=(model.features(plus,xp)['channels']-model.features(minus,xm)['channels'])/(2*h)
            channel_fd.append(scaled(actual[:,col],fd))
    assert max(channel_fd)<2e-6
    report['channel_jacobian']={'directions':len(channel_fd),'maximum_scaled_central_difference_error':max(channel_fd)}
    cases=[]
    for dt in (0.,1e-12,1e-7,.001,.1,1.,10.,100.,1e4):
        for h in (0.,.25-1e-12,.25,.25+1e-12,1.):
            cases.append((np.array([.0,.0]),np.array([.2,.8,h]),dt))
            cases.append((np.array([1.,1.]),np.array([.0,.0,h]),dt))
    for _ in range(70):
        cases.append((rng.uniform(size=2),rng.uniform(size=3),10**rng.uniform(-7,4)))
    errors=np.zeros(4);contraction_violation=0.;range_violation=0.
    for state,channels,dt in cases:
        step=model.frozen_step(state,channels,dt)
        reference=reference_step(state,channels,dt)
        actual=(step['value'],step['state_jacobian'],step['channel_jacobian'],step['duration_jacobian'])
        errors=np.maximum(errors,[scaled(v,r) for v,r in zip(actual,reference)])
        contraction_violation=max(contraction_violation,np.linalg.norm(step['state_jacobian'][:2],ord=np.inf)-math.exp(-.5*dt))
        range_violation=max(range_violation,-min(step['state']),max(step['state'])-1,-step['events'],step['events']-dt)
    assert max(errors)<2e-8,errors
    assert contraction_violation<2e-13 and range_violation<2e-12
    report['frozen_step']={'cases':len(cases),'reference':'Independent 4x4 matrix exponential and Frechet derivatives',
                           'maximum_scaled_errors':dict(zip(('values','state_jacobian','channel_jacobian','duration_jacobian'),errors.tolist())),
                           'maximum_contraction_violation':max(0.,float(contraction_violation)),'maximum_invariance_violation':max(0.,float(range_violation)),
                           'tested_equal_rate_h':.25,'tested_longest_duration':1e4}
    p=model.kernel.BASE.copy();xs=rng.uniform(.03,1.3,24);dts=10**rng.uniform(-2,1,24);dts[5]=0.
    initial=np.array([.31,.82]);result=model.sequence(p,xs,dts,initial)
    sequence_errors=[];fd_discrepancies=[]
    for col in range(10):
        derivatives=[]
        for factor in (1e-5,5e-6):
            h=factor*max(1.,abs(p[col])) if col<9 else factor
            pp=p.copy();pm=p.copy();xp=xs.copy();xm=xs.copy()
            if col<9:pp[col]+=h;pm[col]-=h
            else:xp+=h;xm-=h
            derivatives.append((model.sequence(pp,xp,dts,initial)['value']-model.sequence(pm,xm,dts,initial)['value'])/(2*h))
        sequence_errors.append(scaled(result['jacobian'][:,col],derivatives[1]))
        fd_discrepancies.append(scaled(derivatives[0],derivatives[1]))
    assert max(sequence_errors)<3e-6,sequence_errors
    assert max(fd_discrepancies)<3e-6
    report['sequence_total_gradient']={'tokens':len(xs),'shared_parameter_columns':list(model.COLUMNS),'durations_and_initial_state':'fixed',
                                       'maximum_scaled_finite_difference_error':max(sequence_errors),'two_step_size_maximum_discrepancy':max(fd_discrepancies),
                                       'final_state_and_total_events':result['value'].tolist(),'elapsed_neural_time':float(dts.sum())}
    invalid=0
    bad_calls=[lambda:model.features(p,0.),lambda:model.features(p,3.1),lambda:model.features(p,float('nan')),
               lambda:model.frozen_step([-.1,.5],[.2,.2,.2],1),lambda:model.frozen_step([.5,.5],[.2,1.1,.2],1),
               lambda:model.frozen_step([.5,.5],[.2,.2,.2],1e4+1),lambda:model.frozen_step([.5,.5],[.2,.2,.2],float('nan')),
               lambda:model.sequence(p,[],[])]
    for call in bad_calls:
        try:call()
        except ValueError:invalid+=1
    assert invalid==len(bad_calls)
    report['invalid_input_rejections']=invalid
    report['source_sha256']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ('model.py','qualify.py')}
    report['elapsed_seconds']=time.perf_counter()-started
    report['all_checks_passed']=True
    report['scope']='Finite F64 qualifications and conditional mathematical guarantees; no multimodal quality, BP replacement, or hardware speed claim.'
    Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
