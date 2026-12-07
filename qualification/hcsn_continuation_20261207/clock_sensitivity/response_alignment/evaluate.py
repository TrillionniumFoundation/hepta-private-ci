"""New instances and read times generated only after all aligned head seals."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import ARMS,SEEDS
from verify_trace import assets
from feature_contract import response_feature,score
from aligned_tasks import TIMES,REGIMES,DT,generate,stratum
from study_v2 import check_protocol,one_thread,sha,write


def run(output,trained):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    seal=json.loads((trained/'HEAD_SEAL.json').read_text())
    if any(sha(trained/n)!=s for n,s in seal['sha256'].items()):raise ValueError('changed sealed head')
    start=json.loads((trained/'START.json').read_text())
    if any(sha(HERE/n)!=s for n,s in start['source_sha256'].items()):raise ValueError('changed frozen source')
    heads=np.load(trained/'heads.npz',allow_pickle=False);output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter()
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'head_seal_sha256':sha(trained/'HEAD_SEAL.json'),'sealed_at_utc':seal['created_at_utc'],
        'fresh_populations_not_yet_generated':True,'cold_process':True,'normal_population':900149,'extra_write_seed':900151})
    started=time.perf_counter();cases=generate();data_seconds=time.perf_counter()-started
    arrays,rows,clocks,calls,checks={},[],[],[],[];head_seconds=0.
    for regime,case in cases.items():
        for name in ('raw','target','shared'):arrays[regime+'__'+name]=case[name]
    for repetition in (0,1):
        for seed in SEEDS:
            params,tables,manifest=assets(seed)
            for arm in ARMS if repetition==0 else ARMS[::-1]:
                key=f'{seed}__{arm}';previous=None
                scale,output_scale=(heads[key+'__'+n] for n in ('scale','output_scale'))
                for regime in REGIMES:
                    case=cases[regime]
                    result=response_feature(arm,params,case['raw'],case['shared'],TIMES,tables,manifest)
                    feature=result.pop('features');calls.append({'repetition':repetition,'seed':seed,'arm':arm,'regime':regime,**result})
                    feature_key=f'{regime}__{key}__features'
                    if repetition:
                        if not np.array_equal(feature,arrays[feature_key]):raise ArithmeticError('repeat changed response feature')
                        continue
                    arrays[feature_key]=feature;local={};started=time.perf_counter()
                    for method in ('baseline','aligned'):
                        value=score(feature,case['target'],heads[key+'__'+method+'_weights'],scale,output_scale)
                        prediction=value.pop('prediction');local[method]=prediction
                        arrays[f'{regime}__{key}__{method}__prediction']=prediction
                        for view in range(12):
                            for c in range(4):
                                rows.append({'regime':regime,'seed':seed,'arm':arm,'method':method,
                                    'time':TIMES[view%6],'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                    'family':'linear_filter' if c<2 else 'nonlinear_coupled_flow','coordinate':c%2,
                                    **{n:float(value[n][view,c]) for n in ('mse','zero_mse','nmse','bias2','centered_mse')}})
                        for view in range(6):
                            for c in range(4):
                                clocks.append({'regime':regime,'seed':seed,'arm':arm,'method':method,'time':TIMES[view],
                                    'family':'linear_filter' if c<2 else 'nonlinear_coupled_flow','coordinate':c%2,
                                    'mesh_nmse':float(value['mesh_nmse'][view,c])})
                    head_seconds+=time.perf_counter()-started
                    past=0.
                    if previous is not None:
                        for name,value in {'feature':feature,**local}.items():
                            past=max(past,float(abs(value[[0,6]]-previous[name][[0,6]]).max()))
                        if past!=0.:raise ArithmeticError('future intervention changed the past')
                    previous={'feature':feature,**local}
                    checks.append({'seed':seed,'arm':arm,'regime':regime,'paired_past_error':past})
                    print(json.dumps({'seed':seed,'arm':arm,'regime':regime,'actual_encoders':len(result['calls']),
                        'encoding_seconds':result['seconds']}),flush=True)
    cache_started=time.perf_counter();np.savez_compressed(output/'check_arrays.npz',**arrays)
    cache_seconds=time.perf_counter()-cache_started
    if sha(trained/'heads.npz')!=seal['sha256']['heads.npz']:raise ArithmeticError('inference changed frozen heads')
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clocks,'calls':calls,'checks':checks,
        'actual_checkpoint_encoders':sum(len(r['calls']) for r in calls),'unique_checkpoint_encoders':20,
        'new_fits':0,'new_state_updates':0,'data_generation_seconds':data_seconds,
        'head_and_metrics_seconds':head_seconds,'cache_seconds':cache_seconds,
        'cache_uncompressed_bytes':sum(a.nbytes for a in arrays.values()),
        'cache_compressed_bytes':(output/'check_arrays.npz').stat().st_size,
        'target_reference':{r:{k:v for k,v in c.items() if k not in ('raw','target','shared')} for r,c in cases.items()},
        'seconds':time.perf_counter()-began,'old_unknown_recomputed':False,'old_six_seed_gate':None})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--trained',required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained)
