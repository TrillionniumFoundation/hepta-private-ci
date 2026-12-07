"""Exposed-training observability and exact scalar-credit diagnostic before learning."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import time

import numpy as np

from trace import ARMS,SEEDS,TIMES,HERE,encode
from readout_credit import fit_credit,normalization,local_observability
from verify_trace import assets
from study_v2 import check_protocol,one_thread,sha,write


def run(output,previous):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    manifest=json.loads((previous/'MANIFEST.json').read_text())
    required=('training_features.npz','input_populations.npz')
    if any(sha(previous/name)!=manifest[name] for name in required):
        raise ValueError('changed original dynamic inputs or training features')
    saved=np.load(previous/'training_features.npz',allow_pickle=False)
    raw=np.load(previous/'input_populations.npz',allow_pickle=False)['train'][:64]
    shared=saved['shared__hold_age__train'][:,:64,24:]
    target=np.concatenate((saved['target__train__linear_filter'][:,:64],
        saved['target__train__nonlinear_coupled_flow'][:,:64]),axis=-1)
    folder=Path(__file__).resolve().parent
    sources=[folder/name for name in ('trace.py','readout_credit.py','diagnose.py','OBSERVABILITY_PROTOCOL.md')]
    sources += [HERE/'state_development/recurrent_trace.py',HERE/'state_development/memory_probe.py']
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in sources},
        'previous_manifest_sha256':sha(previous/'MANIFEST.json'),
        'input_sha256':{name:manifest[name] for name in required},'population':900101,
        'indices':list(range(64)),'fresh_population_accessed':False,'selection_performed':False,
        'hidden_seeds':SEEDS,'arms':ARMS,'theta':1.,'difference_epsilon':1e-4})
    rows,arrays=[],{'target':target,'shared':shared,'raw':raw}
    for seed in SEEDS:
        params,tables,table_manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}'
            current=encode(arm,params,raw,TIMES,tables,table_manifest)
            replay=float(abs(current['features']-saved[f'{key}__train'][:,:64,:24]).max())
            if replay>2e-14:raise ArithmeticError('checkpoint trace changed prior frozen features')
            feature=np.concatenate((current['features'],shared),axis=-1)
            tangent=np.concatenate((current['feature_tangent'],np.zeros_like(shared)),axis=-1)
            center,scale,output_scale=normalization(feature,target)
            fitted=fit_credit(feature,tangent,target,center,scale,output_scale)
            side=[];side_features=[];side_receipts=[]
            for theta in (1.-1e-4,1.+1e-4):
                result=encode(arm,params,raw,TIMES,tables,table_manifest,theta=theta,dtheta=0.)
                value=np.concatenate((result['features'],shared),axis=-1)
                side.append(fit_credit(value,np.zeros_like(value),target,center,scale,output_scale)['loss'])
                side_features.append(result.pop('features'));result.pop('feature_tangent')
                side_receipts.append(result)
            numeric_feature=(side_features[1]-side_features[0])/(2e-4)
            feature_error=float(abs(numeric_feature-current['feature_tangent']).max())
            feature_relative=feature_error/max(float(abs(current['feature_tangent']).max()),1e-12)
            numeric_credit=(side[1]-side[0])/(2e-4)
            credit_error=abs(numeric_credit-fitted['gradient'])
            credit_relative=credit_error/max(abs(numeric_credit),abs(fitted['gradient']),1e-10)
            if feature_relative>2e-5 or not (credit_error<=1e-7 or credit_relative<=2e-4):
                raise ArithmeticError('declared scalar derivative validation failed')
            diagnostic=local_observability(feature,tangent,target,fitted['weights'],center,scale,output_scale)
            for name,value in (('features',feature),('tangent',tangent),('center',center),('scale',scale),
                ('output_scale',output_scale),('weights',fitted['weights'])):
                arrays[key+'__'+name]=value
            current.pop('features');current.pop('feature_tangent')
            fitted.pop('weights');fitted.pop('prediction')
            rows.append({'model_seed':seed,'arm':arm,'initial':fitted,'local_observability':diagnostic,
                'frozen_feature_replay_error':replay,'feature_derivative_absolute_error':feature_error,
                'feature_derivative_relative_error':feature_relative,'profiled_credit_numeric':numeric_credit,
                'profiled_credit_absolute_error':credit_error,'profiled_credit_relative_error':credit_relative,
                'forward':current,'difference_forwards':side_receipts,'same_fixed_head_fits':3})
            print(json.dumps({'seed':seed,'arm':arm,'loss':fitted['loss'],'gradient':fitted['gradient'],
                'novel_eligibility_fraction':diagnostic['novel_eligibility_norm_fraction'],
                'credit_relative_error':credit_relative}),flush=True)
    np.savez_compressed(output/'initial_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'single_ridge':1e-4,'single_mesh_penalty':10.,
        'head_fits':18,'right_hand_sides':72,'checkpoint_encoders':18,'times':TIMES,
        'fresh_population_accessed':False,'state_parameter_updates':0,'seconds':time.perf_counter()-started,
        'all_derivative_checks_passed':True,'global_expressivity_proof_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--previous',required=True,type=Path)
    args=parser.parse_args();run(args.output,args.previous)
