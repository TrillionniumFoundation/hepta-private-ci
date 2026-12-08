"""Prospective synthetic gates and complete-chain timing for full-step fusion."""
import time
START_CPU=time.process_time();START_WALL=time.perf_counter()
import resource
START_CHILD=resource.getrusage(resource.RUSAGE_CHILDREN)
START_CHILD_CPU=START_CHILD.ru_utime+START_CHILD.ru_stime
import argparse
from dataclasses import replace
import gc
import json
from pathlib import Path
import platform
import sys

import numpy as np
from threadpoolctl import threadpool_info,threadpool_limits

import fused_bridge as bridge
sys.path.insert(0,str(bridge.REFERENCE));sys.path.insert(0,str(bridge.AUDIO))
sys.path.insert(0,str(bridge.HERE.parent/'population_acceleration'))
sys.path.insert(0,str(bridge.AUDIO/'stage2_compiled'))
import finite_volume as core
import batched_finite_volume as reference_batch
import population_audio as reference_audio
import compiled_kernels as helper_bridge
from backend_checks import chain
from verify_stage2 import RecordingModel,DeterministicTestClock
import run_audio_comparison as driver
from verify_audio_interface import array_bytes

CONTEXT={'phase':'arguments','work':None,'output':None,'records':{}}


def scaled_error(a,b):return float(np.max(np.abs(a-b)/(1+np.abs(a))))


def absolute_error(a,b):return float(np.max(np.abs(a-b)))


def state_error(a,b,scaled=True):
    measure=scaled_error if scaled else absolute_error
    return {name:measure(getattr(a,name),getattr(b,name)) for name in bridge.STATE_FIELDS}


def state_dot(a,b):return sum(float(np.sum(getattr(a,n)*getattr(b,n))) for n in bridge.STATE_FIELDS)


def state_plus(a,b,h):
    return reference_batch.BatchState(*(getattr(a,n)+h*getattr(b,n) for n in bridge.STATE_FIELDS))


def parameter_plus(p,d,h):
    return core.Parameters(*(getattr(p,n)+h*getattr(d,n) for n in bridge.PARAM_FIELDS))


def snapshot_arrays(state):return [getattr(state,n).copy() for n in bridge.STATE_FIELDS]


def full_clock():
    u=resource.getrusage(resource.RUSAGE_CHILDREN);children=u.ru_utime+u.ru_stime-START_CHILD_CPU
    parent=time.process_time()-START_CPU
    return {'parent_cpu':parent,'compiler_and_other_child_cpu':children,'total_cpu':parent+children,
        'wall':time.perf_counter()-START_WALL,
        'scope':'Imports after time import, source validation, fresh compilation/loading, all numerical/failure gates, four synthetic optimizer updates, construction, six complete timed forward/reverse calls and receipt preparation. Excludes source authoring/review, interpreter startup before time import and final receipt serialization.'}


