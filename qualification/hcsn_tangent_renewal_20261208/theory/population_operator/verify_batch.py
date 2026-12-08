"""Validate shared-parameter batching against the unchanged single-item core."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import finite_volume as original
import batched_finite_volume as batched


def inner_state(a,b):
    return sum(float(np.sum(x*y)) for x,y in zip(
        (a.active,a.refractory,a.coordinate),(b.active,b.refractory,b.coordinate)))


def random_bar(state,rng):
    return batched.BatchState(*(rng.standard_normal(x.shape)*.1 for x in
                               (state.active,state.refractory,state.coordinate)))


def arrays_error(a,b):
    return max(float(np.max(np.abs(x-y))) for x,y in zip(
        (a.active,a.refractory,a.coordinate),(b.active,b.refractory,b.coordinate)))


def run(data,output):
    if output.exists():raise FileExistsError('Use a fresh validation output.')
    with np.load(data,allow_pickle=False) as z:x=z['x'].astype(float)
    x=(x-x.mean((0,1)))/np.maximum(x.std((0,1)),1e-4)
    rng=np.random.default_rng(881217);units=4;batch=3;steps=65
    grid=original.Grid(cells=24,delay_steps=30,dt=1.755/30)
    B=np.zeros((units,units));B[2:,:2]=[[.2,-.1],[.15,.1]]
    p=original.Parameters(np.ones(units),np.array([1.4,1.6,1.5,1.7]),
        np.zeros(units),.2*np.eye(units),B)
    single,meta=original.stationary_state(np.array([-.7,-.5,-.8,-.6]),p,grid)
    p.baseline=meta['controller_baseline'];initial=batched.repeat_state(single,batch)
    encoder=rng.standard_normal((16,2))/4
    f=np.zeros((len(x),6,units));f[...,:2]=.3*np.tanh(x@encoder)
    def force(count,total):return np.repeat(f[:count],11,axis=1)[:,:total].transpose(1,0,2).copy()
    forcing=force(batch,steps)
    final,emissions,tape=batched.rollout(initial,p,grid,forcing,retain_tape=True)
    final_bar=random_bar(final,rng);emission_bar=rng.standard_normal(emissions.shape)*.1
    intermediate=[None]*steps
    for index in (5,31,64):intermediate[index]=random_bar(final,rng)
    state_bar,parameter_bar,forcing_bar=batched.rollout_vjp(
        tape,p,grid,final_bar,emission_bar,intermediate)
    reference_states=[];reference_forcing=[];reference_parameters=original.ParameterTangent.zeros(p)
    forward_error=0.;emission_error=0.
    for i in range(batch):
        item=original.State(initial.active[i],initial.refractory[i],initial.coordinate[i])
        end,events,history=original.rollout(item,p,grid,steps,forcing[:,i],retain_tape=True)
        forward_error=max(forward_error,arrays_error(end,original.State(final.active[i],final.refractory[i],final.coordinate[i])))
        emission_error=max(emission_error,float(np.max(np.abs(events-emissions[:,i]))))
        local=[original.State.zeros_like(item) if z is None else original.State(z.active[i],z.refractory[i],z.coordinate[i]) for z in intermediate]
        sb,pb,fb=original.rollout_vjp(history,p,grid,
            original.State(final_bar.active[i],final_bar.refractory[i],final_bar.coordinate[i]),emission_bar[:,i],local)
        reference_states.append(sb);reference_forcing.append(fb);reference_parameters.add_(pb)
    reference_state=batched.BatchState(*(np.stack([getattr(s,name) for s in reference_states])
        for name in ('active','refractory','coordinate')))
    state_error=arrays_error(state_bar,reference_state)
    forcing_error=float(np.max(np.abs(forcing_bar-np.stack(reference_forcing,axis=1))))
    parameter_error=max(float(np.max(np.abs(getattr(parameter_bar,name)-getattr(reference_parameters,name))))
        for name in ('diffusion','controller_time','baseline','weights','boundary_weights'))
    assert max(forward_error,emission_error,state_error,forcing_error,parameter_error)<2e-10
    tangent=random_bar(initial,rng)
    dp=original.ParameterTangent(*(rng.standard_normal(getattr(p,name).shape)*.1 for name in
        ('diffusion','controller_time','baseline','weights','boundary_weights')))
    df=rng.standard_normal(forcing.shape)*.1
    analytic=inner_state(state_bar,tangent)+original.dot_parameters(parameter_bar,dp)+float(np.sum(forcing_bar*df))
    def objective(epsilon):
        current=batched.BatchState(initial.active+epsilon*tangent.active,
            initial.refractory+epsilon*tangent.refractory,initial.coordinate+epsilon*tangent.coordinate)
        perturbed=original.Parameters(*(getattr(p,name)+epsilon*getattr(dp,name) for name in
            ('diffusion','controller_time','baseline','weights','boundary_weights')))
        end,events,history=batched.rollout(current,perturbed,grid,forcing+epsilon*df,retain_tape=True)
        value=inner_state(final_bar,end)+float(np.sum(emission_bar*events))
        for index,z in enumerate(intermediate):
            if z is not None:value+=inner_state(z,history[index].new)
        return value
    fd=[]
    for h in (1e-4,1e-5,1e-6):
        estimate=(objective(h)-objective(-h))/(2*h)
        fd.append({'step':h,'finite_difference':estimate,'analytic':analytic,'absolute_error':abs(estimate-analytic)})
    assert min(row['absolute_error'] for row in fd)<2e-7
    timings=[]
    for count in (1,8,32):
        many=batched.repeat_state(single,count);u=force(count,12)
        batched.rollout(many,p,grid,u)
        batch_clock=[];serial_clock=[]
        for repeat in range(3):
            order=('batch','serial') if repeat%2==0 else ('serial','batch')
            for mode in order:
                start=time.process_time()
                if mode=='batch':batched.rollout(many,p,grid,u)
                else:
                    for i in range(count):original.rollout(single,p,grid,12,u[:,i])
                (batch_clock if mode=='batch' else serial_clock).append(time.process_time()-start)
        timings.append({'batch':count,'units':units,'cells':grid.cells,'steps':12,
            'batched_cpu_median':float(np.median(batch_clock)),
            'serial_cpu_median':float(np.median(serial_clock)),
            'serial_over_batch':float(np.median(serial_clock)/np.median(batch_clock))})
    here=Path(__file__).resolve().parent
    result={'scope':'Unlabelled old-cal waveform-feature kernel/gradient validation; no labels decoded, no fitting, no development/test arrays read.',
        'input_name':data.name,'input_sha256':hashlib.sha256(data.read_bytes()).hexdigest(),
        'source_sha256':{name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ('finite_volume.py','batched_finite_volume.py','verify_batch.py')},
        'batch':batch,'units':units,'steps':steps,'delay_steps':grid.delay_steps,
        'full_delay_cycles':steps/grid.delay_steps,'maximum_forward_error':forward_error,
        'maximum_emission_error':emission_error,'maximum_initial_state_vjp_error':state_error,
        'maximum_forcing_vjp_error':forcing_error,'maximum_shared_parameter_vjp_error':parameter_error,
        'joint_directional_finite_differences':fd,
        'maximum_mass_drift':float(np.max(np.abs(final.mass()-initial.mass()))),
        'minimum_active_mass':float(min(c.new.active.min() for c in tape)),
        'minimum_refractory_mass':float(min(c.new.refractory.min() for c in tape)),
        'timings':timings,'timing_scope':'Forward population kernel only, same finite-volume arithmetic and real calibration inputs; not a training-speed result.'}
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'forward_error':forward_error,'vjp_max_error':max(state_error,forcing_error,parameter_error),
        'best_fd_error':min(row['absolute_error'] for row in fd),'timings':timings},indent=2))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--data',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();run(args.data,args.output)
