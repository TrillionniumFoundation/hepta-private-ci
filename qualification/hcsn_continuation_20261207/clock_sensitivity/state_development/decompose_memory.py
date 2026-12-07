"""Matched blank/event-clock and factorial memory readout decomposition."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from verify_trace import assets
from directional_head import predict
from memory_probe import counterfactuals, GAPS, PROFILES
from robust_head import views
from study_v2 import ARMS, encode, one_thread, sha, write


def centered(prediction,target):
    yc,pc=target-target.mean(),prediction-prediction.mean()
    denominator=float(yc@yc)
    covariance=float(pc@yc)
    return {'bias':float(prediction.mean()-target.mean()),
        'centered_slope':covariance/denominator,
        'r_squared':covariance**2/max(denominator*float(pc@pc),1e-300),
        'centered_mse':float(np.mean((pc-yc)**2))}


def metrics(value,a,b):
    left,right=np.split(value,2)
    target=np.r_[a,b]
    return {'mse':float(np.mean((value-target)**2)),
        'nmse':float(np.mean((value-target)**2)/np.mean(target**2)),
        'common':centered((left+right)/2,(a+b)/2),
        'query':centered((right-left)/2,(b-a)/2)}


def run(output,heads_path,original_memory):
    one_thread()
    output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter()
    params,tables,manifest=assets(860201)
    heads=np.load(heads_path,allow_pickle=False)
    original=views(880003,128)['id'][0].astype(float)
    old_manifest=json.loads((original_memory/'MANIFEST.json').read_text())
    assert sha(original_memory/'predictions.npz')==old_manifest['predictions.npz']
    previous=np.load(original_memory/'predictions.npz',allow_pickle=False)
    write(output/'START.json',{'scope':'development factorial diagnostic; no learning or qualification',
        'population':880003,'count':128,'model_seed':860201,'profiles':PROFILES,'arms':ARMS,
        'gaps':GAPS,'head_sha256':sha(heads_path),'original_memory_manifest_sha256':sha(original_memory/'MANIFEST.json'),
        'source_sha256':sha(Path(__file__)),'confirmation_accessed':False})
    rows,predictions,features=[],{},{}
    calls,seconds,replay_error=0,0.,0.
    for profile in PROFILES:
        for arm in ARMS:
            prefix=f'{profile}__{arm}__'
            weight,center,scale=(heads[prefix+k] for k in ('stable','center','scale'))
            for gap in GAPS:
                x,target,a,b=counterfactuals(original,gap)
                values={}
                for label,zero_a,zero_b in (('full',False,False),('a_only',False,True),('b_only',True,False),('blank',True,True)):
                    signal=x.copy()
                    if zero_a:signal[:,:,0]=0.
                    if zero_b:signal[:,:,2]=0.
                    f,cost=encode(profile,arm,.025,params,signal,tables,manifest)
                    calls+=1
                    seconds+=cost['encoder_seconds']
                    value=predict(f,weight,center,scale)
                    values[label]=value
                    predictions[f'{prefix}gap{gap}__{label}']=value
                    if label=='full':
                        difference=float(abs(value-previous[f'{prefix}gap{gap}']).max())
                        replay_error=max(replay_error,difference)
                        if difference>1e-9:raise ArithmeticError('matched full case did not replay the original memory diagnostic')
                        if profile=='half_euler_native':features[f'{arm}__gap{gap}']=f
                corrected=values['full']-values['blank']
                interaction=values['full']-values['a_only']-values['b_only']+values['blank']
                blank_left,blank_right=np.split(values['blank'],2)
                int_left,int_right=np.split(interaction,2)
                rows.append({'profile':profile,'arm':arm,'gap_seconds':gap*.025,
                    'original':metrics(values['full'],a,b),'blank_subtracted':metrics(corrected,a,b),
                    'blank_common_mean':float(np.mean((blank_left+blank_right)/2)),
                    'blank_query_mean':float(np.mean((blank_right-blank_left)/2)),
                    'ab_interaction_rms':float(np.sqrt(np.mean(interaction**2))),
                    'ab_common_rms':float(np.sqrt(np.mean(((int_left+int_right)/2)**2))),
                    'ab_query_rms':float(np.sqrt(np.mean(((int_right-int_left)/2)**2)))})
            print(json.dumps({'profile':profile,'arm':arm,'encoder_calls':calls}),flush=True)
    np.savez_compressed(output/'predictions.npz',**predictions)
    np.savez_compressed(output/'counterfactual_features.npz',**features)
    write(output/'RESULTS.json',{'rows':rows,'encoder_calls':calls,'encoder_seconds':seconds,
        'replay_max_error':replay_error,'head_fits':0,'seconds':time.perf_counter()-began,
        'centering_uses_zero_payload_interventions':True,'posthoc_label_mean_correction_applied':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','heads','original-memory'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    run(args.output,args.heads,args.original_memory)