def generic_checks(candidate_batch,protocol,rng):
    cfg=protocol['synthetic'];B=cfg['generic_batch'];U=cfg['generic_units']
    grid=core.Grid(cells=cfg['generic_cells'],delay_steps=cfg['generic_age_bins'],dt=cfg['generic_dt'])
    p=core.Parameters(np.linspace(.8,1.2,U),np.linspace(1.2,1.8,U),np.zeros(U),
        np.diag(np.full(U,.2))+rng.normal(0,.025,(U,U)),rng.normal(0,.02,(U,U)))
    stationary,information=core.stationary_state(np.linspace(-.8,-.35,U),p,grid)
    p.baseline=information['controller_baseline'].copy()
    initial=reference_batch.repeat_state(stationary,B)
    initial.active*=1+rng.uniform(-.1,.1,initial.active.shape)
    mass=initial.mass();initial.active/=mass[...,None];initial.refractory/=mass[...,None]
    initial.coordinate+=rng.normal(0,.03,initial.coordinate.shape)
    original_arrays=snapshot_arrays(initial)
    steps=cfg['generic_steps'];forcing=rng.normal(0,.1,(steps,B,U))
    reference=initial;candidate=initial;rtape=[];ctape=[];emissions=[]
    max_state={k:0. for k in bridge.STATE_FIELDS};max_cache={k:0. for k in bridge.CACHE_FIELDS}
    maximum_emission=0.;mass_error=0.;minimum_mass=np.inf
    for n in range(steps):
        reference,re,rc=reference_batch.step(reference,p,grid,forcing[n])
        candidate,ce,cc=candidate_batch.step(candidate,p,grid,forcing[n])
        rtape.append(rc);ctape.append(cc);emissions.append(ce)
        for k,e in state_error(reference,candidate).items():max_state[k]=max(max_state[k],e)
        for k in bridge.CACHE_FIELDS:max_cache[k]=max(max_cache[k],scaled_error(getattr(rc,k),getattr(cc,k)))
        maximum_emission=max(maximum_emission,scaled_error(re,ce))
        mass_error=max(mass_error,float(np.max(np.abs(candidate.mass()-1))))
        minimum_mass=min(minimum_mass,float(candidate.active.min()),float(candidate.refractory.min()))
    final_bar=reference_batch.BatchState(*(rng.normal(size=getattr(candidate,n).shape) for n in bridge.STATE_FIELDS))
    emission_bar=rng.normal(size=(steps,B,U));local=[]
    for n in range(steps):
        local.append(reference_batch.BatchState(*(rng.normal(0,.1,size=getattr(candidate,key).shape)
            for key in bridge.STATE_FIELDS)) if n%7==0 else None)
    rbar,rp,rf=reference_batch.rollout_vjp(rtape,p,grid,final_bar,emission_bar,local)
    cbar,cp,cf=candidate_batch.rollout_vjp(ctape,p,grid,final_bar,emission_bar,local)
    state_bars=state_error(rbar,cbar)
    parameter_bars={key:scaled_error(getattr(rp,key),getattr(cp,key)) for key in bridge.PARAM_FIELDS}
    forcing_error=scaled_error(rf,cf)
    ds=reference_batch.BatchState(.03*initial.active*rng.normal(size=initial.active.shape),
        .03*initial.refractory*rng.normal(size=initial.refractory.shape),rng.normal(0,.03,initial.coordinate.shape))
    dp=core.ParameterTangent(*(rng.normal(0,.03,size=getattr(p,n).shape) for n in bridge.PARAM_FIELDS))
    df=rng.normal(0,.03,forcing.shape)
    analytic=state_dot(cbar,ds)+core.dot_parameters(cp,dp)+float(np.sum(cf*df))
    def scalar(state,parameters,inputs):
        final,emitted,tape=candidate_batch.rollout(state,parameters,grid,inputs,True)
        return state_dot(final_bar,final)+float(np.sum(emission_bar*emitted))+sum(
            state_dot(bar,c.new) for bar,c in zip(local,tape) if bar is not None)
    finite=[]
    for h in protocol['gates']['joint_finite_difference_steps']:
        fd=(scalar(state_plus(initial,ds,h),parameter_plus(p,dp,h),forcing+h*df)-
            scalar(state_plus(initial,ds,-h),parameter_plus(p,dp,-h),forcing-h*df))/(2*h)
        finite.append({'step':h,'analytic':analytic,'finite_difference':fd,'absolute_error':abs(fd-analytic)})
    unchanged=all(np.array_equal(a,getattr(initial,n)) for a,n in zip(original_arrays,bridge.STATE_FIELDS))
    result={'intermediate_state_scaled_errors':max_state,'all_cache_scaled_errors':max_cache,
        'emission_scaled_error':maximum_emission,'initial_state_cotangent_scaled_errors':state_bars,
        'physical_parameter_cotangent_scaled_errors':parameter_bars,'forcing_cotangent_scaled_error':forcing_error,
        'joint_initial_parameter_forcing_fd':finite,'maximum_mass_drift':mass_error,'minimum_mass':minimum_mass,
        'old_input_state_unchanged':unchanged,'refractory_cycles':steps/grid.delay_steps}
    limits=protocol['gates']
    result['passed']=(max(*max_state.values(),*max_cache.values(),maximum_emission)<=limits['state_cache_scaled_error_max']
        and max(*state_bars.values(),*parameter_bars.values(),forcing_error)<=limits['gradient_scaled_error_max']
        and min(v['absolute_error'] for v in finite)<=limits['best_joint_finite_difference_absolute_error_max']
        and mass_error<=limits['mass_drift_max'] and minimum_mass>=limits['minimum_mass'] and unchanged)
    return result,(initial,p,grid,ctape[0],final_bar)


