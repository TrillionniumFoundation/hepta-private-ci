"""Fixed finite-population qualification; run only after source publication."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def identity(path):
    data = path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}


class Records:
    def __init__(self, output):
        self.output=output
        self.checks=[]
        self.files=[]
        self.calls={}
        self.seconds={"artifact_io":0.,"scientific_calls":0.}

    def check(self, name, passed, **details):
        self.checks.append({"check":name,"passed":bool(passed),**details})

    def close(self, name, actual, expected, atol, rtol=0.):
        a,e=np.asarray(actual,dtype=float),np.asarray(expected,dtype=float)
        valid=a.shape==e.shape and np.isfinite(a).all() and np.isfinite(e).all()
        error=np.abs(a-e) if valid else np.empty(0)
        limit=atol+rtol*np.abs(e)
        self.check(name,valid and np.all(error<=limit),
                   max_absolute_error=float(error.max()) if valid and error.size else None,
                   max_error_fraction=float((error/limit).max()) if valid and error.size else None)

    def path(self, name, suffix):
        if not all(re.fullmatch('[a-z0-9_]+', part) for part in name.split('/')):
            raise ValueError('Artifact name must be lowercase identifiers')
        path=self.output/(name+suffix)
        path.parent.mkdir(parents=True,exist_ok=True)
        return path

    def json(self, name, value):
        started=time.perf_counter()
        path=self.path(name,'.json')
        with path.open('x',encoding='utf-8') as handle:
            json.dump(value,handle,indent=2,ensure_ascii=False,allow_nan=False)
            handle.write('\n')
        self.files.append({**identity(path),'file':str(path.relative_to(self.output))})
        self.seconds['artifact_io']+=time.perf_counter()-started

    def save(self, name, value):
        arrays={}
        def split(item,prefix):
            if isinstance(item,np.ndarray):
                if item.dtype.kind=='O':
                    raise ValueError('Object arrays are forbidden')
                arrays[prefix]=item
                return {'npz_key':prefix,'shape':list(item.shape),'dtype':item.dtype.str}
            if isinstance(item,dict):
                return {key:split(v,prefix+'__'+key if prefix else key) for key,v in item.items()}
            if isinstance(item,(list,tuple)):
                return [split(v,prefix+'_'+str(i)) for i,v in enumerate(item)]
            if isinstance(item,np.generic):
                return item.item()
            return item
        metadata=split(value,'')
        if arrays:
            started=time.perf_counter()
            path=self.path(name,'.npz')
            with path.open('xb') as handle:
                np.savez_compressed(handle,**arrays)
            self.files.append({**identity(path),'file':str(path.relative_to(self.output)),
                               'array_keys':sorted(arrays)})
            self.seconds['artifact_io']+=time.perf_counter()-started
        self.json(name,metadata)

    def call(self, name, kind, function, arguments, persisted_inputs, rejection_type=None):
        self.save(name+'_input',persisted_inputs)
        self.calls[kind]=self.calls.get(kind,0)+1
        started=time.perf_counter()
        result=None
        failure=None
        try:
            result=function(*arguments)
        except Exception as error:
            failure={'exception_type':type(error).__name__,'reason':str(error),
                     'traceback':traceback.format_exc()}
            expected=rejection_type is not None and isinstance(error,rejection_type)
        self.seconds['scientific_calls']+=time.perf_counter()-started
        if failure is not None:
            self.json(name+'_failure',failure)
            self.check(name+'_outcome',expected,expected_rejection=rejection_type.__name__ if rejection_type else None,**failure)
            if not expected:
                raise RuntimeError('Unexpected call failure: '+name)
            return None
        self.save(name+'_output',result)
        self.check(name+'_outcome',rejection_type is None)
        return result


def objective(trace, terminal_active, terminal_queue, target, event_weights):
    residual=float(terminal_active@trace['active'][-1]+terminal_queue@trace['queue'][-1]-target)
    event_loss=float(event_weights@trace['events'])
    return {'loss':.5*residual*residual+event_loss,'terminal_residual':residual,
            'event_loss':event_loss,'terminal_loss':.5*residual*residual}


def forward_call(rec, core, name, config, inputs, active, queue, rejection=None):
    return rec.call(name,'forward',core.forward,(config,inputs,active,queue),
                    {'config':config,'inputs':inputs,'initial_active':active,'initial_queue':queue},rejection)


def dynamic_case(rec, core, cfg, case):
    name=case['id']
    p=dict(cfg['base'])
    p['queue_length']=case['queue_length']
    n=case['steps']
    k=np.arange(n,dtype=float)
    inputs=(.35*np.sin(2*np.pi*k/37)+.1*np.cos(2*np.pi*k/13)
            if name=='varying_input_long_queue' else -.2+.3*np.cos(2*np.pi*k/29))
    active=np.asarray(case['initial_active'],dtype=float)
    queue=np.full(p['queue_length'],case['queue_total']/p['queue_length'])
    ta=np.linspace(-.3,.7,p['nodes'])
    tq=np.linspace(.1,.5,p['queue_length'])
    ew=.3+.2*np.sin(2*np.pi*k/23)
    target=cfg['loss']['terminal_target']
    rec.save(name+'/loss_parameters',{'terminal_active':ta,'terminal_queue':tq,
                                     'event_weights':ew,'terminal_target':target})
    trace=forward_call(rec,core,name+'/base',p,inputs,active,queue)
    loss=objective(trace,ta,tq,target,ew)
    rec.json(name+'/loss',loss)
    abar=loss['terminal_residual']*ta
    qbar=loss['terminal_residual']*tq
    adjoint=rec.call(name+'/adjoint','reverse',core.reverse,(trace,abar,qbar,ew),
                     {'trace_source':name+'/base_output','terminal_active_adjoint':abar,
                      'terminal_queue_adjoint':qbar,'event_adjoint':ew})
    tol=cfg['tolerances']
    rec.close(name+'_mass',trace['mass_change'],np.zeros(n+1),tol['mass_absolute'])
    rec.check(name+'_nonnegative',np.min(trace['active'])>=0 and np.min(trace['queue'])>=0)
    rec.check(name+'_nonzero_events',float(trace['events'].sum())>1e-3,
              observed_total=float(trace['events'].sum()))
    rec.check(name+'_nonzero_releases',float(trace['releases'].sum())>1e-3)
    rec.check(name+'_nontrivial_weight_gradients',np.all(np.abs(adjoint['weight_gradient'])>1e-8))
    rec.close(name+'_event_times',trace['event_times'],p['step']*np.arange(1,n+1),1e-15)
    mass_adjoint=rec.call(name+'/mass_adjoint','reverse',core.reverse,
                         (trace,np.ones(p['nodes']),np.ones(p['queue_length']),np.zeros(n)),
                         {'trace_source':name+'/base_output','terminal_active_adjoint':np.ones(p['nodes']),
                          'terminal_queue_adjoint':np.ones(p['queue_length']),'event_adjoint':np.zeros(n)})
    for key in ('active_adjoint','queue_adjoint'):
        rec.close(name+'_mass_'+key,mass_adjoint[key],np.ones_like(mass_adjoint[key]),tol['adjoint_mass_absolute'])
    for key in ('weight_gradient','input_gradient'):
        rec.close(name+'_mass_'+key,mass_adjoint[key],np.zeros_like(mass_adjoint[key]),tol['adjoint_mass_absolute'])
    input_direction=np.cos(2*np.pi*k/19)/np.sqrt(n)
    active_direction=np.zeros_like(active)
    active_direction[0]+=.1
    active_direction[-1]-=.1
    queue_direction=np.zeros_like(queue)
    queue_direction[0]+=.05
    queue_direction[-1]-=.05
    directional_targets=[float(adjoint['weight_gradient'][0]),float(adjoint['weight_gradient'][1]),
                         float(adjoint['input_gradient']@input_direction),
                         float(adjoint['initial_active_gradient']@active_direction+
                               adjoint['initial_queue_gradient']@queue_direction)]
    rec.save(name+'/directions',{'input':input_direction,'active':active_direction,
                                 'queue':queue_direction,'adjoint_directional_derivatives':np.array(directional_targets)})
    for step_index,h in enumerate(cfg['finite_differences']['steps']):
        for direction_index,direction in enumerate(cfg['finite_differences']['directions']):
            pair={}
            actual={}
            for sign,label in ((-1,'minus'),(1,'plus')):
                pp=dict(p)
                ii,aa,qq=inputs.copy(),active.copy(),queue.copy()
                if direction_index<2:
                    pp[direction]=p[direction]+sign*h
                    actual[label]=pp[direction]
                elif direction=='input_direction':
                    ii+=sign*h*input_direction
                else:
                    aa+=sign*h*active_direction
                    qq+=sign*h*queue_direction
                call_name=name+f'/fd_{step_index}_{direction_index}_{label}'
                tr=forward_call(rec,core,call_name,pp,ii,aa,qq)
                pair[label]=objective(tr,ta,tq,target,ew)
                rec.json(call_name+'_loss',pair[label])
            denominator=actual['plus']-actual['minus'] if direction_index<2 else 2*h
            estimate=(pair['plus']['loss']-pair['minus']['loss'])/denominator
            rec.json(name+f'/fd_{step_index}_{direction_index}_comparison',
                     {'direction':direction,'requested_step':h,'denominator':denominator,
                      'fd':estimate,'adjoint':directional_targets[direction_index],
                      'input_direction_rounding':'Vector perturbations use saved binary64 arrays and nominal 2h; weight perturbations use actual saved scalar difference.'})
            settings=cfg['finite_differences']
            rec.close(name+f'_fd_{step_index}_{direction_index}',estimate,
                      directional_targets[direction_index],settings['atol'],settings['rtol'])
    return {'id':name,'loss':loss,'weight_gradient':adjoint['weight_gradient'].tolist(),
            'total_events':float(trace['events'].sum()),'total_releases':float(trace['releases'].sum()),
            'max_mass_error':float(np.max(np.abs(trace['mass_change']))),
            'terminal_active_mass':float(trace['active'][-1].sum()),
            'terminal_queue_mass':float(trace['queue'][-1].sum())}


def queue_timing(rec, core, cfg):
    for length in cfg['queue_timing']['queue_lengths']:
        name='queue_timing_'+str(length)
        p=dict(cfg['base'])
        p['queue_length']=length
        active=np.zeros(p['nodes'])
        queue=np.zeros(length)
        queue[-1]=1.
        trace=forward_call(rec,core,name+'/full_flow',p,np.zeros(length+1),active,queue)
        rec.close(name+'_no_early_active',trace['active'][:length],np.zeros_like(trace['active'][:length]),1e-15)
        rec.close(name+'_release_state',trace['active'][length],np.asarray(p['reset_distribution']),1e-15)
        rec.close(name+'_release_queue',trace['queue'][length],np.zeros(length),1e-15)
        rec.close(name+'_no_event_in_release_step',trace['events'][:length],np.zeros(length),1e-15)
        releases=np.zeros(length+1)
        releases[length-1]=1.
        rec.close(name+'_releases',trace['releases'],releases,1e-15)
        rec.close(name+'_release_timestamp',trace['state_times'][length],length*p['step'],1e-15)
        # Direct queue transport control: seed an event using an active first-node mass,
        # then set all active rates to zero. This tests the queue subkernel only.
        checked=core.checked(p)
        rates={'down':np.zeros(p['nodes']),'up':np.zeros(p['nodes'])}
        rates['down'][0]=1/p['step']
        pa=np.zeros(p['nodes']);pa[0]=1.
        pq=np.zeros(length)
        seeded=rec.call(name+'/seed','step',core.step,(checked,pa,pq,rates),
                        {'config':checked,'active':pa,'queue':pq,'rates':rates})
        pa,pq,event,released=seeded
        rec.close(name+'_seed_event',event,1.,1e-15)
        rec.close(name+'_seed_release',released,0.,1e-15)
        zero={'down':np.zeros(p['nodes']),'up':np.zeros(p['nodes'])}
        isolated=[]
        for k in range(length):
            result=rec.call(name+f'/isolated_{k}','step',core.step,(checked,pa,pq,zero),
                            {'config':checked,'active':pa,'queue':pq,'rates':zero})
            pa,pq,event,released=result
            isolated.append(released)
            rec.close(name+f'_isolated_event_{k}',event,0.,1e-15)
        expected=np.zeros(length);expected[-1]=1.
        rec.close(name+'_seed_to_release',np.array(isolated),expected,1e-15)
        rec.close(name+'_isolated_final_active',pa,np.asarray(p['reset_distribution']),1e-15)
        rec.json(name+'/timestamp_semantics',{'seed_event_time':p['step'],
                 'release_time':(length+1)*p['step'],'elapsed_refractory':length*p['step'],
                 'isolated_subkernel_is_original_model':False})


def constant_rate_panel(rec, core, cfg):
    rows=[]
    tol=cfg['tolerances']
    for nodes in cfg['constant_rate_panel']['nodes']:
        name='constant_grid_'+str(nodes)
        p=dict(cfg['base'])
        h=1/nodes
        dt=1/(4*nodes*nodes)
        length=nodes*nodes//4
        reset=np.zeros(nodes);reset[nodes//2-1]=1.
        p.update(nodes=nodes,spacing=h,step=dt,queue_length=length,
                 weight_call=0.,weight_risk=0.,reset_distribution=reset)
        checked=rec.call(name+'/checked','checked',core.checked,(p,),{'config':p})
        fv=rec.call(name+'/features','features',core.features,(checked,),{'config':checked})
        rates=rec.call(name+'/rates','coefficients',core.coefficients,(checked,0.,fv),
                       {'config':checked,'input':0.,'features':fv})
        Q=rec.call(name+'/generator','generator',core.generator,(rates['down'],rates['up']),
                   {'down':rates['down'],'up':rates['up']})
        rec.close(name+'_constant_speed',rates['speed'],np.full(nodes,.5),1e-15)
        D=.5*p['diffusion']**2
        v=.5
        u=D/h**2
        d=u+v/h
        dtop=2*u+v/h
        ratio=u/d
        j=np.arange(1,nodes+1,dtype=float)
        exact=j*h/v+(1/dtop-h/v)*ratio**(nodes-j)*(1-ratio**j)/(1-ratio)
        ref_continuum=j*h/v-D/v**2*(np.exp(v*(j*h-1)/D)-np.exp(-v/D))
        rec.save(name+'/closed_references',{'finite_chain_mean':exact,
                 'reflected_continuum_mean':ref_continuum,'ratio':ratio,
                 'top_down_rate':dtop,'grid':j*h})
        mean=rec.call(name+'/mean_solve','linear_solve',np.linalg.solve,(-Q.T,np.ones(nodes)),
                      {'matrix':-Q.T,'rhs':np.ones(nodes)})
        occupation=rec.call(name+'/occupation_solve','linear_solve',np.linalg.solve,(-Q,reset),
                            {'matrix':-Q,'rhs':reset})
        rec.close(name+'_mean_closed_form',mean,exact,tol['mean_solve_absolute'],tol['mean_solve_relative'])
        rec.close(name+'_mean_residual',-Q.T@mean,np.ones(nodes),tol['mean_solve_absolute'])
        rec.close(name+'_occupation_residual',-Q@occupation,reset,tol['mean_solve_absolute'])
        mean_reset=float(reset@mean)
        rec.close(name+'_mean_duality',float(occupation.sum()),mean_reset,tol['mean_solve_absolute'])
        rec.check(name+'_mean_upper_bound',mean_reset<=.5/p['minimum_speed']+tol['mean_solve_absolute'])
        r=length*dt
        rate=1/(r+mean_reset)
        stationary_active=rate*occupation
        stationary_queue=np.full(length,dt*rate)
        next_state=rec.call(name+'/stationary_step','step',core.step,
                            (checked,stationary_active,stationary_queue,rates),
                            {'config':checked,'active':stationary_active,'queue':stationary_queue,'rates':rates})
        rec.close(name+'_stationary_active',next_state[0],stationary_active,tol['stationary_absolute'])
        rec.close(name+'_stationary_queue',next_state[1],stationary_queue,tol['stationary_absolute'])
        rec.close(name+'_stationary_event_rate',next_state[2]/dt,rate,tol['stationary_absolute'])
        rec.close(name+'_stationary_mass',stationary_active.sum()+stationary_queue.sum(),1.,tol['stationary_absolute'])
        # Construct the full augmented transition explicitly from the saved kernel.
        A=np.eye(nodes)+dt*Q
        T=np.zeros((nodes+length,nodes+length))
        T[:nodes,:nodes]=A
        T[:nodes,nodes]=reset
        T[-1,0]=dt*rates['down'][0]
        if length>1:
            T[nodes+np.arange(length-1),nodes+np.arange(1,length)]=1.
        rec.save(name+'/augmented_transition',{'matrix':T,'active_step':A})
        rec.check(name+'_transition_nonnegative',np.min(T)>=0)
        rec.close(name+'_transition_column_mass',T.sum(axis=0),np.ones(nodes+length),tol['transition_absolute'])
        full=np.concatenate((stationary_active,stationary_queue))
        rec.close(name+'_transition_stencil_agreement',T@full,np.concatenate(next_state[:2]),tol['stationary_absolute'])
        # f(L)=0, f(L-h)=h^2 for f(s)=(L-s)^2; no killed-state correction at top.
        f=(1-j*h)**2
        top=float((Q.T@f)[-1])
        rec.close(name+'_top_reflection_consistency',top,2*D+v*h,tol['top_consistency_absolute'])
        error=abs(mean_reset-float(ref_continuum[nodes//2-1]))
        rows.append({'nodes':nodes,'spacing':h,'step':dt,'queue_length':length,
                     'refractory':r,'finite_mean_at_reset':mean_reset,
                     'continuum_mean_at_reset':float(ref_continuum[nodes//2-1]),
                     'mean_error':error,'stationary_rate':rate,
                     'continuum_rate':1/(r+float(ref_continuum[nodes//2-1])),
                     'top_generator':top,'top_continuum_generator':2*D,
                     'linear_solves':2})
    for previous,current in zip(rows[:-1],rows[1:]):
        current['observed_mean_order']=float(np.log(previous['mean_error']/current['mean_error'])/np.log(2))
    rec.json('constant_rate_panel_summary',{'rows':rows,
             'convergence_order_gate':None,
             'interpretation':'Three predetermined reflected finite-chain grids; no full continuum convergence or gradient convergence conclusion.'})
    return rows


def negative_controls(rec, core, cfg):
    for name in cfg['negative_controls']:
        p=dict(cfg['base'])
        inputs=np.array([0.])
        active=np.zeros(p['nodes']);active[0]=1.
        queue=np.zeros(p['queue_length'])
        if name=='cfl_violation':
            p['step']=1.
        elif name=='negative_initial_active':
            active[0]=-.1
        elif name=='reset_mass_not_one':
            p['reset_distribution']=[0.]*p['nodes']
        elif name=='nonfinite_input':
            inputs[0]=np.nan
        elif name=='nonfinite_grid_size':
            p['nodes']=float('nan')
        else:
            raise ValueError('Unknown frozen negative control')
        persisted={'config':p,'inputs':inputs,'active':active,'queue':queue}
        if name=='nonfinite_grid_size':
            persisted={'base_config':cfg['base'],'changed_field':'nodes',
                       'replacement_value':np.array([p['nodes']]),
                       'inputs':inputs,'active':active,'queue':queue}
        rec.call('negative/'+name,'forward',core.forward,(p,inputs,active,queue),persisted,core.DomainError)


def verify_sources(expected_manifest):
    path=ROOT/'SOURCE_FREEZE.json'
    if identity(path)['sha256']!=expected_manifest:
        raise ValueError('Manifest SHA256 differs')
    manifest=json.loads(path.read_text())
    actual=[]
    for row in manifest['files']:
        if Path(row['file']).name!=row['file']:
            raise ValueError('Source must be a local basename')
        found=identity(ROOT/row['file'])
        if found!=row:
            raise ValueError('Frozen source differs: '+row['file'])
        actual.append(found)
    required={'population_flow.py','qualify_population_flow.py','protocol.json','run_once.py'}
    if not required.issubset({row['file'] for row in actual}):
        raise ValueError('Manifest omits a required file')
    return actual


def run(output, manifest_sha256, source_commit):
    output=output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    rec=Records(output)
    before=None
    after=None
    failures=[]
    summaries=[]
    constants=[]
    rec.json('started',{'source_commit':source_commit,'manifest_sha256':manifest_sha256,
                        'python':platform.python_version(),'numpy':np.__version__,'training_runs':0})
    try:
        before=verify_sources(manifest_sha256)
        rec.json('source_identity_before',before)
        cfg=json.loads((ROOT/'protocol.json').read_text())
        rec.json('protocol_used',cfg)
        spec=importlib.util.spec_from_file_location('hcsn_population_flow',ROOT/'population_flow.py')
        core=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        for case in cfg['dynamic_cases']:
            try:
                summaries.append(dynamic_case(rec,core,cfg,case))
            except Exception as error:
                details={'case':case['id'],'exception_type':type(error).__name__,
                         'reason':str(error),'traceback':traceback.format_exc()}
                failures.append(details)
                rec.json(case['id']+'/case_failure',details)
                rec.check(case['id']+'_completed',False,**details)
        for name,function in (('queue_timing',queue_timing),('constant_rate_panel',constant_rate_panel),
                              ('negative_controls',negative_controls)):
            try:
                result=function(rec,core,cfg)
                if name=='constant_rate_panel':
                    constants=result
            except Exception as error:
                details={'exception_type':type(error).__name__,'reason':str(error),
                         'traceback':traceback.format_exc()}
                failures.append({'section':name,**details})
                rec.json(name+'_failure',details)
                rec.check(name+'_completed',False,**details)
    except Exception as error:
        details={'exception_type':type(error).__name__,'reason':str(error),'traceback':traceback.format_exc()}
        failures.append(details)
        rec.json('run_failure',details)
        rec.check('run_completed',False,**details)
    try:
        after=verify_sources(manifest_sha256)
        rec.json('source_identity_after',after)
        rec.check('frozen_sources_unchanged',before==after)
    except Exception as error:
        rec.check('source_recheck_completed',False,exception_type=type(error).__name__,reason=str(error))
    expected={'forward':41,'reverse':4,'step':9,'checked':3,'features':3,
              'coefficients':3,'generator':3,'linear_solve':6}
    for name,value in expected.items():
        rec.check('explicit_count_'+name,rec.calls.get(name,0)==value,
                  observed=rec.calls.get(name,0),expected=value)
    rec.check('dynamic_cases_complete',len(summaries)==2)
    rec.check('constant_grids_complete',len(constants)==3)
    failed=[row for row in rec.checks if not row['passed']]
    rec.json('artifact_manifest',{'files':list(rec.files),
             'scope':'Immutable original artifacts before this manifest; summary identifies it.'})
    elapsed=time.perf_counter()-started
    report={'schema':'hcsn.population-flow-queue.results.v1','passed':not failed and not failures,
            'source_commit':source_commit,'manifest_sha256':manifest_sha256,
            'source_before':before,'source_after':after,'exceptions':failures,
            'checks_total':len(rec.checks),'checks_failed':len(failed),'failed_checks':failed,
            'checks':rec.checks,'explicit_call_counts':rec.calls,'dynamic_cases':summaries,
            'constant_rate_grids':constants,'artifact_manifest':rec.files[-1],
            'phase_seconds_before_summary':dict(rec.seconds),'wall_before_summary_seconds':elapsed,
            'unclassified_before_summary_seconds':elapsed-sum(rec.seconds.values()),
            'cost_scope':'Recorded explicit calls include nested helpers. Objective arithmetic, checks and summary preparation appear in unclassified time. No solver, producer or prior-task replay.',
            'training_runs':0,'per_call_retries':0,
            'scope':'Finite absorbing/reflected lattice with external input and fixed queue, two weight/input/state VJPs, timing and mass controls, and three constant-rate grids. No continuum gradient or coupled moving-boundary claim.'}
    rec.json('summary',report)
    print(json.dumps({'passed':report['passed'],'checks_total':len(rec.checks),
                      'checks_failed':len(failed),'explicit_call_counts':rec.calls,
                      'phase_seconds_after_summary':dict(rec.seconds),
                      'wall_after_summary_seconds':time.perf_counter()-started},allow_nan=False))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--source-commit',required=True)
    args=parser.parse_args()
    if not re.fullmatch('[0-9a-f]{64}',args.manifest_sha256):
        parser.error('Full manifest SHA256 required')
    if not re.fullmatch('[0-9a-f]{40}',args.source_commit):
        parser.error('Full published source commit required')
    raise SystemExit(run(args.output,args.manifest_sha256,args.source_commit))
