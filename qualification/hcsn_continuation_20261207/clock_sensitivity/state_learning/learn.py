"""Actual tied-recurrent learning, bounded line search, and pre-check parameter seal."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

from trace import ARMS,SEEDS,TIMES,HERE,THETA_BOUNDS,encode
from readout_credit import MESH_LIMIT,fit_credit,observe
from profiled_geometry import geometry
from verify_trace import assets
from study_v2 import check_protocol,one_thread,sha,write
sys.path.insert(0,str(HERE/'dynamic_development'))
from prediction_head import MemoryGuard


def verified_archive(folder,name):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if sha(folder/name)!=manifest[name]:raise ValueError('changed prior artifact: '+name)
    return np.load(folder/name,allow_pickle=False)


def compact(fitted):
    return {k:v for k,v in fitted.items() if k not in ('weights','prediction')}


def run(output,diagnostic,previous,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    initial=verified_archive(diagnostic,'initial_arrays.npz')
    diagnostic_manifest=json.loads((diagnostic/'MANIFEST.json').read_text())
    if sha(diagnostic/'RESULTS.json')!=diagnostic_manifest['RESULTS.json']:
        raise ValueError('changed original diagnostic record')
    diagnostic_rows=json.loads((diagnostic/'RESULTS.json').read_text())['rows']
    prior_features=verified_archive(previous,'training_features.npz')
    prior_inputs=verified_archive(previous,'input_populations.npz')
    target,raw,shared=initial['target'],initial['raw'],initial['shared']
    validation_raw=prior_inputs['validation'][:64]
    validation_shared=prior_features['shared__hold_age__validation'][:,:64,24:]
    validation_target=np.concatenate((prior_features['target__validation__linear_filter'][:,:64],
        prior_features['target__validation__nonlinear_coupled_flow'][:,:64]),axis=-1)
    guard=MemoryGuard(memory_source)
    before=np.column_stack([guard.memory_read(shared[0,:,:2],np.full(64,q)) for q in (-1.,1.)])
    source=Path(__file__).resolve().parent
    names=('trace.py','readout_credit.py','profiled_geometry.py','learn.py','evaluate.py','summarize_learning.py','check_tasks.py','LEARNING_PROTOCOL.md')
    paths=[source/name for name in names]+[HERE/'dynamic_development/prediction_head.py',
        HERE/'dynamic_development/task_family.py',HERE/'state_development/recurrent_trace.py',HERE/'state_development/memory_probe.py',
        HERE/'state_development/gated_trace.py',HERE/'state_development/verify_trace.py']
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in paths},
        'diagnostic_manifest_sha256':sha(diagnostic/'MANIFEST.json'),'previous_manifest_sha256':sha(previous/'MANIFEST.json'),
        'theta_bounds':THETA_BOUNDS,'maximum_accepted_updates':8,'backtracking_trials_per_update':3,
        'train_population':900101,'train_indices':list(range(64)),
        'validation_population':900103,'validation_indices':list(range(64)),
        'memory_guard_before':guard.receipt(),'new_check_population_generated':False})
    records,training_arrays,heads=[],{'train_target':target,'validation_target':validation_target},{ }
    fit_count,encoder_count,state_updates=0,0,0
    for seed in SEEDS:
        params,tables,table_manifest=assets(seed)
        for arm in ARMS:
            model_started=time.perf_counter()
            key=f'{seed}__{arm}'
            original=next(r for r in diagnostic_rows if (r['model_seed'],r['arm'])==(seed,arm))
            center,scale,output_scale=(initial[key+'__'+n] for n in ('center','scale','output_scale'))
            feature,tangent=(initial[key+'__'+n] for n in ('features','tangent'))
            fitted={**original['initial'],'weights':initial[key+'__weights'].copy()}
            theta=1.;trials=[];curve=[];candidates=[];stop='maximum_updates'
            current_trace=original['forward']
            def publish(weight):
                guard.publish_prediction(weight[:,:2]);guard.publish_prediction(weight[:,2:])
            def assess(iteration):
                nonlocal encoder_count
                value=encode(arm,params,validation_raw,TIMES,tables,table_manifest,theta=theta,dtheta=0.)
                encoder_count+=1
                feature_validation=np.concatenate((value.pop('features'),validation_shared),axis=-1)
                value.pop('feature_tangent')
                head_started=time.perf_counter()
                score=observe(feature_validation,validation_target,fitted['weights'],center,scale,output_scale)
                score['head_and_metrics_seconds']=time.perf_counter()-head_started
                training_arrays[f'{key}__accepted_{iteration}__validation_features']=feature_validation
                training_arrays[f'{key}__accepted_{iteration}__validation_prediction']=score.pop('prediction')
                score['forward']=value
                entry={'iteration':iteration,'theta':theta,'training':compact(fitted),'validation':score,'forward':current_trace}
                curve.append(entry);candidates.append((theta,fitted['weights'].copy(),entry))
            publish(fitted['weights']);assess(0)
            for iteration in range(1,9):
                metric_started=time.perf_counter()
                metric=geometry(feature,tangent,target,fitted['weights'],center,scale,output_scale)
                metric['seconds']=time.perf_counter()-metric_started
                if abs(metric['augmented_loss']-fitted['loss'])>1e-12 or abs(metric['gradient_same_augmented_objective']-fitted['gradient'])>1e-11:
                    raise ArithmeticError('profiled geometry differs from the actual ridge/mesh objective')
                if metric['gradient_cancellation_error']>1e-10 or metric['derivative_linear_solve_relative_residual']>1e-8:
                    raise ArithmeticError('differentiated readout solve failed its residual check')
                gradient=fitted['gradient']
                if abs(gradient)<=1e-12:stop='gradient_stationary';break
                unconstrained=-.5*gradient/(metric['profiled_gn_curvature']+1e-12)
                delta=float(np.clip(unconstrained,-.1,.1));accepted=False
                for attempt in range(3):
                    unprojected=theta+delta*(.5**attempt)
                    proposal=float(np.clip(unprojected,*THETA_BOUNDS))
                    if proposal==theta:stop='projected_interval_boundary';break
                    value=encode(arm,params,raw,TIMES,tables,table_manifest,theta=proposal)
                    encoder_count+=1
                    trial_feature=np.concatenate((value.pop('features'),shared),axis=-1)
                    trial_tangent=np.concatenate((value.pop('feature_tangent'),np.zeros_like(shared)),axis=-1)
                    fit_started=time.perf_counter()
                    trial=fit_credit(trial_feature,trial_tangent,target,center,scale,output_scale)
                    trial['head_fit_and_credit_seconds']=time.perf_counter()-fit_started
                    fit_count+=1;publish(trial['weights'])
                    descent=trial['loss']<=fitted['loss']+1e-4*gradient*(proposal-theta)
                    stable=trial['maximum_mesh_nmse']<=MESH_LIMIT
                    accepted=bool(descent and stable)
                    index=len(trials)
                    for name,array in (('features',trial_feature),('tangent',trial_tangent),('weights',trial['weights'])):
                        training_arrays[f'{key}__trial_{index}__{name}']=array
                    trials.append({'iteration':iteration,'attempt':attempt,'theta_before':theta,'theta_proposed':proposal,
                        'unconstrained_delta':unconstrained,'trust_radius_clipped':delta!=unconstrained,
                        'interval_projected':proposal!=unprojected,'geometry':metric,'accepted':accepted,
                        'armijo_pass':bool(descent),'mesh_pass':bool(stable),'training':compact(trial),'forward':value})
                    if accepted:
                        if guard.digest()!=guard.initial_digest:raise ArithmeticError('slow memory changed before state publication')
                        theta,feature,tangent,fitted,current_trace=proposal,trial_feature,trial_tangent,trial,value
                        state_updates+=1
                        if guard.digest()!=guard.initial_digest:raise ArithmeticError('state publication changed slow memory')
                        assess(iteration);break
                if not accepted:
                    if stop!='projected_interval_boundary':stop='three_trials_rejected'
                    break
            baseline=np.asarray(curve[0]['validation']['mse'])
            eligible=[i for i,(_,_,row) in enumerate(candidates) if
                np.all(np.asarray(row['validation']['mse'])<=1.05*baseline+1e-10) and row['validation']['maximum_mesh_nmse']<=MESH_LIMIT]
            selected=min(eligible,key=lambda i:(candidates[i][2]['validation']['worst_nmse'],i)) if eligible else 0
            chosen_theta,chosen_weights,chosen=candidates[selected]
            publish(chosen_weights)
            for name,value in (('center',center),('scale',scale),('output_scale',output_scale),
                ('baseline_weights',candidates[0][1]),('selected_weights',chosen_weights),('selected_theta',np.asarray(chosen_theta))):
                heads[key+'__'+name]=value
            records.append({'model_seed':seed,'arm':arm,'initial_theta':1.,'selected_theta':chosen_theta,
                'selected_iteration':chosen['iteration'],'eligible_iterations':[candidates[i][2]['iteration'] for i in eligible],
                'stability_fallback':not bool(eligible),'accepted_updates':len(curve)-1,'stop_reason':stop,
                'selection_metric':'worst validation NMSE subject to every-view retention and absolute mesh constraint',
                'trials':trials,'curve':curve,'free_state_parameters':1,'head_fit_parameters':116,
                'training_and_validation_seconds':time.perf_counter()-model_started,
                'selected_feedback_parameter_changed':abs(chosen_theta-1.)>1e-8})
            print(json.dumps({'seed':seed,'arm':arm,'theta':chosen_theta,'accepted_updates':len(curve)-1,
                'trials':len(trials),'initial_validation':curve[0]['validation']['mean_nmse'],
                'selected_validation':chosen['validation']['mean_nmse'],'stop':stop}),flush=True)
    after=np.column_stack([guard.memory_read(shared[0,:,:2],np.full(64,q)) for q in (-1.,1.)])
    if not np.array_equal(before,after):raise ArithmeticError('actual state/head learning changed memory reads')
    np.savez_compressed(output/'training_arrays.npz',**training_arrays)
    np.savez_compressed(output/'heads.npz',**heads)
    write(output/'RESULTS.json',{'records':records,'actual_new_head_fits':fit_count,'actual_checkpoint_encoders':encoder_count,
        'prior_diagnostic_head_fits':18,'prior_diagnostic_checkpoint_encoders':18,'actual_accepted_state_updates':state_updates,
        'memory_guard':guard.receipt(),'memory_read_bitwise_unchanged':True,'memory_read_maximum_change':float(abs(before-after).max()),
        'seconds':time.perf_counter()-began,'new_check_population_generated':False,'global_learning_stability_claimed':False})
    write(output/'PARAMETER_SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'sha256':{p.name:sha(p) for p in (output/'START.json',output/'RESULTS.json',output/'heads.npz')},
        'new_check_population_not_yet_generated':True,'selected_state_parameter_count':6})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','diagnostic','previous','memory-source'):parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.diagnostic,args.previous,args.memory_source)
