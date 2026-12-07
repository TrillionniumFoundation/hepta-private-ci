"""Separate equivalent coordinates, changed priors and observed distribution shifts."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import ARMS,SEEDS
from paired_tasks import TIMES,REGIMES,DT
from head_geometry import METHODS,scores
from study_v2 import sha,write


def verify(folder):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if any(sha(folder/n)!=s for n,s in manifest.items()):raise ValueError('changed original artifact')


def aggregate(rows):
    return {'mean_nmse':float(np.mean([r['nmse'] for r in rows])),
        'bias_nmse':float(np.mean([r['bias2']/r['zero_mse'] for r in rows])),
        'centered_nmse':float(np.mean([r['centered_mse']/r['zero_mse'] for r in rows])),
        'raw_mse_bias_fraction':float(sum(r['bias2'] for r in rows)/sum(r['mse'] for r in rows)),
        'maximum_individual_seed_nmse':max(r['nmse'] for r in rows)}


def summarize(output,trained):
    verify(output);verify(trained)
    result=json.loads((output/'RESULTS.json').read_text())
    training=json.loads((trained/'RESULTS.json').read_text())
    heads=np.load(trained/'heads.npz',allow_pickle=False);arrays=np.load(output/'check_arrays.npz',allow_pickle=False)
    maximum=0.;mse_error=0.
    lookup={(r['regime'],r['model_seed'],r['arm'],r['method'],r['time'],r['dt'],r['family'],r['coordinate']):r for r in result['rows']}
    for regime in REGIMES:
        for seed in SEEDS:
            for arm in ARMS:
                key=f'{seed}__{arm}'
                for method in METHODS:
                    score=scores(arrays[regime+'__'+key+'__features'],arrays[regime+'__target'],heads[key+'__'+method+'_weights'],
                        heads[key+'__center'],heads[key+'__scale'],heads[key+'__output_scale'],heads[key+'__transform'])
                    maximum=max(maximum,float(abs(score['prediction']-arrays[f'{regime}__{key}__{method}__prediction']).max()))
                    for view in range(12):
                        for c in range(4):
                            row=lookup[(regime,seed,arm,method,TIMES[view%6],DT if view<6 else DT/2,
                                'linear_filter' if c<2 else 'nonlinear_coupled_flow',c%2)]
                            mse_error=max(mse_error,abs(row['mse']-score['mse'][view,c]))
    if maximum>1e-12 or mse_error>1e-12:raise ArithmeticError('saved geometry predictions do not reproduce')
    strata=[];groups=[];keys=[(t,dt,c) for dt in (DT,DT/2) for t in TIMES for c in range(2)]
    for regime in REGIMES:
        for family in ('linear_filter','nonlinear_coupled_flow'):
            comparison={};point={}
            for arm in ARMS:
                methods={}
                for method in METHODS:
                    rows=[r for r in result['rows'] if (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,method)]
                    methods[method]=aggregate(rows)
                    point[(arm,method)]=np.asarray([np.mean([r['mse'] for r in rows if (r['time'],r['dt'],r['coordinate'])==k]) for k in keys])
                    methods[method]['pointwise_mse']=point[(arm,method)].tolist()
                    clock=[r['mesh_nmse'] for r in result['clock_rows'] if (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,method)]
                    methods[method]['maximum_mesh_nmse']=max(clock)
                    for stratum in ('seen','interpolation','extrapolation'):
                        local=[r for r in rows if r['stratum']==stratum]
                        leverage=[r for r in result['leverage_rows'] if (r['regime'],r['arm'],r['stratum'])==(regime,arm,stratum)]
                        train_leverage=np.mean([r['train_leverage_mean'] for r in training['rows'] if r['arm']==arm and r['method']=='original'])
                        strata.append({'regime':regime,'family':family,'arm':arm,'method':method,'stratum':stratum,
                            **aggregate(local),'mean_train_only_leverage':float(np.mean([r['mean'] for r in leverage])),
                            'leverage_relative_to_train_mean':float(np.mean([r['mean'] for r in leverage])/train_leverage),
                            'maximum_leverage':max(r['maximum'] for r in leverage)})
                ratio=methods['changed_metric']['mean_nmse']/methods['original']['mean_nmse']
                individual=[]
                for r in result['rows']:
                    if (r['regime'],r['family'],r['arm'],r['method'])!=(regime,family,arm,'changed_metric'):continue
                    original=lookup[(regime,r['model_seed'],arm,'original',r['time'],r['dt'],family,r['coordinate'])]
                    individual.append(r['mse']/original['mse'])
                gates={'mean_nmse_reduced_at_least_10_percent':ratio<=.9,
                    'every_seed_averaged_view_retained_within_5_percent':bool(np.all(point[(arm,'changed_metric')]<=1.05*point[(arm,'original')])),
                    'every_individual_mesh_nmse_within_fixed_limit':methods['changed_metric']['maximum_mesh_nmse']<=1e-4}
                comparison[arm]={'methods':methods,'changed_to_original_mean_nmse_ratio':ratio,
                    'maximum_individual_seed_regression_ratio':max(individual),'gates':gates,'useful_changed_metric':all(gates.values())}
            ordinary=np.min([point[(a,m)] for a in ('tanh','ordinary_linear') for m in METHODS],axis=0)
            best_mean=min(comparison[a]['methods'][m]['mean_nmse'] for a in ('tanh','ordinary_linear') for m in METHODS)
            cross= comparison['hcsn']['methods']['changed_metric']['mean_nmse']/best_mean
            groups.append({'regime':regime,'family':family,'arms':comparison,'hcsn_to_best_ordinary_mean_nmse_ratio':cross,
                'hcsn_specific_utility':cross<=.9 and bool(np.all(point[('hcsn','changed_metric')]<=1.05*ordinary))
                    and comparison['hcsn']['methods']['changed_metric']['maximum_mesh_nmse']<=1e-4})
    value={'scope':'fixed TRAIN geometry and paired/time-shift DEV; no state learning or old gate completion',
        'training_manifest_sha256':sha(trained/'MANIFEST.json'),'check_manifest_sha256':sha(output/'MANIFEST.json'),
        'maximum_head_replay_error':maximum,'maximum_mse_reconstruction_error':mse_error,
        'maximum_transport_equivalence_error':max(r['transport_equivalence_max_abs'] for r in result['paired_checks']),
        'actual_paired_pre_event_checks':sum(r['paired_past_check_performed'] for r in result['paired_checks']),
        'maximum_pre_event_intervention_error':max(r['pre_event_feature_and_prediction_max_abs'] for r in result['paired_checks']),
        'groups':groups,'strata':strata,'coordinate_order':keys,'actual_new_head_fits':12,'new_checkpoint_encoders':12,
        'state_parameter_updates':0,'no_method_selection':True,'scientific_qualification_claimed':False,
        'changed_metric_utility_all_groups':{a:all(g['arms'][a]['useful_changed_metric'] for g in groups) for a in ARMS},
        'hcsn_specific_utility_all_groups':all(g['hcsn_specific_utility'] for g in groups)}
    write(output/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('groups','strata','coordinate_order')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--trained',required=True,type=Path)
    args=parser.parse_args();summarize(args.output,args.trained)
