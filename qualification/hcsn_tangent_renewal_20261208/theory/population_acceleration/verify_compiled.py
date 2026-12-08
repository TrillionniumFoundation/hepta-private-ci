"""The independent, synthetic-only protocol for equivalent compiled kernels."""
import time
START_WALL=time.perf_counter();START_CPU=time.process_time()
import argparse
import gc
import json
from pathlib import Path
import platform
import sys

import numpy as np
from threadpoolctl import threadpool_info,threadpool_limits

from compiled_kernels import (HERE,QUALIFICATION,REFERENCE,SOURCE_IDENTITIES,Kernels,
                              candidate_modules,compile_library,sha,verify_reference)
sys.path.insert(0,str(QUALIFICATION/'audio_population'));sys.path.insert(0,str(REFERENCE))
import population_audio as reference_audio
import batched_finite_volume as reference_batch
from finite_volume import Grid,bernoulli_with_derivative,reset_source


def diff(a,b):return float(np.max(np.abs(a-b)))


def chain(model,theta,x,bar):
    logits,cache,diagnostic=model.forward(theta,x,True)
    gradient,xbar,initial_bar=model.backward(theta,cache,bar)
    final=cache['final_state']
    return logits,diagnostic,gradient,xbar,initial_bar,final


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.output.exists():raise FileExistsError('Use a fresh immutable experiment receipt.')
    protocol=json.loads((HERE/'PROTOCOL.json').read_text());verify_reference()
    local_sources={n:sha(HERE/n) for n in ['kernels.c','compiled_kernels.py','verify_compiled.py','PROTOCOL.json']}
    compiled=compile_library(a.build/'kernels.so')
    load_cpu=time.process_time();load_wall=time.perf_counter();kernels=Kernels(a.build/'kernels.so')
    candidate_batch,candidate_audio=candidate_modules(kernels)
    loading={'cpu':time.process_time()-load_cpu,'wall':time.perf_counter()-load_wall}
    check_cpu=time.process_time();check_wall=time.perf_counter()
    rng=np.random.default_rng(protocol['input']['rng_seed']);x=rng.normal(size=protocol['input']['shape'])
    endpoints=np.array([-1e8,-50.,-.001,0.,.001,50.,1e8])
    z=np.concatenate([endpoints,np.nextafter(endpoints,np.inf),np.nextafter(endpoints,-np.inf),
                      rng.uniform(-60,60,1000),rng.uniform(-.002,.002,1000)])
    rv,rd=bernoulli_with_derivative(z);cv,cd=kernels.bernoulli(z)
    primitive={'bernoulli_scaled_value_error':float(np.max(np.abs(rv-cv)/(1+np.abs(rv)))),
               'bernoulli_derivative_error':diff(rd,cd),
               'scalar_shape_preserved':kernels.bernoulli(0.)[0].shape==()}
    grid=Grid(cells=32,delay_steps=60,dt=1.755/60)
    boundaries=np.concatenate([np.linspace(-1.999,.799,384),[-.8,-.4]])
    rs,rb=reset_source(boundaries,grid);cs,cb=kernels.reset(boundaries,grid)
    primitive.update(reset_source_error=diff(rs,cs),reset_db_error=diff(rb,cb),
                     reset_sum_error=float(np.max(np.abs(cs.sum(axis=1)-1))))
    rows=32*12;lower=-rng.uniform(0,3,(rows,31));upper=-rng.uniform(0,3,(rows,31))
    diagonal=np.ones((rows,32));diagonal[:,:-1]-=lower;diagonal[:,1:]-=upper;rhs=rng.normal(size=diagonal.shape)
    primitive['thomas_errors']={}
    for transpose in [False,True]:
        original=reference_batch.tridiagonal_solve(lower,diagonal,upper,rhs,transpose)
        candidate=kernels.solve(lower,diagonal,upper,rhs,transpose)
        primitive['thomas_errors'][str(transpose)]=diff(original,candidate)
    rejections={}
    for name,fn in [('nonfinite_bernoulli',lambda:kernels.bernoulli(np.array([np.nan]))),
                    ('nonpositive_pivot',lambda:kernels.solve(np.zeros((1,3)),np.zeros((1,4)),np.zeros((1,3)),np.ones((1,4))))]:
        try:fn()
        except ArithmeticError:rejections[name]=True
        else:rejections[name]=False
    primitive['finite_rejections']=rejections
    reference=reference_audio.PopulationAudio(seed=protocol['input']['model_seed'])
    candidate=candidate_audio.PopulationAudio(seed=protocol['input']['model_seed'])
    initial=reference.copy_initial_theta();theta={k:v+rng.normal(0,.05,v.shape) for k,v in initial.items()}
    bar=rng.normal(size=(3,10));ref=chain(reference,theta,x[:3],bar);cand=chain(candidate,theta,x[:3],bar)
    whole={'logits_error':diff(ref[0],cand[0]),'features_error':diff(ref[1]['features'],cand[1]['features']),
        'emitted_total_error':diff(ref[1]['emitted_total'],cand[1]['emitted_total']),
        'parameter_gradient_errors':{k:diff(ref[2][k],cand[2][k]) for k in theta},
        'input_gradient_error':diff(ref[3],cand[3]),
        'initial_state_gradient_errors':{k:diff(getattr(ref[4],k),getattr(cand[4],k)) for k in ['active','refractory','coordinate']},
        'final_state_errors':{k:diff(getattr(ref[5],k),getattr(cand[5],k)) for k in ['active','refractory','coordinate']},
        'candidate_maximum_mass_drift':cand[1]['maximum_mass_drift'],
        'candidate_minimum_mass':min(cand[1]['minimum_active_mass'],cand[1]['minimum_refractory_mass'])}
    direction={k:rng.normal(0,.1,v.shape) for k,v in theta.items()};dx=rng.normal(0,.1,x[:3].shape)
    analytic=sum(float(np.sum(cand[2][k]*v)) for k,v in direction.items())+float(np.sum(cand[3]*dx))
    finite=[]
    for h in protocol['whole_chain_checks']['joint_finite_difference_steps']:
        plus={k:v+h*direction[k] for k,v in theta.items()};minus={k:v-h*direction[k] for k,v in theta.items()}
        lp=candidate.forward(plus,x[:3]+h*dx)[0];lm=candidate.forward(minus,x[:3]-h*dx)[0]
        fd=float(np.sum((lp-lm)*bar)/(2*h));finite.append({'step':h,'finite_difference':fd,'absolute_error':abs(fd-analytic)})
    whole['joint_finite_difference']={'analytic':analytic,'checks':finite}
    limits=protocol['primitive_checks'];wlimits=protocol['whole_chain_checks']
    primitive_pass=(primitive['bernoulli_scaled_value_error']<=limits['bernoulli_value_scaled_error_max'] and
        primitive['bernoulli_derivative_error']<=limits['bernoulli_derivative_absolute_error_max'] and
        primitive['reset_source_error']<=limits['reset_source_absolute_error_max'] and
        primitive['reset_db_error']<=limits['reset_boundary_derivative_absolute_error_max'] and
        max(primitive['thomas_errors'].values())<=limits['thomas_forward_and_transpose_absolute_error_max'] and
        primitive['scalar_shape_preserved'] and all(rejections.values()))
    largest=max(whole['logits_error'],whole['features_error'],whole['emitted_total_error'],whole['input_gradient_error'],
                *whole['parameter_gradient_errors'].values(),*whole['initial_state_gradient_errors'].values(),*whole['final_state_errors'].values())
    whole_pass=(largest<=wlimits['equivalence_max_absolute_error'] and
        min(r['absolute_error'] for r in finite)<=wlimits['best_finite_difference_absolute_error_max'] and
        whole['candidate_maximum_mass_drift']<=wlimits['mass_drift_max'] and whole['candidate_minimum_mass']>=0)
    checks_clock={'cpu':time.process_time()-check_cpu,'wall':time.perf_counter()-check_wall}
    del ref,cand
    samples=[]
    if primitive_pass and whole_pass:
        for pair in protocol['timing']['order']:
            for name in pair:
                gc.collect();model=reference if name=='reference' else candidate
                timed_bar=np.ones((32,10))/320
                cpu=time.process_time();wall=time.perf_counter()
                output=chain(model,initial,x,timed_bar);del output
                samples.append({'arm':name,'cpu':time.process_time()-cpu,'wall':time.perf_counter()-wall})
    medians={name:{clock:float(np.median([r[clock] for r in samples if r['arm']==name]))
                    for clock in ['cpu','wall']} for name in ['reference','candidate']} if samples else {}
    verify_reference()
    unchanged=all(sha(HERE/n)==expected for n,expected in local_sources.items())
    if reference_audio.batch_fv is not reference_batch or reference_batch.bernoulli_with_derivative is not bernoulli_with_derivative:
        raise AssertionError('The reference module binding was modified.')
    result={'scope':protocol['scope'],'input':protocol['input'],'source_sha256':local_sources,
        'reference_source_sha256':SOURCE_IDENTITIES,'source_unchanged':unchanged,'compile':compiled,'loading':loading,
        'primitive_checks':primitive,'whole_chain_checks':whole,'checks_clock':checks_clock,
        'primitive_gate_passed':primitive_pass,'whole_chain_gate_passed':whole_pass,
        'timing_samples':samples,'timing_medians':medians,
        'reference_over_candidate_full_chain_cpu':medians['reference']['cpu']/medians['candidate']['cpu'] if samples else None,
        'environment':{'python':platform.python_version(),'numpy':np.__version__,
                       'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in threadpool_info()]},
        'full_utility_parent_cpu_before_serialization':time.process_time()-START_CPU,
        'full_utility_wall_before_serialization':time.perf_counter()-START_WALL,
        'cost_scope':'Whole validation utility including imports, compiling/loading, checks, six complete forward/reverse calls and their tape release; compiler CPU is a child cost reported separately. Source authoring/review, external invocation startup and this receipt serialization are not timed here. No fitting or optimizer step was run.'}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'primitive_gate_passed':primitive_pass,'whole_chain_gate_passed':whole_pass,
        'primitive_checks':primitive,'maximum_whole_chain_error':largest,'best_fd_error':min(r['absolute_error'] for r in finite),
        'timing_medians':medians,'reference_over_candidate_full_chain_cpu':result['reference_over_candidate_full_chain_cpu'],
        'compile':compiled,'checks_clock':checks_clock,'full_utility_wall':result['full_utility_wall_before_serialization']},indent=2))
    if not primitive_pass or not whole_pass or not unchanged:raise AssertionError('Compiled equivalent-kernel gate failed; no fit permitted.')


if __name__=='__main__':
    with threadpool_limits(limits=1):main()