def failure_checks(candidate_batch,case):
    initial,p,grid,cache,bar=case;result={}
    def outcomes(name,reference_call,candidate_call):
        types=[]
        for operation in (reference_call,candidate_call):
            try:operation()
            except (ValueError,ArithmeticError) as exc:types.append(type(exc).__name__)
            else:types.append('NO_ERROR')
        result[name]={'reference':types[0],'candidate':types[1],'passed':types[0]==types[1] and types[0]!='NO_ERROR'}
    for name,field,index,value in (
        ('nonfinite_active','active',(0,0,0),np.nan),('negative_age','refractory',(0,0,0),-1.),
        ('old_upper_guard','coordinate',(0,0),1000.),('old_lower_guard','coordinate',(0,0),-1000.)):
        bad=reference_batch.BatchState(*snapshot_arrays(initial));getattr(bad,field)[index]=value
        f=np.zeros(initial.coordinate.shape)
        outcomes(name,lambda:reference_batch.step(bad,p,grid,f),lambda:candidate_batch.step(bad,p,grid,f))
    f=np.zeros(initial.coordinate.shape);f[0,0]=1e8
    outcomes('new_guard',lambda:reference_batch.step(initial,p,grid,f),lambda:candidate_batch.step(initial,p,grid,f))
    f=np.zeros(initial.coordinate.shape);f[0,0]=np.inf
    outcomes('nonfinite_forcing',lambda:reference_batch.step(initial,p,grid,f),lambda:candidate_batch.step(initial,p,grid,f))
    bad_cache=replace(cache,diagonal=np.zeros_like(cache.diagonal))
    outcomes('nonpositive_reverse_pivot',lambda:reference_batch.step_vjp(bad_cache,p,grid,bar),
             lambda:candidate_batch.step_vjp(bad_cache,p,grid,bar))
    short=core.Parameters(p.diffusion[:-1],p.controller_time[:-1],p.baseline[:-1],p.weights[:-1,:-1],p.boundary_weights[:-1,:-1])
    before=snapshot_arrays(initial)
    try:candidate_batch.step_vjp(cache,short,grid,bar)
    except ValueError:rejected=True
    else:rejected=False
    result['mismatched_parameter_units_before_C']={'passed':rejected and all(
        np.array_equal(a,getattr(initial,n)) for a,n in zip(before,bridge.STATE_FIELDS)),
        'reason':'A U=4 cache with U=3 parameters is rejected before native memory access.'}
    raw=np.empty(initial.active.nbytes+1,dtype=np.uint8)
    unaligned=np.ndarray(initial.active.shape,dtype=np.float64,buffer=raw,offset=1)
    unaligned[:]=initial.active
    copied=candidate_batch.step.__self__.array(unaligned,unaligned.shape)
    result['unaligned_native_input_copy']={'passed':not unaligned.flags.aligned and
        copied.flags.aligned and copied.flags.c_contiguous and np.array_equal(copied,unaligned),
        'reason':'A C-contiguous offset-one float64 view is aligned before C dereference.'}
    return {'cases':result,'passed':all(r['passed'] for r in result.values())}


