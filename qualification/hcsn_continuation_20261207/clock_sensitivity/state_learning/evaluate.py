"""Cold-process new rollouts from sealed learned state parameters and heads."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

from trace import ARMS,SEEDS,HERE,DT,encode
from check_tasks import CHECK_TIMES,REGIMES,generate
from readout_credit import observe
from verify_trace import assets
from study_v2 import one_thread,check_protocol,sha,write
sys.path.insert(0,str(HERE/'dynamic_development'))
from prediction_head import MemoryGuard


def run(output,trained,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    seal=json.loads((trained/'PARAMETER_SEAL.json').read_text())
    if any(sha(trained/name)!=digest for name,digest in seal['sha256'].items()):
        raise ValueError('learned parameters changed after pre-check seal')
    start=json.loads((trained/'START.json').read_text())
    if any(sha(HERE/name)!=digest for name,digest in start['source_sha256'].items()):
        raise ValueError('state-learning or evaluation source changed after seal')
    heads=np.load(trained/'heads.npz',allow_pickle=False)
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'parameter_seal_sha256':sha(trained/'PARAMETER_SEAL.json'),
        'parameter_sealed_at_utc':seal['created_at_utc'],'cold_process':True,
        'check_populations_not_yet_generated':True,'regimes':REGIMES,'times':CHECK_TIMES,
        'no_fitting_or_selection':True,'original_missing_confirmation_recomputed':False})
    guard=MemoryGuard(memory_source);arrays,rows,clock_rows,forward_rows,memory_rows={ },[],[],[],[]
    input_records=[];encoder_calls=0
    for regime,population in REGIMES:
        started=time.perf_counter();raw,shared,target,receipt=generate(regime,population)
        receipt['generation_seconds']=time.perf_counter()-started;input_records.append(receipt)
        arrays[regime+'__raw'],arrays[regime+'__shared'],arrays[regime+'__target']=raw,shared,target
        for view in range(6):
            prediction=np.column_stack([guard.memory_read(shared[view,:,:2],np.full(128,q)) for q in (-1.,1.)])
            memory_rows.append({'regime':regime,'query_time_seconds':CHECK_TIMES[view%3],
                'dt':DT if view<3 else DT/2,'mse':np.mean((prediction-shared[view,:,:2])**2,axis=0).tolist()})
        for seed in SEEDS:
            params,tables,manifest=assets(seed)
            for arm in ARMS:
                key=f'{seed}__{arm}'
                center,scale,output_scale=(heads[key+'__'+n] for n in ('center','scale','output_scale'))
                selected=float(heads[key+'__selected_theta']);baseline_feature=None
                for profile,theta in (('baseline',1.),('selected',selected)):
                    cached=profile=='selected' and selected==1.
                    if cached:
                        feature=baseline_feature
                        record={'seconds':0.,'reused_baseline_encoder':True,'theta':theta}
                    else:
                        result=encode(arm,params,raw,CHECK_TIMES,tables,manifest,theta=theta,dtheta=0.)
                        encoder_calls+=1;feature=np.concatenate((result.pop('features'),shared),axis=-1)
                        result.pop('feature_tangent');record=result
                    if profile=='baseline':baseline_feature=feature
                    prefix=f'{regime}__{key}__{profile}'
                    started=time.perf_counter()
                    score=observe(feature,target,heads[key+'__'+profile+'_weights'],center,scale,output_scale)
                    head_seconds=time.perf_counter()-started
                    arrays[prefix+'__features'],arrays[prefix+'__prediction']=feature,score.pop('prediction')
                    forward_rows.append({'regime':regime,'model_seed':seed,'arm':arm,'profile':profile,
                        'theta':theta,'head_seconds':head_seconds,
                        'feature_max_change_from_frozen_theta':float(abs(feature-baseline_feature).max()),**record})
                    for view in range(6):
                        for k in range(4):
                            zero=float(np.mean(target[view,:,k]**2))
                            rows.append({'regime':regime,'population':population,'model_seed':seed,'arm':arm,'profile':profile,
                                'family':'linear_filter' if k<2 else 'nonlinear_coupled_flow','coordinate':k%2,
                                'query_time_seconds':CHECK_TIMES[view%3],'dt':DT if view<3 else DT/2,
                                'mse':score['mse'][view][k],'zero_mse':zero,'nmse':score['nmse'][view][k]})
                    for view in range(3):
                        for k in range(4):
                            clock_rows.append({'regime':regime,'model_seed':seed,'arm':arm,'profile':profile,
                                'family':'linear_filter' if k<2 else 'nonlinear_coupled_flow','coordinate':k%2,
                                'query_time_seconds':CHECK_TIMES[view],'mesh_nmse':score['mesh_nmse'][view][k]})
                    print(json.dumps({'regime':regime,'seed':seed,'arm':arm,'profile':profile,'theta':theta,
                        'mean_nmse':score['mean_nmse'],'maximum_mesh_nmse':score['maximum_mesh_nmse']}),flush=True)
    np.savez_compressed(output/'check_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clock_rows,'forwards':forward_rows,'inputs':input_records,
        'memory_rows':memory_rows,'memory_guard':guard.receipt(),'actual_checkpoint_encoders':encoder_calls,
        'head_or_state_parameter_updates':0,'seconds':time.perf_counter()-began,
        'timing_scope':'CPU eligibility implementation with zero tangent; includes its arithmetic, not optimized native inference',
        'scientific_qualification_claimed':False,'no_fitting_or_selection':True})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','trained','memory-source'):parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained,args.memory_source)
