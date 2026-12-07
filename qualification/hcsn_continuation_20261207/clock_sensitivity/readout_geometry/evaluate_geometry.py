"""New paired events and time strata evaluated only after all head seals."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import ARMS,SEEDS,encode
from verify_trace import assets
from paired_tasks import DT,TIMES,REGIMES,generate,stratum
from head_geometry import METHODS,scores
from study_v2 import one_thread,check_protocol,sha,write


def run(output,trained):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    seal=json.loads((trained/'HEAD_SEAL.json').read_text())
    if any(sha(trained/n)!=s for n,s in seal['sha256'].items()):raise ValueError('changed sealed head')
    start=json.loads((trained/'START.json').read_text())
    if any(sha(HERE/n)!=s for n,s in start['source_sha256'].items()):raise ValueError('changed frozen source')
    heads=np.load(trained/'heads.npz',allow_pickle=False)
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'head_seal_sha256':sha(trained/'HEAD_SEAL.json'),'sealed_at_utc':seal['created_at_utc'],
        'new_populations_not_yet_generated':True,'normal_population':900127,'extra_write_seed':900131,
        'cold_process':True,'no_fit_or_selection':True,'times':TIMES})
    cases=generate();arrays,rows,clock_rows,forward_rows,paired,leverage_rows={},[],[],[],[],[]
    for regime,case in cases.items():
        for name in ('raw','shared','target'):arrays[regime+'__'+name]=case[name]
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}'
            center,scale,output_scale,transform=(heads[key+'__'+n] for n in ('center','scale','output_scale','transform'))
            previous_feature=None;previous_predictions={}
            for regime in REGIMES:
                case=cases[regime]
                encoded=encode(arm,params,case['raw'],TIMES,tables,manifest,theta=1.,dtheta=0.)
                feature=np.concatenate((encoded.pop('features'),case['shared']),axis=-1);encoded.pop('feature_tangent')
                arrays[regime+'__'+key+'__features']=feature
                forward_rows.append({'regime':regime,'model_seed':seed,'arm':arm,**encoded})
                predictions={}
                for method in METHODS:
                    started=time.perf_counter();score=scores(feature,case['target'],heads[key+'__'+method+'_weights'],center,scale,output_scale,transform)
                    head_seconds=time.perf_counter()-started
                    predictions[method]=score['prediction'];arrays[f'{regime}__{key}__{method}__prediction']=score['prediction']
                    for view in range(12):
                        for coordinate in range(4):
                            rows.append({'regime':regime,'model_seed':seed,'arm':arm,'method':method,
                                'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow','coordinate':coordinate%2,
                                'time':TIMES[view%6],'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                **{name:float(score[name][view,coordinate]) for name in ('mse','bias2','centered_mse','zero_mse','nmse')},
                                'head_seconds_shared_for_all_rows':head_seconds})
                    for view in range(6):
                        for coordinate in range(4):
                            clock_rows.append({'regime':regime,'model_seed':seed,'arm':arm,'method':method,
                                'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow','coordinate':coordinate%2,
                                'time':TIMES[view],'stratum':stratum(TIMES[view]),'mesh_nmse':float(score['mesh_nmse'][view,coordinate])})
                    if method=='original':
                        arrays[regime+'__'+key+'__leverage']=score['leverage']
                        for view in range(12):
                            leverage_rows.append({'regime':regime,'model_seed':seed,'arm':arm,'time':TIMES[view%6],
                                'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                'mean':float(score['leverage'][view].mean()),'maximum':float(score['leverage'][view].max())})
                equivalence=float(abs(predictions['original']-predictions['transported']).max())
                if equivalence>1e-8:raise ArithmeticError('fresh transported head lost numerical equivalence')
                pair_error=0.;was_paired=previous_feature is not None
                if previous_feature is not None:
                    pair_error=float(abs(previous_feature[[0,6]]-feature[[0,6]]).max())
                    for method in METHODS:
                        pair_error=max(pair_error,float(abs(previous_predictions[method][[0,6]]-predictions[method][[0,6]]).max()))
                    if pair_error!=0.:raise ArithmeticError('future intervention changed pre-event state or output')
                previous_feature,previous_predictions=feature,predictions
                paired.append({'regime':regime,'model_seed':seed,'arm':arm,'transport_equivalence_max_abs':equivalence,
                    'pre_event_feature_and_prediction_max_abs':pair_error,'paired_past_check_performed':was_paired})
                print(json.dumps({'seed':seed,'arm':arm,'regime':regime,'transport_error':equivalence,'paired_past_error':pair_error}),flush=True)
    np.savez_compressed(output/'check_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clock_rows,'forwards':forward_rows,'paired_checks':paired,
        'leverage_rows':leverage_rows,'actual_checkpoint_encoders':12,'head_or_state_fits':0,
        'input_records':{k:{n:v for n,v in c.items() if n not in ('raw','shared','target')} for k,c in cases.items()},
        'seconds':time.perf_counter()-began,'no_fit_or_selection':True,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--trained',required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained)
