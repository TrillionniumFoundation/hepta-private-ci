"""Preregistered, complete-observation fit: event closed form versus quadrature.

No event-type selection, encoder training, GPU timing, or holdout tuning.
See FIT_PROTOCOL.zh.md for the protocol fixed before generating these data.
"""
import argparse
import hashlib
import json
from math import exp, expm1, inf, log, pi
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
from scipy.optimize import minimize

from piecewise import two_stage
from two_stage_closed import closed_event, environment

TIMES = (.35, .8)
SIGMAS = (.8, 1.1)
TRUE = np.array([.8,.15,-.2,.6,-.4,-.6])
INITIAL = np.array([1.05,0.,.1,0.,.1,0.])
BOUNDS = [( .35,1.4),(-.25,.25)]+[(-1.5,1.5)]*4
SEEDS = (202612031,202612032,202612033)
OPTIONS = dict(ftol=1e-14,gtol=1e-8,maxiter=160,maxls=30)


def hit_time(rng, start, drift, sigma):
    """Sample the possibly defective, continuous first-passage distribution."""
    if drift > 0 and rng.random() > exp(-2*start*drift/(sigma*sigma)):
        return inf
    if drift == 0:
        return (start/(sigma*rng.normal()))**2
    return float(rng.wald(start/abs(drift),(start/sigma)**2))


def killed_endpoint(rng, start, drift, time, sigma):
    """Exact-law rejection sampler conditional on continuous stage survival."""
    variance=sigma*sigma*time
    trials=0
    while True:
        trials+=1
        end=float(rng.normal(start+drift*time,np.sqrt(variance)))
        if end > 0 and rng.random() < -expm1(-2*start*end/variance):
            return end,trials


def generate(rng, count):
    z=rng.uniform(-1,1,(count,3))
    features=np.stack((np.ones_like(z),z),axis=2)
    physical=np.einsum('nij,ij->ni',features,TRUE.reshape(3,2))
    endpoint=np.empty(count,dtype=np.int64)
    elapsed=np.empty(count)
    rejection_trials=0
    for i,(start,first,second) in enumerate(physical):
        time=hit_time(rng,start,first,SIGMAS[0])
        if time <= TIMES[0]:
            endpoint[i],elapsed[i]=1,time
            continue
        middle,trials=killed_endpoint(rng,start,first,TIMES[0],SIGMAS[0])
        rejection_trials+=trials
        time=hit_time(rng,middle,second,SIGMAS[1])
        endpoint[i],elapsed[i]=(2,time) if time <= TIMES[1] else (0,TIMES[1])
    digest=hashlib.sha256()
    for array in (features,endpoint,elapsed):
        digest.update(array.tobytes())
    return dict(features=features,endpoint=endpoint,elapsed=elapsed,
                summary=dict(records=count,first_stage_events=int(np.sum(endpoint==1)),
                             second_stage_events=int(np.sum(endpoint==2)),right_censors=int(np.sum(endpoint==0)),
                             killed_endpoint_rejection_proposals=rejection_trials,sha256=digest.hexdigest()))


def likelihood(parameters, data, method, rows=False):
    features=data['features']
    physical=np.einsum('nij,ij->ni',features,np.reshape(parameters,(3,2)))
    values=np.empty(len(physical))
    derivative=np.empty_like(physical)
    for i,(start,first,second) in enumerate(physical):
        time=float(data['elapsed'][i])
        endpoint=int(data['endpoint'][i])
        if endpoint == 1:
            variance=SIGMAS[0]**2
            deviation=start+first*time
            values[i]=log(start)-log(SIGMAS[0])-.5*log(2*pi)-1.5*log(time)-deviation**2/(2*variance*time)
            derivative[i]=[1/start-deviation/(variance*time),-deviation/variance,0.]
        elif endpoint == 2 and method == 'closed':
            values[i],derivative[i]=closed_event((start,first,second),(TIMES[0],time),SIGMAS)
        else:
            kind='event' if endpoint == 2 else 'censor'
            probability,gradient,_=two_stage((start,first,second),kind,(TIMES[0],time),SIGMAS)
            if probability <= 0 or not np.isfinite(probability):
                raise ArithmeticError('Reference likelihood is not finite and positive.')
            values[i]=log(probability)
            derivative[i]=gradient/probability
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(derivative)):
        raise ArithmeticError('Nonfinite objective or score.')
    gradient=-np.mean(derivative[:,:,None]*features,axis=0).ravel()
    answer=(float(-values.mean()),gradient)
    return (*answer,values) if rows else answer


