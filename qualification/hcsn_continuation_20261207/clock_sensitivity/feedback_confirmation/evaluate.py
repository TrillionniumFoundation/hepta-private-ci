"""One new population after parameter sealing; no fitting or online updates."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'feedback_learning'))
from learner_context import ARMS,SEEDS,assets,linear_setup,promoted_model,directions,response,score,MemoryGuard,protected,publish
from task_spec import TIMES,DT,REGIMES,generate,stratum
from study_v2 import check_protocol,one_thread,sha,write

SEAL='f6c88fb8132b335ee6ddf451ebf330c703e3a07a30fe689fc5f2dc1f854741e8'


def run(output,trained,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    if sha(trained/'HEAD_SEAL.json')!=SEAL:raise ValueError('unexpected trained parameter seal')
    seal=json.loads((trained/'HEAD_SEAL.json').read_text())
    if any(sha(trained/n)!=s for n,s in seal['sha256'].items()):raise ValueError('changed trained parameters or records')
    pins=dict(json.loads((trained/'START.json').read_text())['source_sha256'])
    if any(sha(HERE/n)!=s for n,s in pins.items()):raise ValueError('changed inherited source')
    folder=Path(__file__).resolve().parent
    for p in [*sorted(folder.glob('*.py')),*sorted(folder.glob('*.md'))]:pins[str(p.relative_to(HERE))]=sha(p)
    heads=np.load(trained/'heads.npz',allow_pickle=False);output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'head_seal_sha256':SEAL,'trained_sealed_at_utc':seal['created_at_utc'],'fresh_populations_not_yet_generated':True,
        'cold_process':True,'normal_population':900173,'extra_write_seed':900179,'n':128,'times':TIMES})
    started=time.perf_counter();cases=generate();data_seconds=time.perf_counter()-started
    guard=MemoryGuard(memory_source);memory_values=cases['normal']['shared'][0,:,:2]
    before=np.column_stack([guard.memory_read(memory_values,np.full(128,q)) for q in (-1.,1.)])
    arrays,rows,clocks,calls,checks={},[],[],[],[];head_seconds=0.
    for regime,case in cases.items():
        for name in ('raw','shared','target'):arrays[regime+'__'+name]=case[name]
    for repetition in (0,1):
        for seed in SEEDS:
            params,tables,manifest=assets(seed)
            for arm in ARMS if repetition==0 else ARMS[::-1]:
                key=f'{seed}__{arm}';basis=heads[key+'__basis'];base=params['recurrent']
                if arm=='ordinary_linear':base=linear_setup(promoted_model('tanh',DT,tables,manifest),params)['recurrent']
                if not np.array_equal(basis,directions(base)[0]):raise ArithmeticError('changed physical feedback basis')
                scale,output_scale=(heads[key+'__'+n] for n in ('scale','output_scale'));previous={}
                for regime in REGIMES:
                    case=cases[regime]
                    for method in ('baseline','learned') if repetition==0 else ('learned','baseline'):
                        eta=np.zeros(2) if method=='baseline' else heads[key+'__eta']
                        weight=heads[key+'__'+method+'_weights'];protected(guard)
                        value=response(arm,params,case['raw'],case['shared'],TIMES,tables,manifest,basis,eta,axis=None)
                        feature=value.pop('features');value.pop('eligibility');protected(guard)
                        calls.append({'repetition':repetition,'seed':seed,'arm':arm,'regime':regime,'method':method,**value})
                        started=time.perf_counter();publish(guard,weight)
                        scored=score(feature,case['target'],weight,scale,output_scale);prediction=scored.pop('prediction')
                        feature_key=f'{regime}__{key}__{method}__features';prediction_key=f'{regime}__{key}__{method}__prediction'
                        if repetition:
                            if not np.array_equal(feature,arrays[feature_key]) or not np.array_equal(prediction,arrays[prediction_key]):
                                raise ArithmeticError('paired timing repeat changed feature or prediction')
                        else:
                            arrays[feature_key]=feature;arrays[prediction_key]=prediction
                            for view in range(12):
                                for coordinate in range(4):
                                    rows.append({'regime':regime,'seed':seed,'arm':arm,'method':method,'time':TIMES[view%6],
                                        'stratum':stratum(TIMES[view%6]),'dt':DT if view<6 else DT/2,
                                        'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow','coordinate':coordinate%2,
                                        **{n:float(scored[n][view,coordinate]) for n in ('mse','zero_mse','nmse','bias2','centered_mse')}})
                            for view in range(6):
                                for coordinate in range(4):
                                    clocks.append({'regime':regime,'seed':seed,'arm':arm,'method':method,'time':TIMES[view],
                                        'family':'linear_filter' if coordinate<2 else 'nonlinear_coupled_flow','coordinate':coordinate%2,
                                        'mesh_nmse':float(scored['mesh_nmse'][view,coordinate])})
                        past=0.
                        if method in previous:
                            old_feature,old_prediction=previous[method]
                            past=max(float(abs(feature[[0,6]]-old_feature[[0,6]]).max()),float(abs(prediction[[0,6]]-old_prediction[[0,6]]).max()))
                            if past!=0.:raise ArithmeticError('future intervention changed past response')
                        previous[method]=(feature,prediction)
                        checks.append({'repetition':repetition,'seed':seed,'arm':arm,'regime':regime,'method':method,'paired_past_error':past})
                        head_seconds+=time.perf_counter()-started
                print(json.dumps({'repetition':repetition,'seed':seed,'arm':arm,'completed_both_methods_and_regimes':True}),flush=True)
    protected(guard);after=np.column_stack([guard.memory_read(memory_values,np.full(128,q)) for q in (-1.,1.)])
    if not np.array_equal(before,after):raise ArithmeticError('fresh inference changed protected memory reads')
    if any(sha(trained/n)!=s for n,s in seal['sha256'].items()):raise ArithmeticError('inference changed sealed parameters')
    cache_started=time.perf_counter();np.savez_compressed(output/'check_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'clock_rows':clocks,'calls':calls,'checks':checks,
        'actual_checkpoint_encoders':sum(len(r['calls']) for r in calls),'unique_checkpoint_encoders':40,
        'new_fits':0,'new_state_updates':0,'data_generation_seconds':data_seconds,'head_and_metrics_seconds':head_seconds,
        'cache_seconds':time.perf_counter()-cache_started,'cache_uncompressed_bytes':sum(a.nbytes for a in arrays.values()),
        'cache_compressed_bytes':(output/'check_arrays.npz').stat().st_size,'memory_guard':guard.receipt(),
        'memory_read_bitwise_unchanged':True,'parameter_seal_unchanged':True,
        'target_reference':{r:{k:v for k,v in c.items() if k not in ('raw','target','shared')} for r,c in cases.items()},
        'seconds':time.perf_counter()-began,'old_unknown_recomputed':False,'old_six_seed_gate':None})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained','memory-source'):parser.add_argument('--'+n,required=True,type=Path)
    a=parser.parse_args();run(a.output,a.trained,a.memory_source)
