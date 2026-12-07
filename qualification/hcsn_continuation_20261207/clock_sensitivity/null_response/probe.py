"""No-fit reference interventions derived only from observed inputs and initial state."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'));sys.path.insert(0,str(HERE/'readout_geometry'))
from trace import ARMS,SEEDS,encode
from verify_trace import assets
from paired_tasks import TIMES,REGIMES,DT,stratum
from head_geometry import predict
from study_v2 import check_protocol,one_thread,sha,write

PRIORS=('original','changed_metric')
VARIANTS=('raw','subtract_zero_fast','subtract_zero_payload')


def reference(arm,params,observed,tables,manifest,mode):
    if mode=='zero_fast':signal=np.zeros_like(observed[:1])
    elif mode=='zero_payload':
        signal=observed.copy();signal[:,:,[0,2]]=0.
    else:raise ValueError('declared target-free reference mode required')
    return encode(arm,params,signal,TIMES,tables,manifest,theta=1.,dtheta=0.)


def run(output,previous,trained):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    for folder in (previous,trained):
        m=json.loads((folder/'MANIFEST.json').read_text())
        if any(sha(folder/n)!=s for n,s in m.items()):raise ValueError('changed original geometry artifact')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    prior=np.load(previous/'check_arrays.npz',allow_pickle=False)
    heads=np.load(trained/'heads.npz',allow_pickle=False)
    original=json.loads((previous/'RESULTS.json').read_text())
    source=Path(__file__).resolve().parent
    paths=[source/'probe.py',source/'summarize.py',source/'PROTOCOL.md',HERE/'state_learning/trace.py',
        HERE/'state_development/recurrent_trace.py',HERE/'state_development/memory_probe.py',
        HERE/'state_development/verify_trace.py',HERE/'readout_geometry/head_geometry.py',HERE/'readout_geometry/paired_tasks.py']
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in paths},
        'previous_manifest_sha256':sha(previous/'MANIFEST.json'),'trained_manifest_sha256':sha(trained/'MANIFEST.json'),
        'scope':'post-observation causal diagnostic, no new population or fit',
        'reference_api_accepts_target':False,'priors':PRIORS,'variants':VARIANTS})
    rows,clock_rows,encoders,identities,arrays=[],[],[],[],{}
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}'
            center,scale,output_scale=(heads[key+'__'+n] for n in ('center','scale','output_scale'))
            empty=reference(arm,params,prior['normal__raw'],tables,manifest,'zero_fast')
            empty_features=empty.pop('features');empty.pop('feature_tangent')
            arrays[key+'__empty_features']=empty_features
            encoders.append({'model_seed':seed,'arm':arm,'reference':'zero_fast','regime':'shared','actual_batch':1,**empty})
            for regime in REGIMES:
                raw,shared,target=(prior[regime+'__'+n] for n in ('raw','shared','target'))
                feature=prior[regime+'__'+key+'__features']
                matched=reference(arm,params,raw,tables,manifest,'zero_payload')
                matched_features=matched.pop('features');matched.pop('feature_tangent')
                arrays[f'{regime}__{key}__matched_features']=matched_features
                real_cost=next(r for r in original['forwards'] if (r['model_seed'],r['arm'],r['regime'])==(seed,arm,regime))
                encoders.append({'model_seed':seed,'arm':arm,'reference':'zero_payload','regime':regime,'actual_batch':128,
                    'reused_real_encoder_seconds':real_cost['seconds'],
                    'matched_two_trajectory_seconds':real_cost['seconds']+matched['seconds'],
                    'paired_fast_scalars_per_independent_trajectory':[2*r['state_scalars'] for r in matched['receipts']],
                    'shared_slow_float_scalars':8,'shared_slow_boolean_scalars':2,**matched})
                null_slow=shared.copy();null_slow[:,:,:2]=0.
                references={'subtract_zero_fast':np.concatenate((np.broadcast_to(empty_features,matched_features.shape),null_slow),axis=-1),
                    'subtract_zero_payload':np.concatenate((matched_features,null_slow),axis=-1)}
                for head in PRIORS:
                    head_started=time.perf_counter()
                    weight=heads[key+'__'+head+'_weights']
                    real=prior[f'{regime}__{key}__{head}__prediction']
                    ref={};direct_errors={};predictions={'raw':real}
                    for variant,value in references.items():
                        ref[variant]=predict(value,weight,center,scale,output_scale)
                        predictions[variant]=real-ref[variant]
                        direct=((feature-value)/scale)@weight[:-1]*output_scale
                        direct_errors[variant]=float(abs(direct-predictions[variant]).max())
                        if direct_errors[variant]>1e-10:raise ArithmeticError('reference subtraction identity failed')
                        arrays[f'{regime}__{key}__{head}__{variant}__reference']=ref[variant]
                    payload_error=predictions['subtract_zero_payload']-target
                    decomposed=ref['subtract_zero_fast']+(ref['subtract_zero_payload']-ref['subtract_zero_fast'])+payload_error
                    decomposition_error=float(abs(real-target-decomposed).max())
                    if decomposition_error>1e-10:raise ArithmeticError('causal response decomposition failed')
                    identities.append({'seed':seed,'arm':arm,'regime':regime,'head':head,
                        'direct_difference_errors':direct_errors,'decomposition_error':decomposition_error,
                        'reference_head_and_identity_seconds':time.perf_counter()-head_started})
                    for variant,value in predictions.items():
                        arrays[f'{regime}__{key}__{head}__{variant}__prediction']=value
                        error=value-target;raw_error=real-target
                        for view in range(12):
                            for coordinate in range(4):
                                e=error[view,:,coordinate];zero=float(np.mean(target[view,:,coordinate]**2))
                                correction=np.zeros_like(e) if variant=='raw' else ref[variant][view,:,coordinate]
                                mse=float(np.mean(e*e));bias2=float(np.mean(e)**2)
                                ref2=float(np.mean(correction**2));cross=float(np.mean(raw_error[view,:,coordinate]*correction))
                                raw_mse=float(np.mean(raw_error[view,:,coordinate]**2))
                                if abs(mse-(raw_mse+ref2-2*cross))>1e-10:raise ArithmeticError('non-additive MSE decomposition failed')
                                rows.append({'regime':regime,'seed':seed,'arm':arm,'head':head,'variant':variant,
                                    'time':TIMES[view%6],'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                    'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow','coordinate':coordinate%2,
                                    'mse':mse,'zero_mse':zero,'nmse':mse/zero,'bias2':bias2,'centered_mse':mse-bias2,
                                    'reference_mse':ref2,'raw_error_reference_cross':cross})
                        mesh=np.mean(((value[:6]-value[6:])/output_scale)**2,axis=1)
                        for view in range(6):
                            for coordinate in range(4):
                                clock_rows.append({'regime':regime,'seed':seed,'arm':arm,'head':head,'variant':variant,
                                    'time':TIMES[view],'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow',
                                    'coordinate':coordinate%2,'mesh_nmse':float(mesh[view,coordinate])})
                print(json.dumps({'seed':seed,'arm':arm,'regime':regime,'new_reference_seconds':matched['seconds']}),flush=True)
    np.savez_compressed(output/'reference_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clock_rows,'encoders':encoders,'identities':identities,
        'new_checkpoint_encoders':18,'reused_real_encoders':12,'new_head_fits':0,'head_parameter_updates':0,
        'seconds':time.perf_counter()-began,'new_populations_generated':False,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','previous','trained'):parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.previous,args.trained)
