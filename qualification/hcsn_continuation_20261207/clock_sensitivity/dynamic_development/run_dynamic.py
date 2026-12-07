"""Frozen-design, protected-readout dynamic-prediction development experiment."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

from prediction_head import MemoryGuard,fit,predict
from task_family import DT,FAMILIES,TRAIN_TIMES,CHECK_TIMES,events,targets,snapshot,hold_age_features
from linear_control import forward as linear_forward
from study_v2 import ARMS,HERE,KEYS,PRIOR,check_protocol,encode,one_thread,sha,write,validate_backend
from probe_mesh import promoted_model
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'state_development'))
from gated_trace import features as ordinary_hold

SEEDS=(860201,860203)
FAST_ARMS=tuple(ARMS)+('ordinary_linear',)


def prepared(population,count,times):
    raw=events(population,count)
    began=time.perf_counter()
    truth=targets(raw,times)
    target_seconds=time.perf_counter()-began
    rows=[]
    for factor in (1,2):
        for at in times:
            prefix=raw[:,:round(at/DT)]
            x=np.repeat(prefix,factor,axis=1)
            x[:,:,0]*=x[:,:,1]
            x[:,:,2]*=x[:,:,3]
            began=time.perf_counter()
            slow,trace_cost=ordinary_hold(x,DT/factor,'hold')
            ages=np.zeros((len(x),2))
            for step in range(x.shape[1]):
                ages=np.where(x[:,step,[1,3]]>.5,0.,ages+DT/factor)
            shared=np.column_stack((slow[:,:2],ages))
            hold_seconds=time.perf_counter()-began
            began=time.perf_counter()
            expected=snapshot(x,DT/factor)
            difference=float(abs(shared-expected).max())
            if difference>2e-14:raise ArithmeticError('actual Hold write rule disagrees with the independent last-event oracle')
            rows.append({'x':x,'shared':shared,'truth_memory':expected[:,:2],
                'seconds':at,'dt':DT/factor,'hold_seconds':hold_seconds,'oracle_verification_seconds':time.perf_counter()-began,
                'hold_oracle_max_error':difference,'hold_cost':trace_cost})
    return rows,{f:np.concatenate((truth[f],truth[f]),axis=0) for f in FAMILIES},target_seconds


def feature_view(arm,seed,row,params,tables,manifest):
    began=time.perf_counter()
    if arm=='hold_age':
        value=hold_age_features(row['shared'])
        metrics={'encoder_seconds':time.perf_counter()-began,'setup_seconds':0.,'state_scalars':8,
            'state_boolean_scalars':2,'stored_hidden_coefficients':0,'effective_hidden_coefficients':0}
    elif arm=='ordinary_linear':
        model=promoted_model('tanh',row['dt'],tables,manifest)
        setup=time.perf_counter()-began
        began=time.perf_counter();result=linear_forward(model,params,row['x'])
        value=result.pop('features')
        metrics={'encoder_seconds':time.perf_counter()-began,'setup_seconds':setup,**result}
    else:
        value,metrics=encode('half_euler_native',arm,row['dt'],params,row['x'],tables,manifest)
        metrics.update(stored_hidden_coefficients=240,effective_hidden_coefficients=232)
    if value.shape!=(len(row['x']),24):raise ArithmeticError('same 24 fast/time coordinates required')
    fast_count=0 if arm=='hold_age' else metrics['state_scalars']
    return np.concatenate((value,row['shared']),axis=1),{
        'arm':arm,'model_seed':seed,'query_time_seconds':row['seconds'],'dt':row['dt'],
        'latent_count':len(row['x']),'feature_width':28,'trainable_coefficients_per_output':29,
        'shared_hold_seconds_not_duplicated':row['hold_seconds'],
        'fast_state_float_scalars':fast_count,'shared_state_float_scalars':8,'shared_state_boolean_scalars':2,
        'combined_state_float_scalars':fast_count+8,'fixed_geometry_in_hidden_coefficient_count':False,**metrics}


def run(output,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter()
    folder=Path(__file__).resolve().parent
    sources=[folder/name for name in ('task_family.py','linear_control.py','prediction_head.py','run_dynamic.py','summarize_dynamic.py','PROTOCOL.md')]
    sources += [HERE/'state_development/gated_trace.py']
    backend=validate_backend()
    guard=MemoryGuard(memory_source)
    write(output/'START.json',{'scope':'separate dynamic DEV; original 6-seed confirmation unchanged',
        'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in sources},
        'parent_protocol_sha256':sha(HERE/'fresh_v2/PROTOCOL.json'),'backend':backend,
        'hidden_seeds':SEEDS,'arms':FAST_ARMS+('hold_age',),'train_population':900101,'validation_population':900103,
        'check_population':900107,'train_count':256,'validation_count':128,'check_count':256,
        'training_times':TRAIN_TIMES,'check_times':CHECK_TIMES,'dt':DT,'refinement':2,
        'memory_guard_before':guard.receipt(),'old_confirmation_accessed':False})
    train,yt,ttrain=prepared(900101,256,TRAIN_TIMES)
    validation,yv,tvalid=prepared(900103,128,TRAIN_TIMES)
    small=events(900101,256)[:16]
    t0=time.perf_counter();coarse=targets(small,TRAIN_TIMES,10);fine=targets(small,TRAIN_TIMES,20)
    target_error=max(float(abs(coarse[f]-fine[f]).max()) for f in FAMILIES)
    if target_error>1e-8:raise ArithmeticError('independent nonlinear target accuracy gate failed')
    write(output/'TARGET_VERIFICATION.json',{'rk4_10_vs_20_max_error':target_error,'threshold':1e-8,
        'reference_seconds':{'train':ttrain,'validation':tvalid,'verification':time.perf_counter()-t0},
        'target_generator_imports_cell_encoder':False})
    before=np.column_stack([guard.memory_read(train[0]['shared'][:,:2],np.full(256,q)) for q in (-1.,1.)])
    tables=np.load(HERE.parent/'frozen_tables.npz',allow_pickle=False)
    manifest=json.loads((HERE.parent/'TABLES.json').read_text())
    original=np.load(PRIOR/'robustness_results/candidates.npz',allow_pickle=False)
    hidden={seed:{k:original[f'{seed}__hidden__{k}'].astype(float) for k in KEYS} for seed in SEEDS}
    models=[(seed,arm) for seed in SEEDS for arm in FAST_ARMS]+[(None,'hold_age')]
    all_arrays,head_arrays,choices,costs,chosen={},{},[],[],{}
    for split,truth in (('train',yt),('validation',yv)):
        for family in FAMILIES:all_arrays[f'target__{split}__{family}']=truth[family]
    geometry={}
    for arm in ARMS:
        for dt in (DT,DT/2):
            prefix=f'{arm}:{dt}__'
            geometry[prefix[:-2]]={key[len(prefix):]:int(tables[key].size) for key in tables.files if key.startswith(prefix)}
    write(output/'FIXED_GEOMETRY.json',{'table_sha256':sha(HERE.parent/'frozen_tables.npz'),
        'stored_table_scalar_counts_including_unused_attributes':geometry,'fixed_tables_trainable':False,
        'ordinary_linear_uses_tanh_geometry_plus_fixed_timescales':28,
        'ordinary_linear_runtime_normalization_scalars':1,'hold_age_fixed_time_constants':[.1,.5,2.],
        'hidden_seed_coefficients':240,'effective_hidden_coefficients_with_zero_query_channel':232,
        'hidden_coefficients_trainable':False,'prediction_fit_scalars_per_candidate':58,
        'normalization_constants_per_candidate_pair':56,'normalization_fit_reused_for_all_32_candidates':True})
    for seed,arm in models:
        key=f'{seed if seed is not None else "shared"}__{arm}'
        features={}
        for split,dataset in (('train',train),('validation',validation)):
            values=[]
            for row in dataset:
                value,cost=feature_view(arm,seed,row,hidden.get(seed),tables,manifest)
                values.append(value);costs.append({'split':split,**cost})
            features[split]=np.asarray(values)
            all_arrays[f'{key}__{split}']=features[split]
        for family in FAMILIES:
            result=fit(features['train'],yt[family],features['validation'],yv[family],guard)
            prefix=f'{key}__{family}__'
            chosen[(seed,arm,family)]=(result['weights'][result['stable_index']].copy(),result['center'],result['scale'])
            for name in ('center','scale','weights','validation_predictions'):
                head_arrays[prefix+name]=result.pop(name)
            choices.append({'model_seed':seed,'arm':arm,'family':family,**result})
        print(json.dumps({'stage':'fit','seed':seed,'arm':arm,'candidates':len(choices)*32}),flush=True)
    after=np.column_stack([guard.memory_read(train[0]['shared'][:,:2],np.full(256,q)) for q in (-1.,1.)])
    if not np.array_equal(before,after):raise ArithmeticError('actual prediction learner changed protected memory reads')
    np.savez_compressed(output/'training_features.npz',**all_arrays)
    np.savez_compressed(output/'heads.npz',**head_arrays)
    write(output/'FIT.json',{'choices':choices,'head_candidates':len(choices)*32,'right_hand_sides':len(choices)*64,
        'fitted_coefficients_per_candidate':58,'hidden_parameter_updates':0,'memory_guard_after_learning':guard.receipt(),
        'memory_read_bitwise_equal_after_actual_learning':True,'memory_read_max_change':float(abs(before-after).max())})
    write(output/'HEAD_SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'check_population_not_yet_generated':True,'sha256':{p.name:sha(p) for p in (output/'START.json',output/'FIT.json',output/'heads.npz')}})
    check,ycheck,tcheck=prepared(900107,256,CHECK_TIMES)
    write(output/'CHECK_START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'head_seal_sha256':sha(output/'HEAD_SEAL.json'),'population':900107,'target_generation_seconds':tcheck})
    predictions,check_features,rows,memory_rows,head_costs={},{},[],[],[]
    for view in check:
        memory=np.column_stack([guard.memory_read(view['shared'][:,:2],np.full(256,q)) for q in (-1.,1.)])
        memory_rows.append({'query_time_seconds':view['seconds'],'dt':view['dt'],
            'mse':np.mean((memory-view['truth_memory'])**2,axis=0).tolist(),
            'hold_oracle_max_error':view['hold_oracle_max_error'],'all_prediction_families_share_exact_memory_read':True})
    for seed,arm in models:
        key=f'{seed if seed is not None else "shared"}__{arm}'
        values=[]
        for row in check:
            value,cost=feature_view(arm,seed,row,hidden.get(seed),tables,manifest)
            values.append(value);costs.append({'split':'check',**cost})
        value=np.asarray(values);check_features[key]=value
        for family in FAMILIES:
            started=time.perf_counter();result=predict(value,*chosen[(seed,arm,family)])
            head_costs.append({'model_seed':seed,'arm':arm,'family':family,'head_seconds':time.perf_counter()-started,
                'read_queries':len(value)*len(value[0]),'outputs_per_query':2})
            predictions[f'{key}__{family}']=result
            for i,view in enumerate(check):
                mse=np.mean((result[i]-ycheck[family][i])**2,axis=0)
                zero=np.mean(ycheck[family][i]**2,axis=0)
                for coordinate in range(2):
                    rows.append({'model_seed':seed,'arm':arm,'family':family,'query_time_seconds':view['seconds'],
                        'dt':view['dt'],'coordinate':coordinate,'mse':float(mse[coordinate]),
                        'zero_mse':float(zero[coordinate]),'nmse':float(mse[coordinate]/zero[coordinate])})
        print(json.dumps({'stage':'check','seed':seed,'arm':arm,'rows':len(rows)}),flush=True)
    np.savez_compressed(output/'check_predictions.npz',**predictions,**{f'target__{f}':ycheck[f] for f in FAMILIES})
    np.savez_compressed(output/'check_features.npz',**check_features)
    np.savez_compressed(output/'input_populations.npz',train=events(900101,256),validation=events(900103,128),check=events(900107,256))
    write(output/'RESULTS.json',{'rows':rows,'encoder_costs':costs,'encoder_calls':len(costs),
        'head_candidates':len(choices)*32,'right_hand_sides':len(choices)*64,'memory_rows':memory_rows,
        'shared_hold_encoder_calls':18,'shared_hold_seconds':sum(r['hold_seconds'] for r in train+validation+check),
        'prediction_head_costs':head_costs,
        'memory_guard':guard.receipt(),'hidden_parameter_updates':0,'seconds':time.perf_counter()-began,
        'old_confirmation_accessed':False,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','memory-source'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.memory_source)