def audio_checks(candidate_audio,helper_audio,protocol,rng):
    construct_cpu=time.process_time();construct_wall=time.perf_counter()
    reference=reference_audio.PopulationAudio(seed=271);candidate=candidate_audio.PopulationAudio(seed=271)
    helper=helper_audio.PopulationAudio(seed=271)
    construction={'cpu':time.process_time()-construct_cpu,'wall':time.perf_counter()-construct_wall,
        'scope':'Construct three seeded models and their fixed initial law/channel center.'}
    initial=reference.copy_initial_theta();x=rng.normal(size=protocol['synthetic']['full_chain_shape'])
    theta={k:v+rng.normal(0,.05,v.shape) for k,v in initial.items()};bar=rng.normal(size=(len(x),10))
    r=chain(reference,theta,x,bar);c=chain(candidate,theta,x,bar)
    errors={'logits':scaled_error(r[0],c[0]),'features':scaled_error(r[1]['features'],c[1]['features']),
        'boundaries':scaled_error(r[1]['boundaries'],c[1]['boundaries']),
        'emission_total':scaled_error(r[1]['emitted_total'],c[1]['emitted_total']),
        'input_gradient':scaled_error(r[3],c[3])}
    errors.update({'parameter_'+k:scaled_error(r[2][k],c[2][k]) for k in theta})
    for role,index in (('initial_bar',4),('final_state',5)):
        errors.update({role+'_'+k:v for k,v in state_error(r[index],c[index]).items()})
    dtheta={k:rng.normal(0,.1,v.shape) for k,v in theta.items()};dx=rng.normal(0,.1,x.shape)
    state0=candidate.initial_state
    ds=core.State(.03*state0.active*rng.normal(size=state0.active.shape),
        .03*state0.refractory*rng.normal(size=state0.refractory.shape),rng.normal(0,.03,state0.coordinate.shape))
    analytic=sum(float(np.sum(c[2][k]*v)) for k,v in dtheta.items())+float(np.sum(c[3]*dx))
    analytic+=sum(float(np.sum(getattr(c[4],n)*getattr(ds,n)[None,...])) for n in bridge.STATE_FIELDS)
    finite=[]
    try:
        for h in protocol['gates']['joint_finite_difference_steps']:
            candidate.initial_state=core.State(*(getattr(state0,n)+h*getattr(ds,n) for n in bridge.STATE_FIELDS))
            plus=candidate.forward({k:v+h*dtheta[k] for k,v in theta.items()},x+h*dx)[0]
            candidate.initial_state=core.State(*(getattr(state0,n)-h*getattr(ds,n) for n in bridge.STATE_FIELDS))
            minus=candidate.forward({k:v-h*dtheta[k] for k,v in theta.items()},x-h*dx)[0]
            fd=float(np.sum((plus-minus)*bar)/(2*h))
            finite.append({'step':h,'analytic':analytic,'finite_difference':fd,'absolute_error':abs(fd-analytic)})
    finally:candidate.initial_state=state0
    checkx=rng.normal(size=(37,6,16));checky=rng.integers(0,10,size=37)
    stream=driver.batch_stream(37,32,271);indices=[next(stream),next(stream)];expected=[checkx[i] for i in indices]
    original_config=json.loads((bridge.AUDIO/'TRAINING_PROTOCOL.json').read_text())['fit']
    test_config=dict(original_config);test_config['cpu_seconds_per_arm']=1.05
    real_clock=driver.time;update_results={};update_cost_cpu=time.process_time();update_cost_wall=time.perf_counter()
    try:
        for name,model in (('reference',reference),('fused',candidate)):
            driver.time=DeterministicTestClock();recorded=RecordingModel(model,expected)
            value,summary=driver.fit(recorded,initial,checkx,checky,271,test_config)
            if summary['updates']!=2 or len(recorded.batches)!=2:raise AssertionError('Fixed two-update check changed length.')
            update_results[name]=(value,summary)
    finally:driver.time=real_clock
    update_errors={k:absolute_error(update_results['reference'][0][k],update_results['fused'][0][k]) for k in theta}
    initial_equal=all(np.array_equal(initial[k],candidate.copy_initial_theta()[k]) for k in initial)
    prefix=(update_results['reference'][1]['first_minibatch_indices']==indices[0].tolist()==
            update_results['fused'][1]['first_minibatch_indices'])
    optimizer={'updates_each':2,'initial_theta_equal':initial_equal,'prefix_equal':prefix,
        'first_and_wrapped_second_indices':[v.tolist() for v in indices],
        'parameter_absolute_errors':update_errors,
        'actual_check_cpu':time.process_time()-update_cost_cpu,'actual_check_wall':time.perf_counter()-update_cost_wall,
        'clock_scope':'Only the unchanged fit helper sees the deterministic admission clock; actual measured validation cost is separately retained.'}
    # A real fused model guard failure is propagated through the unchanged fit
    # catcher with zero successful updates and unchanged last-admitted theta.
    candidate.initial_state=core.State(state0.active.copy(),state0.refractory.copy(),state0.coordinate.copy())
    candidate.initial_state.coordinate[0]=1000.
    try:
        try:driver.fit(candidate,initial,checkx,checky,271,original_config)
        except driver.FitFailure as exc:
            failure={'cause_type':exc.cause_type,'updates':exc.summary['updates'],
                'initial_theta_retained':all(np.array_equal(exc.theta[k],initial[k]) for k in initial),
                'actual_failed_fit_cpu':exc.summary['actual_fit_cpu'],
                'actual_failed_fit_wall':exc.summary['actual_fit_wall']}
        else:raise AssertionError('Fused guard failure was silently accepted by fit.')
    finally:candidate.initial_state=state0
    limits=protocol['gates'];passed=(max(errors.values())<=limits['gradient_scaled_error_max'] and
        min(v['absolute_error'] for v in finite)<=limits['best_joint_finite_difference_absolute_error_max'] and
        max(update_errors.values())<=limits['two_update_parameter_absolute_error_max'] and initial_equal and prefix and
        failure['updates']==0 and failure['initial_theta_retained'])
    return {'scaled_chain_errors':errors,'joint_theta_input_initial_state_fd':finite,
            'two_synthetic_updates':optimizer,'zero_update_fused_fit_failure':failure,
            'construction':construction,'passed':passed},(reference,candidate,helper,initial)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    CONTEXT.update(work=a.work,output=a.output)
    if a.work.exists() or a.output.exists():raise FileExistsError('Fresh synthetic validation paths required.')
    a.work.mkdir(parents=True);protocol=json.loads((bridge.HERE/'PROTOCOL.json').read_text())
    bridge.verify_frozen_sources();CONTEXT['phase']='compile'
    local_sources={n:bridge.sha(bridge.HERE/n) for n in ['PROTOCOL.json','step_kernels.c','fused_bridge.py','verify_fused.py']}
    compile_record=bridge.compile_library(a.work/'native/fused.so');CONTEXT['records']['compile']=compile_record
    CONTEXT['phase']='load';cpu=time.process_time();wall=time.perf_counter()
    fused,candidate_batch,candidate_audio=bridge.candidate_modules(a.work/'native/fused.so')
    helper_kernels=helper_bridge.Kernels(a.work/'native/fused.so')
    helper_batch,helper_audio=helper_bridge.candidate_modules(helper_kernels)
    loading={'cpu':time.process_time()-cpu,'wall':time.perf_counter()-wall}
    rng=np.random.default_rng(protocol['synthetic']['rng_seed'])
    CONTEXT['phase']='generic_checks';generic,case=generic_checks(candidate_batch,protocol,rng)
    CONTEXT['records']['generic']=generic
    if not generic['passed']:raise AssertionError('Generic state/cache/physical derivative gate failed.')
    CONTEXT['phase']='failure_checks';failures=failure_checks(candidate_batch,case)
    CONTEXT['records']['failures']=failures
    if not failures['passed']:raise AssertionError('Failure-domain or native ABI gate failed.')
    CONTEXT['phase']='audio_chain_checks';audio,models=audio_checks(candidate_audio,helper_audio,protocol,rng)
    CONTEXT['records']['audio']=audio
    if not audio['passed']:raise AssertionError('Complete encoder/readout/initial/optimizer gate failed.')
    reference,candidate,helper,initial=models
    del case
    CONTEXT['phase']='timing';x=rng.normal(size=protocol['synthetic']['timing_shape']);bar=np.ones((len(x),10))/320
    # Record buffer inventory at the actual shape outside the timed calls.
    tapes={}
    for name,model in (('reference',reference),('three_helper',helper),('fused',candidate)):
        _,cache,_=model.forward(initial,x,True);tapes[name]=array_bytes(cache);del cache
    samples=[]
    for pair in protocol['timing']['order']:
        for name in pair:
            gc.collect();model=helper if name=='three_helper' else candidate
            cpu=time.process_time();wall=time.perf_counter()
            output=chain(model,initial,x,bar);del output
            samples.append({'backend':name,'cpu':time.process_time()-cpu,'wall':time.perf_counter()-wall})
    medians={name:{clock:float(np.median([r[clock] for r in samples if r['backend']==name]))
        for clock in ('cpu','wall')} for name in ('three_helper','fused')}
    bridge.verify_frozen_sources()
    if any(bridge.sha(bridge.HERE/name)!=value for name,value in local_sources.items()):
        raise AssertionError('Experiment source changed during validation.')
    if reference_audio.batch_fv is not reference_batch or reference_batch.bernoulli_with_derivative is not core.bernoulli_with_derivative:
        raise AssertionError('An original module binding was changed.')
    result={'scope':protocol['scope'],'source_sha256':local_sources,'reference_identities':protocol['reference'],
        'compile':compile_record,'loading':loading,'generic_checks':generic,'failure_checks':failures,
        'complete_audio_chain_checks':audio,'retained_tape_root_buffer_bytes':tapes,
        'timing_samples':samples,'timing_medians':medians,
        'three_helper_over_fused_full_chain_cpu':medians['three_helper']['cpu']/medians['fused']['cpu'],
        'all_checks_passed':True,'original_sources_and_bindings_unchanged':True,
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'system':platform.system(),
            'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in threadpool_info()]},
        'full_utility_cost':full_clock()}
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'all_checks_passed':True,'maximum_cache_error':max(generic['all_cache_scaled_errors'].values()),
        'best_full_chain_fd':min(r['absolute_error'] for r in audio['joint_theta_input_initial_state_fd']),
        'two_update_max':max(audio['two_synthetic_updates']['parameter_absolute_errors'].values()),
        'timing_medians':medians,'three_helper_over_fused':result['three_helper_over_fused_full_chain_cpu'],
        'tape_bytes':tapes,'full_utility_cost':result['full_utility_cost']},indent=2))


if __name__=='__main__':
    try:
        with threadpool_limits(limits=1):main()
    except (Exception,KeyboardInterrupt) as exc:
        record={'phase':CONTEXT['phase'],'exception_type':type(exc).__name__,'message':str(exc),
                'completed_checks':CONTEXT['records'],'full_utility_cost':full_clock(),
                'real_data_arrays_decoded':0,'real_data_fits':0}
        output=CONTEXT['output']
        if output is not None:
            failure=Path(str(output)+'.failure.json')
            if not failure.exists():failure.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
        raise
