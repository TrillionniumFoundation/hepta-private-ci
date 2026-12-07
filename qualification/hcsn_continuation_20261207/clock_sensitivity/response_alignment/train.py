"""Only the response readout is refitted; all recurrent state parameters stay fixed."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'dynamic_development'))
from trace import ARMS,SEEDS,TIMES
from verify_trace import assets
from prediction_head import MemoryGuard
from feature_contract import response_feature,augmented,predict,score
from study_v2 import check_protocol,one_thread,sha,write


def verified(folder,name):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if sha(folder/name)!=manifest[name]:raise ValueError('changed prior '+name)
    return np.load(folder/name,allow_pickle=False)


def run(output,diagnostic,previous,geometry,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    initial=verified(diagnostic,'initial_arrays.npz');prior=verified(previous,'training_features.npz')
    inputs=verified(previous,'input_populations.npz');old=verified(geometry,'heads.npz')
    train_target=initial['target'];validation_target=np.concatenate((prior['target__validation__linear_filter'][:,:64],
        prior['target__validation__nonlinear_coupled_flow'][:,:64]),axis=-1)
    data={'train':(initial['raw'],initial['shared'],train_target),
        'validation':(inputs['validation'][:64],prior['shared__hold_age__validation'][:,:64,24:],validation_target)}
    guard=MemoryGuard(memory_source)
    values=initial['shared'][0,:,:2]
    memory_before=np.column_stack([guard.memory_read(values,np.full(64,q)) for q in (-1.,1.)])
    geometry_start=json.loads((geometry/'START.json').read_text());pins=dict(geometry_start['source_sha256'])
    for n,s in pins.items():
        if sha(HERE/n)!=s:raise ValueError('changed inherited source')
    folder=Path(__file__).resolve().parent
    for path in [*sorted(folder.glob('*.py')),folder/'PROTOCOL.md',HERE/'linear_response/operator_response.py']:
        pins[str(path.relative_to(HERE))]=sha(path)
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'previous_manifests':{str(p):sha(p/'MANIFEST.json') for p in (diagnostic,previous,geometry)},
        'old_head_sha256':sha(geometry/'heads.npz'),'theta':1.,'new_fits_per_model':1,
        'train_population':900101,'validation_population':900103,'indices':list(range(64)),
        'fresh_population_not_generated':True,'memory_before':guard.receipt()})
    heads,arrays,records,calls={},{'train_target':train_target,'validation_target':validation_target},[],[]
    reused=0;fit_seconds=0.
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}';features={}
            for phase,(raw,shared,target) in data.items():
                cached=initial[key+'__features'] if phase=='train' else prior[key+'__validation'][:,:64]
                result=response_feature(arm,params,raw,shared,TIMES,tables,manifest,cached)
                features[phase]=result.pop('features');arrays[key+'__'+phase+'_features']=features[phase]
                reused+=int(result['cached_real_reused']);calls.append({'seed':seed,'arm':arm,'phase':phase,**result})
            scale=old[key+'__scale'][:26];output_scale=old[key+'__output_scale']
            metric=old[key+'__metric'][:26,:26];baseline=old[key+'__changed_metric_weights'][:26].copy()
            started=time.perf_counter();a,b=augmented(features['train'],train_target,scale,output_scale,metric)
            aligned=np.linalg.lstsq(a,b,rcond=None)[0];elapsed=time.perf_counter()-started;fit_seconds+=elapsed
            objective=lambda w:float(np.mean((a@w-b)**2)*len(a))
            if objective(aligned)>objective(baseline)+1e-12:raise ArithmeticError('actual response objective increased')
            stationarity=float(abs(a.T@(a@aligned-b)).max())
            if stationarity>1e-9:raise ArithmeticError('response solve stationarity failed')
            rows=[]
            for method,weight in (('baseline',baseline),('aligned',aligned)):
                padded=np.vstack((weight,np.zeros((3,4))))
                guard.publish_prediction(padded[:,:2]);guard.publish_prediction(padded[:,2:])
                zero_error=float(abs(predict(np.zeros((1,1,26)),weight,scale,output_scale)).max())
                if zero_error!=0.:raise ArithmeticError('zero response no longer maps to zero')
                for phase,feature in features.items():
                    scored=score(feature,data[phase][2],weight,scale,output_scale)
                    arrays[f'{key}__{phase}__{method}_prediction']=scored.pop('prediction')
                    rows.append({'phase':phase,'method':method,**{n:v.tolist() for n,v in scored.items()}})
                heads[key+'__'+method+'_weights']=weight
            for name,value in (('scale',scale),('output_scale',output_scale),('metric',metric)):heads[key+'__'+name]=value
            records.append({'seed':seed,'arm':arm,'head_coefficients':104,'state_parameter_updates':0,
                'fit_seconds':elapsed,'augmented_condition_number':float(np.linalg.cond(a)),
                'stationarity':stationarity,'baseline_objective':objective(baseline),'aligned_objective':objective(aligned),
                'aligned_raw_feature_weight_norm':np.linalg.norm(aligned*output_scale/scale[:,None],axis=0).tolist(),'scores':rows})
            print(json.dumps({'seed':seed,'arm':arm,'fit_seconds':elapsed,'objective_ratio':objective(aligned)/objective(baseline)}),flush=True)
    memory_after=np.column_stack([guard.memory_read(values,np.full(64,q)) for q in (-1.,1.)])
    if not np.array_equal(memory_before,memory_after):raise ArithmeticError('prediction fit changed protected memory')
    cache_start=time.perf_counter();np.savez_compressed(output/'heads.npz',**heads)
    np.savez_compressed(output/'training_arrays.npz',**arrays);cache_seconds=time.perf_counter()-cache_start
    write(output/'RESULTS.json',{'records':records,'calls':calls,'new_fits':6,
        'new_checkpoint_encoders':sum(len(r['calls']) for r in calls),'reused_real_feature_batches':reused,
        'new_state_updates':0,'fit_seconds':fit_seconds,'cache_seconds':cache_seconds,
        'cache_uncompressed_bytes':sum(a.nbytes for a in [*heads.values(),*arrays.values()]),
        'cache_compressed_bytes':sum((output/n).stat().st_size for n in ('heads.npz','training_arrays.npz')),
        'memory_guard':guard.receipt(),'memory_read_bitwise_unchanged':True,'no_validation_selection':True,
        'seconds':time.perf_counter()-began})
    write(output/'HEAD_SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'sha256':{p.name:sha(p) for p in (output/'START.json',output/'RESULTS.json',output/'heads.npz')},
        'fresh_population_not_generated':True})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','diagnostic','previous','geometry','memory-source'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.diagnostic,args.previous,args.geometry,args.memory_source)
