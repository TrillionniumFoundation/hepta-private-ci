"""Predeclared descriptive DEV analysis; never fills the missing old confirmation."""
import argparse
import json
from pathlib import Path

import numpy as np

from prediction_head import predict
from task_family import FAMILIES,CHECK_TIMES,DT
from study_v2 import sha,write

CONTROLS=('tanh','ordinary_linear','hold_age')


def ratio(a,b):
    return float(a/b) if b else None


def summarize(folder):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if any(sha(folder/name)!=digest for name,digest in manifest.items()):
        raise ValueError('changed original dynamic DEV artifact')
    seal=json.loads((folder/'HEAD_SEAL.json').read_text())
    if any(sha(folder/name)!=digest for name,digest in seal['sha256'].items()):
        raise ValueError('changed source or heads after check-population seal')
    result=json.loads((folder/'RESULTS.json').read_text())
    fitted=json.loads((folder/'FIT.json').read_text())
    predictions=np.load(folder/'check_predictions.npz',allow_pickle=False)
    features=np.load(folder/'check_features.npz',allow_pickle=False)
    heads=np.load(folder/'heads.npz',allow_pickle=False)
    maximum_replay=0.
    for choice in fitted['choices']:
        seed,arm,family=choice['model_seed'],choice['arm'],choice['family']
        key=f'{seed if seed is not None else "shared"}__{arm}'
        prefix=f'{key}__{family}__'
        replay=predict(features[key],heads[prefix+'weights'][choice['stable_index']],heads[prefix+'center'],heads[prefix+'scale'])
        maximum_replay=max(maximum_replay,float(abs(replay-predictions[f'{key}__{family}']).max()))
    coordinate_keys=[(at,dt,k) for dt in (DT,DT/2) for at in CHECK_TIMES for k in range(2)]
    arms=sorted({r['arm'] for r in result['rows']})
    mse_error=0.
    for row in result['rows']:
        seed=row['model_seed'];key=f'{seed if seed is not None else "shared"}__{row["arm"]}__{row["family"]}'
        view=(0 if row['dt']==DT else 3)+CHECK_TIMES.index(row['query_time_seconds'])
        mse=float(np.mean((predictions[key][view,:,row['coordinate']]-predictions['target__'+row['family']][view,:,row['coordinate']])**2))
        mse_error=max(mse_error,abs(mse-row['mse']))
    if maximum_replay>1e-12 or mse_error>1e-12:
        raise ArithmeticError('frozen heads or saved per-view metrics do not reproduce')
    families=[]
    for family in FAMILIES:
        scores,clock,point={}, {}, {}
        for arm in arms:
            rows=[r for r in result['rows'] if r['arm']==arm and r['family']==family]
            point[arm]=np.asarray([np.mean([r['mse'] for r in rows if (r['query_time_seconds'],r['dt'],r['coordinate'])==key]) for key in coordinate_keys])
            zero=np.asarray([np.mean([r['zero_mse'] for r in rows if (r['query_time_seconds'],r['dt'],r['coordinate'])==key]) for key in coordinate_keys])
            scores[arm]={'mean_nmse':float(np.mean(point[arm]/zero)),
                'worst_seed_averaged_nmse':float(np.max(point[arm]/zero)),
                'worst_individual_seed_nmse':max(r['nmse'] for r in rows),'pointwise_mse':point[arm].tolist()}
            seeds=sorted({r['model_seed'] for r in rows},key=str)
            arrays=[predictions[f'{seed if seed is not None else "shared"}__{arm}__{family}'] for seed in seeds]
            clock[arm]=np.mean([np.mean((p[:3]-p[3:])**2,axis=1).reshape(-1) for p in arrays],axis=0)
            scores[arm]['pointwise_clock_mse']=clock[arm].tolist()
        best=np.min([point[a] for a in CONTROLS],axis=0)
        best_clock=np.min([clock[a] for a in CONTROLS],axis=0)
        relative={a:ratio(scores['hcsn']['mean_nmse'],scores[a]['mean_nmse']) for a in CONTROLS}
        individual=[]
        for row in result['rows']:
            if row['arm']!='hcsn' or row['family']!=family:continue
            common=(row['query_time_seconds'],row['dt'],row['coordinate'])
            options=[r['mse'] for r in result['rows'] if r['family']==family and r['arm'] in CONTROLS and
                r['model_seed'] in (row['model_seed'],None) and (r['query_time_seconds'],r['dt'],r['coordinate'])==common]
            individual.append(row['mse']/min(options))
        gates={'mean_nmse_at_least_10_percent_below_each_control':all(v is not None and v<=.9 for v in relative.values()),
            'all_seed_averaged_view_mse_within_5_percent_best_control':bool(np.all(point['hcsn']<=1.05*best)),
            'beats_zero_each_seed_averaged_view':scores['hcsn']['worst_seed_averaged_nmse']<1.,
            'each_time_coordinate_clock_no_worse_than_best_control':bool(np.all(clock['hcsn']<=best_clock))}
        families.append({'family':family,'all_arms':scores,'hcsn_mean_nmse_ratios':relative,
            'hcsn_max_individual_seed_mse_ratio_to_best_matched_control':float(max(individual)),
            'hcsn_max_seed_averaged_mse_ratio_to_best_control':float(np.max(point['hcsn']/best)),
            'hcsn_max_clock_mse_ratio_to_best_control':float(np.max(clock['hcsn']/np.maximum(best_clock,1e-300))),
            'diagnostic_gates':gates,'incremental_utility_demonstrated_under_declared_DEV_rules':all(gates.values())})
    costs={}
    for arm in arms:
        records=[r for r in result['encoder_costs'] if r['split']=='check' and r['arm']==arm]
        seeds={r['model_seed'] for r in records}
        per_seed=[sum(r['encoder_seconds']+r['shared_hold_seconds_not_duplicated'] for r in records if r['model_seed']==s) for s in seeds]
        costs[arm]={'mean_six_view_forward_seconds_including_shared_state_once':float(np.mean(per_seed)),
            'mean_setup_seconds':sum(r['setup_seconds'] for r in records)/len(seeds),
            'combined_state_float_scalars':sorted({r['combined_state_float_scalars'] for r in records}),
            'all_development_fit_seconds':sum(r['seconds'] for r in fitted['choices'] if r['arm']==arm)}
    value={'scope':'independent dynamic DEV only; no original confirmation filled or six-seed gate changed',
        'original_manifest_sha256':sha(folder/'MANIFEST.json'),'head_seal_sha256':sha(folder/'HEAD_SEAL.json'),
        'head_sealed_before_check':seal['check_population_not_yet_generated'],
        'maximum_frozen_head_replay_error':maximum_replay,'maximum_saved_mse_reconstruction_error':mse_error,
        'coordinate_order':coordinate_keys,'clock_order':[(t,k) for t in CHECK_TIMES for k in range(2)],
        'families':families,'costs':costs,
        'hcsn_forward_cost_ratios':{a:ratio(costs['hcsn']['mean_six_view_forward_seconds_including_shared_state_once'],costs[a]['mean_six_view_forward_seconds_including_shared_state_once']) for a in CONTROLS},
        'all_hidden_parameters_frozen':result['hidden_parameter_updates']==0,
        'actual_candidate_fits':result['head_candidates'],'actual_encoder_calls':result['encoder_calls'],
        'actual_prediction_publications':result['memory_guard']['actual_prediction_publications'],
        'protected_memory_read_bitwise_unchanged':fitted['memory_read_bitwise_equal_after_actual_learning'],
        'memory_guard':result['memory_guard'],'memory_rows':result['memory_rows'],
        'scientific_qualification_claimed':False,'learner_global_stability_claimed':False}
    write(folder/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('families','costs','memory_rows')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
    summarize(parser.parse_args().output)
