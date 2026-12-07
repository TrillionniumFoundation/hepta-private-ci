"""Paired timing and original-array verification of the affine reduction only."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'null_response_fresh'))
from trace import SEEDS,encode
from verify_trace import assets
from tasks import TIMES,REGIMES
from operator_response import encode_response
from study_v2 import check_protocol,one_thread,sha,write


def run(output,original,trained):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    for folder in (original,trained):
        manifest=json.loads((folder/'MANIFEST.json').read_text())
        if any(sha(folder/n)!=s for n,s in manifest.items()):raise ValueError('changed prior artifact')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    prior=np.load(original/'check_arrays.npz',allow_pickle=False);heads=np.load(trained/'heads.npz',allow_pickle=False)
    paths=[*sorted(Path(__file__).parent.glob('*.py')),Path(__file__).with_name('PROTOCOL.md'),
        HERE/'state_learning/trace.py',HERE/'null_response_fresh/tasks.py']
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in paths},
        'original_manifest_sha256':sha(original/'MANIFEST.json'),'head_manifest_sha256':sha(trained/'MANIFEST.json'),
        'exposed_data_only':True,'new_fit_count':0,'new_populations_generated':False})
    calls,rows,arrays=[],[],{};head_seconds=0.
    for seed in SEEDS:
        params,tables,manifest=assets(seed);key=f'{seed}__ordinary_linear'
        for regime in REGIMES:
            raw=prior[regime+'__raw'];null=raw.copy();null[:,:,[0,2]]=0.
            observed=prior[f'{regime}__{key}__real_features']
            reference=prior[f'{regime}__{key}__reference_features']
            difference=observed-reference;single=None
            for index,method in enumerate(('dual','single','single','dual')):
                if method=='dual':
                    a=encode('ordinary_linear',params,raw,TIMES,tables,manifest,theta=1.,dtheta=0.)
                    b=encode('ordinary_linear',params,null,TIMES,tables,manifest,theta=1.,dtheta=0.)
                    if not np.array_equal(a['features'],observed[:,:,:24]) or not np.array_equal(b['features'],reference[:,:,:24]):
                        raise ArithmeticError('original dual feature replay changed')
                    record={'seconds':a['seconds']+b['seconds'],'checkpoint_encoders':2}
                else:
                    result=encode_response(params,raw,TIMES,tables,manifest);feature=result.pop('features')
                    if single is not None and not np.array_equal(feature,single):raise ArithmeticError('single replay changed')
                    single=feature;record={**result,'checkpoint_encoders':1}
                calls.append({'seed':seed,'regime':regime,'index':index,'method':method,**record})
            single_feature=np.concatenate((single,difference[:,:,24:]),axis=-1)
            feature_error=float(abs(single_feature-difference).max())
            if feature_error>1e-10:raise ArithmeticError('affine response state identity failed')
            arrays[f'{regime}__{seed}__response_features']=single_feature
            started=time.perf_counter();scale=heads[key+'__scale'];output_scale=heads[key+'__output_scale']
            for head in ('original','changed_metric'):
                weights=heads[key+'__'+head+'_weights']
                prediction=(single_feature/scale)@weights[:-1]*output_scale
                expected=prior[f'{regime}__{key}__{head}__response__prediction']
                prediction_error=float(abs(prediction-expected).max())
                if prediction_error>1e-10:raise ArithmeticError('same frozen response head diverged')
                target=prior[regime+'__target']
                mse=np.mean((prediction-target)**2,axis=1);prior_mse=np.mean((expected-target)**2,axis=1)
                arrays[f'{regime}__{seed}__{head}__prediction']=prediction
                rows.append({'seed':seed,'regime':regime,'head':head,'maximum_feature_error':feature_error,
                    'maximum_prediction_error':prediction_error,'maximum_mse_error':float(abs(mse-prior_mse).max()),
                    'mean_nmse':float(np.mean(mse/np.mean(target**2,axis=1)))})
            head_seconds+=time.perf_counter()-started
    cache_start=time.perf_counter();np.savez_compressed(output/'response_arrays.npz',**arrays)
    cache_seconds=time.perf_counter()-cache_start
    totals={method:[sum(r['seconds'] for r in calls if r['index']==index) for index in indices]
        for method,indices in (('dual',(0,3)),('single',(1,2)))}
    result={'scope':'exposed-data exact affine implementation control; no fresh task claim','rows':rows,'calls':calls,
        'timing_totals':totals,'single_to_dual_ratios':[a/b for a,b in zip(totals['single'],totals['dual'])],
        'actual_checkpoint_encoders':sum(r['checkpoint_encoders'] for r in calls),'new_fits':0,'new_state_updates':0,
        'head_seconds':head_seconds,'cache_seconds':cache_seconds,'cache_uncompressed_bytes':sum(a.nbytes for a in arrays.values()),
        'cache_compressed_bytes':(output/'response_arrays.npz').stat().st_size,'seconds':time.perf_counter()-began,
        'identity_passed':True,'old_unknown_recomputed':False,'old_six_seed_gate':None}
    write(output/'RESULTS.json',result)
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})
    print(json.dumps({k:v for k,v in result.items() if k not in ('calls','rows')},indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','original','trained'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.original,args.trained)
