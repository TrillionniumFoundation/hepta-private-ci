"""Fresh frozen-head dual trajectories; reference construction has no target input."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'readout_geometry'))
from trace import ARMS,SEEDS,encode
from verify_trace import assets
from head_geometry import predict
from tasks import TIMES,DT,REGIMES,generate,stratum
from study_v2 import check_protocol,one_thread,sha,write

PRIORS=('original','changed_metric')
VARIANTS=('raw','response')


def reference_input(observed):
    result=observed.copy();result[:,:,[0,2]]=0.
    return result


def run(output,sealed,trained):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    seal=json.loads((sealed/'SEAL.json').read_text())
    if sha(trained/'heads.npz')!=seal['trained_heads_sha256']:raise ValueError('changed frozen heads')
    if any(sha(HERE/n)!=s for n,s in seal['source_sha256'].items()):raise ValueError('changed frozen source')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'seal_sha256':sha(sealed/'SEAL.json'),'sealed_at_utc':seal['created_at_utc'],
        'new_populations_not_yet_generated':True,'cold_process':True,'no_fit_or_selection':True})
    started=time.perf_counter();cases=generate();data_seconds=time.perf_counter()-started
    heads=np.load(trained/'heads.npz',allow_pickle=False)
    arrays,rows,clocks,calls,checks={},[],[],[],[]
    setup_seconds=head_seconds=0.
    for regime,case in cases.items():
        for name in ('raw','shared','target'):arrays[regime+'__'+name]=case[name]
    for seed in SEEDS:
        started=time.perf_counter();params,tables,manifest=assets(seed);setup_seconds+=time.perf_counter()-started
        for arm in ARMS:
            key=f'{seed}__{arm}';previous=None
            center,scale,output_scale=(heads[key+'__'+n] for n in ('center','scale','output_scale'))
            for regime in REGIMES:
                case=cases[regime];null=reference_input(case['raw']);retained={}
                for repeat,role in enumerate(('real','matched','matched','real')):
                    encoded=encode(arm,params,case['raw'] if role=='real' else null,TIMES,tables,manifest,theta=1.,dtheta=0.)
                    feature=encoded.pop('features');tangent=encoded.pop('feature_tangent')
                    if np.any(tangent):raise ArithmeticError('zero eligibility was not zero')
                    if role in retained:
                        if not np.array_equal(feature,retained[role]):raise ArithmeticError('ABBA replay changed features')
                    else:retained[role]=feature
                    calls.append({'seed':seed,'arm':arm,'regime':regime,'call_index':repeat,'role':role,**encoded,
                        'retained_feature_bytes':feature.nbytes,'allocated_checkpoint_tangent_bytes':tangent.nbytes})
                real=np.concatenate((retained['real'],case['shared']),axis=-1)
                slow=case['shared'].copy();slow[:,:,:2]=0.
                reference=np.concatenate((retained['matched'],slow),axis=-1)
                arrays[f'{regime}__{key}__real_features']=real
                arrays[f'{regime}__{key}__reference_features']=reference
                local={};maximum_identity=0.;started=time.perf_counter()
                for prior in PRIORS:
                    weight=heads[key+'__'+prior+'_weights']
                    raw=predict(real,weight,center,scale,output_scale)
                    null_prediction=predict(reference,weight,center,scale,output_scale)
                    predictions={'raw':raw,'response':raw-null_prediction}
                    direct=((real-reference)/scale)@weight[:-1]*output_scale
                    error=float(abs(direct-predictions['response']).max());maximum_identity=max(maximum_identity,error)
                    if error>1e-10:raise ArithmeticError('response identity failed')
                    for variant,prediction in predictions.items():
                        local[prior+'__'+variant]=prediction
                        arrays[f'{regime}__{key}__{prior}__{variant}__prediction']=prediction
                        residual=prediction-case['target']
                        mse=np.mean(residual**2,axis=1);bias=np.mean(residual,axis=1)**2
                        zero=np.mean(case['target']**2,axis=1)
                        mesh=np.mean(((prediction[:6]-prediction[6:])/output_scale)**2,axis=1)
                        for view in range(12):
                            for c in range(4):
                                rows.append({'regime':regime,'seed':seed,'arm':arm,'prior':prior,'variant':variant,
                                    'time':TIMES[view%6],'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                    'family':'linear_filter' if c<2 else 'nonlinear_coupled_flow','coordinate':c%2,
                                    'mse':float(mse[view,c]),'bias2':float(bias[view,c]),
                                    'centered_mse':float(mse[view,c]-bias[view,c]),'zero_mse':float(zero[view,c]),
                                    'nmse':float(mse[view,c]/zero[view,c])})
                        for view in range(6):
                            for c in range(4):
                                clocks.append({'regime':regime,'seed':seed,'arm':arm,'prior':prior,'variant':variant,
                                    'time':TIMES[view],'family':'linear_filter' if c<2 else 'nonlinear_coupled_flow',
                                    'coordinate':c%2,'mesh_nmse':float(mesh[view,c])})
                head_seconds+=time.perf_counter()-started
                paired_error=0.
                if previous is not None:
                    for name,value in {'real':real,'reference':reference,**local}.items():
                        paired_error=max(paired_error,float(abs(value[[0,6]]-previous[name][[0,6]]).max()))
                    if paired_error!=0.:raise ArithmeticError('future event changed past prediction')
                previous={'real':real,'reference':reference,**local}
                checks.append({'seed':seed,'arm':arm,'regime':regime,'direct_identity_error':maximum_identity,
                    'paired_past_error':paired_error,'paired_past_checked':regime==REGIMES[1],
                    'ABBA_feature_replay_max_abs':0.})
                print(json.dumps({'seed':seed,'arm':arm,'regime':regime,'identity':maximum_identity,
                    'encoder_seconds':sum(c['seconds'] for c in calls[-4:])}),flush=True)
    started=time.perf_counter();np.savez_compressed(output/'check_arrays.npz',**arrays)
    cache_seconds=time.perf_counter()-started
    if sha(trained/'heads.npz')!=seal['trained_heads_sha256']:raise ArithmeticError('frozen heads mutated')
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clocks,'calls':calls,'checks':checks,
        'actual_encoders':len(calls),'unique_encoders':24,'new_fits':0,'state_updates':0,
        'data_generation_seconds':data_seconds,'asset_loading_seconds':setup_seconds,'head_and_metrics_seconds':head_seconds,
        'cache_seconds':cache_seconds,'cache_uncompressed_array_bytes':sum(a.nbytes for a in arrays.values()),
        'cache_compressed_bytes':(output/'check_arrays.npz').stat().st_size,
        'existing_head_file_bytes':(trained/'heads.npz').stat().st_size,'seconds':time.perf_counter()-began,
        'target_reference':{r:{k:v for k,v in c.items() if k not in ('raw','target','shared')} for r,c in cases.items()},
        'old_unknown_recomputed':False,'old_six_seed_gate':None,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','sealed','trained'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.sealed,args.trained)
