"""Matched readout budgets for ordinary Hold, decay, and fast-state plus Hold."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from verify_trace import assets
from decompose_memory import metrics
from directional_head import predict
from gated_trace import features as trace_features, scenarios
from readout_budget import fit, gap_probe
from robust_head import CONDITIONS
from study_v2 import ARMS, encode, one_thread, sha, write


def run(output,training,components,heads_path):
    one_thread()
    output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter()
    training_seal=json.loads((training/'SEAL.json').read_text())
    assert all(sha(training/name)==digest for name,digest in training_seal['sha256'].items())
    component_manifest=json.loads((components/'MANIFEST.json').read_text())
    assert sha(components/'counterfactual_features.npz')==component_manifest['counterfactual_features.npz']
    arrays=np.load(training/'fit_arrays.npz',allow_pickle=False)
    retained=np.load(components/'counterfactual_features.npz',allow_pickle=False)
    old_heads=np.load(heads_path,allow_pickle=False)
    params,tables,manifest=assets(860201)
    target={s:np.asarray([arrays[f'{s}__{c}__y'] for c in CONDITIONS]) for s in ('train','validation')}
    inputs={s:[arrays[f'{s}__{c}__x'].astype(float) for c in CONDITIONS] for s in ('train','validation')}
    dt=(.025,.025,.025,.025,.0125,.00625)
    slow={mode:{s:np.asarray([trace_features(x,h,mode)[0] for x,h in zip(inputs[s],dt)])
                for s in inputs} for mode in ('hold','decay')}
    write(output/'START.json',{'scope':'exposed-data development; no original qualification changes',
        'model_seed':860201,'train_population':880001,'train_count':256,'validation_population':880003,'validation_count':128,
        'arms':ARMS,'readout_budget_each':32,'readout_families':['hold','decay']+[f'{arm}_plus_hold' for arm in ARMS],
        'gap_probe_budget_per_arm':32,'gap_probe_fits_per_gap':8,'gap_probe_is_deployable_single_decoder':False,
        'slow_state_semantics':'ordinary persistent state; observed markers write; query only reads',
        'confirmation_accessed':False,'source_sha256':{p.name:sha(p) for p in (Path(__file__),Path(__file__).with_name('gated_trace.py'),Path(__file__).with_name('readout_budget.py'))},
        'training_seal_sha256':sha(training/'SEAL.json'),'component_manifest_sha256':sha(components/'MANIFEST.json')})
    chosen,head_arrays,fit_records={},{},[]
    for family in ['hold','decay']+[f'{arm}_plus_hold' for arm in ARMS]:
        if family in ('hold','decay'):
            feature=slow[family]
        else:
            arm=family.removesuffix('_plus_hold')
            feature={s:np.concatenate((arrays[f'half_euler_native__{arm}__{s}'],slow['hold'][s]),axis=-1) for s in inputs}
        result=fit(feature['train'],target['train'],feature['validation'],target['validation'])
        selected=result['stable_index']
        chosen[family]=(result['weights'][selected],result['center'],result['scale'])
        for name in ('weights','center','scale','validation_predictions'):
            head_arrays[f'{family}__{name}']=result.pop(name)
        fit_records.append({'family':family,**result})
    np.savez_compressed(output/'heads.npz',**head_arrays)
    write(output/'FIT.json',{'families':fit_records,'head_fits':32*len(chosen),'new_state_parameter_updates':0})
    # The development decoder choices are sealed before transformed-case scoring.
    write(output/'HEAD_SEAL.json',{p.name:sha(p) for p in (output/'START.json',output/'FIT.json',output/'heads.npz')})
    cases=scenarios(inputs['validation'][0])
    rows,predictions,costs=[],{},[]
    calls=0
    for condition,(x,y) in cases.items():
        slow_case={mode:trace_features(x,.025,mode)[0] for mode in ('hold','decay')}
        for family in ('hold','decay'):
            value=predict(slow_case[family],*chosen[family])
            rows.append({'family':family,'condition':condition,**metrics(value,*np.split(y,2))})
            predictions[f'{family}__{condition}']=value
        for arm in ARMS:
            if condition.startswith('gap_'):
                feature=retained[f'{arm}__gap{condition.split("_")[1]}']
            else:
                feature,cost=encode('half_euler_native',arm,.025,params,x,tables,manifest)
                calls+=1
                costs.append({'purpose':'read_write_cases','condition':condition,**cost})
            prefix=f'half_euler_native__{arm}__'
            fixed=predict(feature,old_heads[prefix+'stable'],old_heads[prefix+'center'],old_heads[prefix+'scale'])
            fused=predict(np.concatenate((feature,slow_case['hold']),axis=-1),*chosen[f'{arm}_plus_hold'])
            for family,value in ((f'{arm}_fixed',fixed),(f'{arm}_plus_hold',fused)):
                rows.append({'family':family,'condition':condition,**metrics(value,*np.split(y,2))})
                predictions[f'{family}__{condition}']=value
    probes,probe_arrays=[],{}
    for arm in ARMS:
        for gap in (0,10,20,40):
            if gap==0:
                ft=arrays[f'half_euler_native__{arm}__train'][0]
            else:
                original=inputs['train'][0]
                x=np.concatenate((original[:,:30],np.zeros((len(original),gap,5)),original[:,30:]),axis=1)
                ft,cost=encode('half_euler_native',arm,.025,params,x,tables,manifest)
                calls+=1
                costs.append({'purpose':'gap_readout_probe','gap':gap,**cost})
            fv=retained[f'{arm}__gap{gap}']
            result=gap_probe(ft,target['train'][0],fv,cases[f'gap_{gap}'][1])
            selected=result['selected_index']
            selected_weight=result['weights'][selected]
            value=result['predictions'][selected]
            for name in ('center','scale','weights','predictions'):
                probe_arrays[f'{arm}__gap{gap}__{name}']=result[name]
            probes.append({'arm':arm,'gap_seconds':gap*.025,
                'selected_index':selected,'selected_lambda':result['records'][selected]['lambda'],
                'all_eight_records':result['records'],'head_fits':8,
                'raw_feature_weight_norm':float(np.linalg.norm(selected_weight[:-1]/result['scale'])),
                'deployable_single_decoder':False,**metrics(value,*np.split(cases[f'gap_{gap}'][1],2))})
        print(json.dumps({'arm':arm,'completed_gap_probes':len(probes),'new_encoder_calls':calls}),flush=True)
    np.savez_compressed(output/'predictions.npz',**predictions)
    np.savez_compressed(output/'gap_probe_heads.npz',**probe_arrays)
    write(output/'RESULTS.json',{'read_write':rows,'gap_probes':probes,'encoder_costs':costs,
        'new_encoder_calls':calls,'new_head_fits':32*len(chosen)+32*len(ARMS),
        'new_state_parameter_updates':0,'seconds':time.perf_counter()-began,
        'ordinary_hold_state_makes_no_claim_of_biological_advantage':True,
        'fresh_confirmation_accessed':False,'scientific_qualification_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','training','components','heads'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    run(args.output,args.training,args.components,args.heads)
