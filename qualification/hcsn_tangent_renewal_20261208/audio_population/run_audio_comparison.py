"""One preregistered seed, four complete learned-encoder calibration fits."""
import time
ENTRY_WALL=time.perf_counter()
ENTRY_CPU=time.process_time()

import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

import numpy as np
import scipy
from threadpoolctl import threadpool_info,threadpool_limits

from baselines import LeakyAudio,LIFAudio,TransformerAudio
from population_audio import PopulationAudio,Specification,cross_entropy,parameter_count
from verify_audio_interface import array_bytes


HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
RUN_CONTEXT={'phase':'arguments','arm':None,'panel':None,'output_created':False}


class FitFailure(RuntimeError):
    def __init__(self,cause,theta,summary):
        super().__init__(str(cause));self.cause_type=type(cause).__name__
        self.theta=theta;self.summary=summary


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path,value):
    Path(path).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')


def check_roles(data,protocol,source_manifest):
    for name,expected in protocol['input_sha256'].items():
        if digest(data/name)!=expected:raise ValueError('Input content mismatch: '+name)
    for name,expected in source_manifest['source_sha256'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Source content mismatch: '+name)


def load_panel(path):
    with np.load(path,allow_pickle=False) as data:
        return {key:data[key].copy() for key in ['x','y','speaker','record']}


def normalized(panel,mean,scale):return (panel['x'].astype(float)-mean)/scale


def make_model(arm,seed):
    return {'population':PopulationAudio,'leaky':LeakyAudio,'lif':LIFAudio,
            'transformer':TransformerAudio}[arm](seed=seed)


def mesh_check(model,theta,x,limits,seed):
    fine=PopulationAudio(Specification(cells=limits['fine_cells'],
                         delay_steps=limits['fine_refractory_bins']),seed=seed)
    lo,_,coarse=model.forward(theta,x);hi,_,refined=fine.forward(theta,x)
    result={
        'relative_total_emission_l2':float(np.linalg.norm(coarse['emitted_total']-refined['emitted_total'])/
                                          np.linalg.norm(refined['emitted_total'])),
        'max_boundary_absolute_difference':float(np.max(np.abs(coarse['boundaries']-refined['boundaries']))),
        'normalized_channel_feature_rms_difference':float(np.sqrt(np.mean((coarse['features']-refined['features'])**2))),
        'pooled_channel_max_absolute_difference':float(np.max(np.abs(coarse['pooled_channels']-refined['pooled_channels']))),
        'maximum_mass_drift':max(coarse['maximum_mass_drift'],refined['maximum_mass_drift']),
        'minimum_mass':min(coarse['minimum_active_mass'],coarse['minimum_refractory_mass'],
                           refined['minimum_active_mass'],refined['minimum_refractory_mass']),
        'logit_rms_difference':float(np.sqrt(np.mean((lo-hi)**2))),
        'argmax_disagreements':int(np.count_nonzero(lo.argmax(axis=1)!=hi.argmax(axis=1))),
        'examples':len(x)}
    result['passed']=(result['relative_total_emission_l2']<=limits['relative_total_emission_l2_max'] and
        result['max_boundary_absolute_difference']<=limits['max_boundary_absolute_difference'] and
        result['normalized_channel_feature_rms_difference']<=limits['normalized_channel_feature_rms_difference_max'] and
        result['maximum_mass_drift']<=limits['maximum_mass_drift'] and result['minimum_mass']>=limits['minimum_mass'])
    return result


def gradient_check(model,theta,x,seed,limits):
    rng=np.random.default_rng(seed+34242);lo,cache,_=model.forward(theta,x,True)
    bar=rng.normal(size=lo.shape);g,xb,_=model.backward(theta,cache,bar)
    direction={key:rng.normal(size=value.shape)*.1 for key,value in theta.items()};dx=rng.normal(size=x.shape)*.1
    analytic=sum(float(np.sum(g[k]*v)) for k,v in direction.items())+float(np.sum(xb*dx))
    h=limits['finite_difference_step'];plus={k:v+h*direction[k] for k,v in theta.items()}
    minus={k:v-h*direction[k] for k,v in theta.items()}
    fd=float(np.sum((model.forward(plus,x+h*dx)[0]-model.forward(minus,x-h*dx)[0])*bar)/(2*h))
    return {'analytic':analytic,'finite_difference':fd,'step':h,'absolute_error':abs(fd-analytic),
            'passed':abs(fd-analytic)<=limits['absolute_error_max'],
            'gradient_norm_by_group':{k:float(np.linalg.norm(v)) for k,v in g.items()}}


def batch_stream(count,size,seed):
    rng=np.random.default_rng(seed+100000);order=rng.permutation(count);cursor=0
    while True:
        if cursor+size<=count:
            batch=order[cursor:cursor+size];cursor+=size
        else:
            tail=order[cursor:];order=rng.permutation(count);cursor=size-len(tail)
            batch=np.concatenate([tail,order[:cursor]])
        yield batch


def fit(model,initial,x,y,seed,config):
    setup_cpu=time.process_time();setup_wall=time.perf_counter()
    gc.collect();theta={k:v.copy() for k,v in initial.items()}
    m={k:np.zeros_like(v) for k,v in theta.items()};v={k:np.zeros_like(v) for k,v in theta.items()}
    stream=batch_stream(len(x),config['batch_size'],seed)
    setup={'cpu':time.process_time()-setup_cpu,'wall':time.perf_counter()-setup_wall,
           'scope':'GC, theta copy, zero Adam state and generator construction; outside the update CPU budget, inside full main.'}
    cpu=time.process_time();wall=time.perf_counter();maximum_step=0.;updates=0;trace=[];next_trace=2.
    first_loss=None;first_indices=None;first_gradient=None;tape_bytes=None;discarded=[];last_commit=0.
    mass_drift=0.;minimum_mass=None;maximum_boundary_magnitude=None;failure=None
    try:
        while True:
            elapsed=time.process_time()-cpu;remaining=config['cpu_seconds_per_arm']-elapsed
            if remaining<=0 or (updates and remaining<1.2*maximum_step):break
            step_cpu=time.process_time();index=next(stream)
            logits,cache,diagnostics=model.forward(theta,x[index],True)
            loss,bar=cross_entropy(logits,y[index]);gradient,_,_=model.backward(theta,cache,bar)
            if not np.isfinite(loss) or any(not np.isfinite(g).all() for g in gradient.values()):
                raise ArithmeticError('Nonfinite fitting objective or gradient; no candidate substitution.')
            norm=float(np.sqrt(sum(np.sum(g*g) for g in gradient.values())))
            factor=min(1.,config['global_gradient_norm_clip']/max(norm,1e-300))
            if first_loss is None:
                first_loss=loss;first_indices=index.copy();tape_bytes=array_bytes(cache)
                first_gradient={k:{'norm':float(np.linalg.norm(g)),
                                   'nonzero_entries':int(np.count_nonzero(g))} for k,g in gradient.items()}
            if 'maximum_mass_drift' in diagnostics:
                mass_drift=max(mass_drift,diagnostics['maximum_mass_drift'])
                small=min(diagnostics['minimum_active_mass'],diagnostics['minimum_refractory_mass'])
                minimum_mass=small if minimum_mass is None else min(minimum_mass,small)
                magnitude=float(np.max(np.abs(diagnostics['boundaries'])))
                maximum_boundary_magnitude=magnitude if maximum_boundary_magnitude is None else max(maximum_boundary_magnitude,magnitude)
            del cache
            counter=updates+1;new_m={};new_v={};candidate={}
            for key,grad in gradient.items():
                grad=grad*factor
                new_m[key]=config['beta1']*m[key]+(1-config['beta1'])*grad
                new_v[key]=config['beta2']*v[key]+(1-config['beta2'])*grad*grad
                mh=new_m[key]/(1-config['beta1']**counter);vh=new_v[key]/(1-config['beta2']**counter)
                candidate[key]=theta[key]-config['learning_rate']*mh/(np.sqrt(vh)+config['epsilon'])
            completed=time.process_time()-cpu
            if completed>config['cpu_seconds_per_arm']:
                discarded.append({'trial_cpu':time.process_time()-step_cpu,
                    'trial_completed_elapsed_cpu':completed,'committed':False});break
            theta=candidate;m=new_m;v=new_v;updates=counter;last_commit=completed
            maximum_step=max(maximum_step,time.process_time()-step_cpu)
            if updates==1 or completed>=next_trace:
                trace.append({'updates':updates,'cpu_seconds':completed,'minibatch_loss':loss,
                              'gradient_norm_before_clipping':norm})
                while next_trace<=completed:next_trace+=2.
    except (Exception,KeyboardInterrupt) as exc:
        failure=exc
    fit_cpu=time.process_time()-cpu;fit_wall=time.perf_counter()-wall
    if not updates and failure is None:failure=ArithmeticError('No update completed within the fixed budget.')
    summary={'updates':updates,'examples_seen':updates*config['batch_size'],'fit_setup_clock':setup,
        'actual_fit_cpu':fit_cpu,'actual_fit_wall':fit_wall,'budget_cpu':config['cpu_seconds_per_arm'],
        'last_committed_update_cpu':last_commit,'unspent_budget_after_last_commit':config['cpu_seconds_per_arm']-last_commit,
        'over_budget_trials_discarded':len(discarded),'discarded_trial_costs':discarded,
        'maximum_completed_step_cpu':maximum_step,
        'first_minibatch_loss':first_loss,'first_minibatch_indices':None if first_indices is None else first_indices.tolist(),
        'first_gradient_by_group':first_gradient,'first_batch_retained_array_bytes':tape_bytes,'trace':trace,
        'changed_entries_by_group':{k:int(np.count_nonzero(theta[k]!=initial[k])) for k in theta},
        'change_l2_by_group':{k:float(np.linalg.norm(theta[k]-initial[k])) for k in theta},
        'maximum_training_mass_drift':mass_drift if minimum_mass is not None else None,
        'minimum_training_population_mass':minimum_mass,'maximum_abs_training_boundary':maximum_boundary_magnitude,
        'fit_completed_without_exception':failure is None}
    if failure is not None:raise FitFailure(failure,theta,summary) from failure
    return theta,summary


def score(model,theta,x,y,batch_size):
    logits=[];maximum_mass=0.;minimum_mass=None
    for start in range(0,len(x),batch_size):
        lo,_,diag=model.forward(theta,x[start:start+batch_size]);logits.append(lo)
        if 'maximum_mass_drift' in diag:
            maximum_mass=max(maximum_mass,diag['maximum_mass_drift'])
            small=min(diag['minimum_active_mass'],diag['minimum_refractory_mass'])
            minimum_mass=small if minimum_mass is None else min(minimum_mass,small)
    logits=np.concatenate(logits)
    metrics={'accuracy':float(np.mean(logits.argmax(axis=1)==y)),
             'cross_entropy':cross_entropy(logits,y)[0],'examples':len(y),
             'maximum_population_mass_drift':maximum_mass if minimum_mass is not None else None,
             'minimum_population_mass':minimum_mass}
    return logits,metrics


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--seed',type=int,required=True)
    a=parser.parse_args();protocol=json.loads((HERE/'TRAINING_PROTOCOL.json').read_text())
    source_manifest=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    if a.seed not in protocol['seeds']:raise ValueError('Seed is not in the prospectively frozen set.')
    if a.output.exists():raise FileExistsError('Scientific output must be a new directory.')
    a.output.mkdir(parents=True)
    RUN_CONTEXT.update(seed=a.seed,output=a.output,data=a.data,output_created=True,phase='role_validation')
    (a.output/'checkpoints').mkdir();(a.output/'predictions').mkdir()
    pools=threadpool_info()
    if any(pool['num_threads']!=1 for pool in pools):raise RuntimeError('Single-thread CPU execution was not established.')
    check_roles(a.data,protocol,source_manifest)
    manifest={'seed':a.seed,'protocol_id':protocol['id'],'protocol_sha256':digest(HERE/'TRAINING_PROTOCOL.json'),
        'source_manifest_sha256':digest(HERE/'SOURCE_MANIFEST.json'),'source_sha256':source_manifest['source_sha256'],
        'input_sha256':protocol['input_sha256'],'arm_order':protocol['arm_order'][str(a.seed)],
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,
                       'system':platform.system(),'architecture':platform.machine(),
                       'cpu_affinity_count':len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
                       'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools]},
        'scope':'Fixed waveform log-mel frontend plus learned encoder; calibration/development only; no historical test access.'}
    save_json(a.output/'RUN_MANIFEST.json',manifest)
    RUN_CONTEXT['phase']='calibration_preparation'
    prep_cpu=time.process_time();prep_wall=time.perf_counter()
    panels={key:load_panel(a.data/(key+'.npz')) for key in protocol['data']['fit']}
    raw=np.concatenate([panels[key]['x'] for key in protocol['data']['fit']]).astype(float)
    y=np.concatenate([panels[key]['y'] for key in protocol['data']['fit']]);mean=raw.mean(axis=(0,1));scale=np.maximum(raw.std(axis=(0,1)),1e-6)
    x=(raw-mean)/scale;mesh_x=np.concatenate([normalized(panels[key],mean,scale)[:8] for key in protocol['data']['fit']])
    np.savez_compressed(a.output/'NORMALIZATION.npz',mean=mean,scale=scale)
    population=PopulationAudio(seed=a.seed);initial=population.copy_initial_theta()
    RUN_CONTEXT['phase']='initial_gradient'
    gradient=gradient_check(population,initial,x[:2],a.seed,protocol['gates']['seed_specific_population_gradient'])
    save_json(a.output/'INITIAL_GRADIENT.json',gradient)
    RUN_CONTEXT['phase']='initial_mesh'
    initial_mesh=mesh_check(population,initial,mesh_x,protocol['gates']['initial_and_final_population_mesh'],a.seed)
    gates={'initial_gradient':gradient,'initial_mesh':initial_mesh}
    save_json(a.output/'INITIAL_GATES.json',gates)
    if not gradient['passed'] or not initial_mesh['passed']:raise ArithmeticError('Pre-fit population numerical gate failed.')
    clocks={'preparation_and_initial_gates_cpu':time.process_time()-prep_cpu,
            'preparation_and_initial_gates_wall':time.perf_counter()-prep_wall}
    summaries={};models={};candidates={}
    for arm in protocol['arm_order'][str(a.seed)]:
        RUN_CONTEXT.update(phase='fit',arm=arm)
        init_cpu=time.process_time();init_wall=time.perf_counter();model=population if arm=='population' else make_model(arm,a.seed)
        theta0=model.copy_initial_theta();initialization={'cpu':time.process_time()-init_cpu,'wall':time.perf_counter()-init_wall,
            'scope':'Model construction and theta copy for baselines; population was already constructed and checked in preparation, so this arm records only reuse and theta copy.'}
        if parameter_count(theta0)!=protocol['models'][arm]['parameter_count']:raise AssertionError('Parameter budget changed.')
        theta,summary=fit(model,theta0,x,y,a.seed,protocol['fit'])
        summary['parameter_count']=parameter_count(theta0);summary['initialization_clock']=initialization
        write_cpu=time.process_time();write_wall=time.perf_counter()
        np.savez_compressed(a.output/'checkpoints'/(arm+'.npz'),**theta)
        summary['checkpoint_array_write_clock']={'cpu':time.process_time()-write_cpu,'wall':time.perf_counter()-write_wall}
        save_json(a.output/(arm+'_FIT.json'),summary)
        summaries[arm]=summary;models[arm]=model;candidates[arm]=theta
        print(json.dumps({'seed':a.seed,'arm':arm,'updates':summary['updates'],
                          'actual_fit_cpu':summary['actual_fit_cpu'],'changed':sum(summary['changed_entries_by_group'].values())}),flush=True)
    RUN_CONTEXT.update(phase='seal_and_role_recheck',arm=None)
    seal_cpu=time.process_time();seal_wall=time.perf_counter()
    seal={'seed':a.seed,'development_arrays_decoded':False,
          'checkpoints':{arm:digest(a.output/'checkpoints'/(arm+'.npz')) for arm in candidates},
          'fit_records':{arm:digest(a.output/(arm+'_FIT.json')) for arm in candidates},
          'run_manifest_sha256':digest(a.output/'RUN_MANIFEST.json'),'normalization_sha256':digest(a.output/'NORMALIZATION.npz')}
    save_json(a.output/'FIT_SEAL.json',seal)
    check_roles(a.data,protocol,source_manifest)
    for arm,expected in seal['checkpoints'].items():
        if digest(a.output/'checkpoints'/(arm+'.npz'))!=expected:raise ValueError('Sealed candidate changed before scoring.')
    clocks['seal_and_role_recheck_cpu']=time.process_time()-seal_cpu;clocks['seal_and_role_recheck_wall']=time.perf_counter()-seal_wall
    evaluate_cpu=time.process_time();evaluate_wall=time.perf_counter()
    RUN_CONTEXT['phase']='development_decoding'
    for key in protocol['data']['development']:panels[key]=load_panel(a.data/(key+'.npz'))
    metrics={};prediction_hashes={}
    for arm in protocol['arm_order'][str(a.seed)]:
        RUN_CONTEXT.update(phase='final_scoring',arm=arm)
        score_cpu=time.process_time();score_wall=time.perf_counter();metrics[arm]={};cal_logits=[]
        for key in protocol['evaluation']['panels']:
            RUN_CONTEXT['panel']=key
            panel=panels[key];logits,metric=score(models[arm],candidates[arm],normalized(panel,mean,scale),panel['y'],protocol['evaluation']['batch_size'])
            metrics[arm][key]=metric
            target=a.output/'predictions'/(arm+'_'+key+'.npz')
            np.savez_compressed(target,logits=logits,y=panel['y'],speaker=panel['speaker'],record=panel['record'])
            prediction_hashes[target.name]=digest(target)
            save_json(a.output/'SCORING_PROGRESS.json',{'metrics':metrics,'prediction_sha256':prediction_hashes})
            if key in protocol['data']['fit']:cal_logits.append(logits)
        first=np.asarray(summaries[arm]['first_minibatch_indices'],dtype=int)
        metrics[arm]['fixed_first_minibatch_final_loss']=cross_entropy(np.concatenate(cal_logits)[first],y[first])[0]
        metrics[arm]['scoring_cpu']=time.process_time()-score_cpu;metrics[arm]['scoring_wall']=time.perf_counter()-score_wall
    clocks['all_final_scoring_cpu']=time.process_time()-evaluate_cpu;clocks['all_final_scoring_wall']=time.perf_counter()-evaluate_wall
    mesh_cpu=time.process_time();mesh_wall=time.perf_counter()
    RUN_CONTEXT.update(phase='final_mesh',arm='population',panel=None)
    final_mesh=mesh_check(models['population'],candidates['population'],mesh_x,protocol['gates']['initial_and_final_population_mesh'],a.seed)
    clocks['final_mesh_cpu']=time.process_time()-mesh_cpu;clocks['final_mesh_wall']=time.perf_counter()-mesh_wall
    RUN_CONTEXT.update(phase='result_serialization',arm=None)
    result={'seed':a.seed,'protocol_sha256':manifest['protocol_sha256'],'fit_seal_sha256':digest(a.output/'FIT_SEAL.json'),
        'initial_gates':gates,'final_population_mesh':final_mesh,'fit':summaries,'metrics':metrics,
        'phase_clocks':clocks,'prediction_sha256':prediction_hashes,
        'interpretation':'All four final candidates retained, including negative or resolution-unqualified outcomes; no development selection, no test claim.'}
    save_json(a.output/'RESULTS.json',result)
    clock={'full_main_cpu_until_receipt_serialization':time.process_time()-ENTRY_CPU,
           'full_main_wall_until_receipt_serialization':time.perf_counter()-ENTRY_WALL,
           'scope':'Includes imports after time import, data hashes/decoding, construction, initial numerical gates, all fits, checkpoint/seal I/O, final scoring, final mesh and result writing. Excludes interpreter startup before time import, this tiny receipt serialization and external cloud transfer/queueing/packaging.'}
    save_json(a.output/'FULL_CLOCK.json',clock)
    RUN_CONTEXT['phase']='complete'
    print(json.dumps({'seed':a.seed,'complete':True,'final_population_mesh_passed':final_mesh['passed'],**clock}),flush=True)


def entrypoint():
    try:
        with threadpool_limits(limits=1):main()
    except (Exception,KeyboardInterrupt) as exc:
        message=str(exc)
        for prefix,label in [(ROOT,'<package>'),(RUN_CONTEXT.get('data'),'<inputs>'),
                             (RUN_CONTEXT.get('output'),'<output>')]:
            if prefix is not None:message=message.replace(str(prefix),label)
        failure={key:RUN_CONTEXT.get(key) for key in ['seed','phase','arm','panel']}
        failure.update(exception_type=exc.cause_type if isinstance(exc,FitFailure) else type(exc).__name__,
                       message=message,scientific_complete=False,
                       full_main_cpu=time.process_time()-ENTRY_CPU,full_main_wall=time.perf_counter()-ENTRY_WALL)
        if RUN_CONTEXT['output_created']:
            output=RUN_CONTEXT['output']
            try:
                if isinstance(exc,FitFailure):
                    partial=output/('PARTIAL_'+RUN_CONTEXT['arm']+'_last_admitted.npz')
                    np.savez_compressed(partial,**exc.theta)
                    save_json(output/('PARTIAL_'+RUN_CONTEXT['arm']+'_FIT.json'),exc.summary)
                    failure['last_admitted_checkpoint_sha256']=digest(partial)
                    failure['last_admitted_updates']=exc.summary['updates']
                save_json(output/'FAILURE.json',failure)
                save_json(output/'FULL_CLOCK.json',{'status':'failed',
                    'full_main_cpu_until_receipt_serialization':time.process_time()-ENTRY_CPU,
                    'full_main_wall_until_receipt_serialization':time.perf_counter()-ENTRY_WALL,
                    'scope':'All reached phases including attempted failure persistence; completed candidates and per-panel scoring progress remain intact. Uncatchable process termination or storage failure can prevent these writes.'})
            except Exception as persistence_error:
                failure['failure_receipt_write_error_type']=type(persistence_error).__name__
        print(json.dumps(failure,allow_nan=False),file=sys.stderr,flush=True)
        raise SystemExit(1)


if __name__=='__main__':entrypoint()