def fit(data, method):
    cpu_start=process_time()
    start=perf_counter()
    result=minimize(lambda p:likelihood(p,data,method),INITIAL.copy(),jac=True,
                    method='L-BFGS-B',bounds=BOUNDS,options=OPTIONS)
    wall,cpu=perf_counter()-start,process_time()-cpu_start
    gradient=np.asarray(result.jac)
    projected=result.x-np.clip(result.x-gradient,np.array(BOUNDS)[:,0],np.array(BOUNDS)[:,1])
    return dict(parameters=result.x.tolist(),training_nll=float(result.fun),
                projected_gradient_inf=float(np.max(abs(projected))),gradient_inf=float(np.max(abs(gradient))),
                wall_seconds=wall,process_seconds=cpu,iterations=int(result.nit),function_calls=int(result.nfev),
                success=bool(result.success),message=str(result.message),
                coefficient_l2_error=float(np.linalg.norm(result.x-TRUE)),
                active_bounds=[i for i,(a,b) in enumerate(BOUNDS) if min(abs(result.x[i]-a),abs(result.x[i]-b))<1e-7])


def experiment(seed):
    rng=np.random.default_rng(seed)
    train=generate(rng,160)
    holdout=generate(rng,512)
    # Warmup and method order use no holdout outcomes.
    methods=('closed','quadrature')
    for method in methods:
        likelihood(INITIAL,train,method)
    order=list(np.random.default_rng(seed+1000).permutation(methods))
    fits={}
    for method in order:
        fits[method]=fit(train,method)
        print(json.dumps(dict(progress='fitted',seed=seed,method=method,
                              seconds=fits[method]['wall_seconds'],iterations=fits[method]['iterations'])),flush=True)
    # Both fits finished before the first holdout likelihood is evaluated.
    predictions={}
    common_losses={}
    for method in methods:
        theta=np.array(fits[method]['parameters'])
        common_losses[method]=likelihood(theta,train,'quadrature')[0]
        loss,_,values=likelihood(theta,holdout,method,rows=True)
        predictions[method]=values
        physical_error=np.einsum('nij,ij->ni',holdout['features'],(theta-TRUE).reshape(3,2))
        fits[method]['holdout_nll']=loss
        fits[method]['physical_parameter_rmse']=np.sqrt(np.mean(physical_error**2,axis=0)).tolist()
    oracle=likelihood(TRUE,holdout,'closed')[0]
    initial=likelihood(INITIAL,holdout,'closed')[0]
    objective_gap=abs(common_losses['closed']-common_losses['quadrature'])
    held_gap=float(np.max(abs(predictions['closed']-predictions['quadrature'])))
    checks=dict(common_quadrature_objective_gap=objective_gap,maximum_heldout_log_likelihood_difference=held_gap,
                maximum_coefficient_difference=float(np.max(abs(np.array(fits['closed']['parameters'])-fits['quadrature']['parameters']))),
                projected_gradient_inf=max(r['projected_gradient_inf'] for r in fits.values()),
                passed=bool(objective_gap<1e-8 and held_gap<1e-5
                            and max(r['projected_gradient_inf'] for r in fits.values())<=1e-5))
    return dict(seed=seed,train=train['summary'],holdout=holdout['summary'],execution_order=order,
                fits=fits,common_quadrature_losses=common_losses,numerical_gates=checks,
                holdout_oracle_nll=oracle,holdout_initial_nll=initial,
                paired_fit_wall_speedup=fits['quadrature']['wall_seconds']/fits['closed']['wall_seconds'],
                paired_fit_process_speedup=fits['quadrature']['process_seconds']/fits['closed']['process_seconds'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('closed_fit_results.json'))
    args=parser.parse_args()
    protocol=Path(__file__).with_name('FIT_PROTOCOL.zh.md')
    result=dict(scope='six-parameter affine head; all exact events and administrative right censors; fixed exogenous features',
                environment=environment(),protocol_sha256=hashlib.sha256(protocol.read_bytes()).hexdigest(),
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                seeds=list(SEEDS),true_coefficients=TRUE.tolist(),initial_coefficients=INITIAL.tolist(),
                bounds=BOUNDS,times=TIMES,sigmas=SIGMAS,optimizer_options=OPTIONS,experiments=[])
    for seed in SEEDS:
        result['experiments'].append(experiment(seed))
        args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    result['all_numerical_gates_passed']=all(r['numerical_gates']['passed'] for r in result['experiments'])
    result['median_paired_fit_wall_speedup']=float(np.median([r['paired_fit_wall_speedup'] for r in result['experiments']]))
    result['median_paired_fit_process_speedup']=float(np.median([r['paired_fit_process_speedup'] for r in result['experiments']]))
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),passed=result['all_numerical_gates_passed'],
                         median_wall_speedup=result['median_paired_fit_wall_speedup']),indent=2),flush=True)
