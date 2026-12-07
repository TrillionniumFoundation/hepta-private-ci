"""Frozen descriptive gates for actual state learning; no missing old seed filled."""
import argparse
import json
from pathlib import Path

import numpy as np

from trace import ARMS,SEEDS,DT
from check_tasks import CHECK_TIMES,REGIMES
from readout_credit import MESH_LIMIT,observe
from study_v2 import sha,write


def verify(folder):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if any(sha(folder/k)!=v for k,v in manifest.items()):raise ValueError('changed original study artifact')


def summarize(output,trained):
    verify(output);verify(trained)
    result=json.loads((output/'RESULTS.json').read_text())
    learning=json.loads((trained/'RESULTS.json').read_text())
    heads=np.load(trained/'heads.npz',allow_pickle=False)
    arrays=np.load(output/'check_arrays.npz',allow_pickle=False)
    maximum_replay=0.;maximum_mse=0.
    for regime,_ in REGIMES:
        target=arrays[regime+'__target']
        for seed in SEEDS:
            for arm in ARMS:
                key=f'{seed}__{arm}'
                for profile in ('baseline','selected'):
                    prefix=f'{regime}__{key}__{profile}'
                    score=observe(arrays[prefix+'__features'],target,heads[key+'__'+profile+'_weights'],
                        heads[key+'__center'],heads[key+'__scale'],heads[key+'__output_scale'])
                    maximum_replay=max(maximum_replay,float(abs(score['prediction']-arrays[prefix+'__prediction']).max()))
                    for row in result['rows']:
                        if (row['regime'],row['model_seed'],row['arm'],row['profile'])!=(regime,seed,arm,profile):continue
                        view=CHECK_TIMES.index(row['query_time_seconds'])+(0 if row['dt']==DT else 3)
                        coord=row['coordinate']+(0 if row['family']=='linear_filter' else 2)
                        maximum_mse=max(maximum_mse,abs(score['mse'][view][coord]-row['mse']))
    if maximum_replay>1e-12 or maximum_mse>1e-12:raise ArithmeticError('saved learned/frozen outputs do not reproduce')
    keys=[(t,dt,k) for dt in (DT,DT/2) for t in CHECK_TIMES for k in range(2)]
    groups=[]
    for regime,_ in REGIMES:
        for family in ('linear_filter','nonlinear_coupled_flow'):
            comparison={};point={}
            for arm in ARMS:
                score={}
                for profile in ('baseline','selected'):
                    rows=[r for r in result['rows'] if (r['regime'],r['family'],r['arm'],r['profile'])==(regime,family,arm,profile)]
                    mse=np.asarray([np.mean([r['mse'] for r in rows if (r['query_time_seconds'],r['dt'],r['coordinate'])==key]) for key in keys])
                    zero=np.asarray([np.mean([r['zero_mse'] for r in rows if (r['query_time_seconds'],r['dt'],r['coordinate'])==key]) for key in keys])
                    point[(arm,profile)]=mse
                    clocks=[r['mesh_nmse'] for r in result['clock_rows'] if (r['regime'],r['family'],r['arm'],r['profile'])==(regime,family,arm,profile)]
                    score[profile]={'mean_nmse':float(np.mean(mse/zero)),'worst_seed_averaged_nmse':float(np.max(mse/zero)),
                        'worst_individual_seed_nmse':max(r['nmse'] for r in rows),'pointwise_mse':mse.tolist(),'maximum_mesh_nmse_all_seeds':max(clocks)}
                ratio=score['selected']['mean_nmse']/score['baseline']['mean_nmse']
                each=[]
                for r in result['rows']:
                    if (r['regime'],r['family'],r['arm'],r['profile'])!=(regime,family,arm,'selected'):continue
                    base=next(b for b in result['rows'] if (b['regime'],b['family'],b['arm'],b['profile'],b['model_seed'],b['query_time_seconds'],b['dt'],b['coordinate'])==
                        (regime,family,arm,'baseline',r['model_seed'],r['query_time_seconds'],r['dt'],r['coordinate']))
                    each.append(r['mse']/base['mse'])
                gates={'mean_nmse_reduced_at_least_10_percent':ratio<=.9,
                    'every_seed_averaged_view_mse_within_5_percent_baseline':bool(np.all(point[(arm,'selected')]<=1.05*point[(arm,'baseline')])),
                    'every_heldout_mesh_nmse_below_fixed_limit':score['selected']['maximum_mesh_nmse_all_seeds']<=MESH_LIMIT}
                comparison[arm]={'scores':score,'selected_to_frozen_mean_nmse_ratio':ratio,
                    'maximum_individual_seed_mse_regression_ratio':max(each),'diagnostic_gates':gates,
                    'state_learning_utility_demonstrated_in_this_group':all(gates.values())}
            ordinary=np.minimum(point[('tanh','selected')],point[('ordinary_linear','selected')])
            cross={a:comparison['hcsn']['scores']['selected']['mean_nmse']/comparison[a]['scores']['selected']['mean_nmse'] for a in ('tanh','ordinary_linear')}
            groups.append({'regime':regime,'family':family,'arms':comparison,
                'hcsn_to_learned_control_mean_nmse_ratios':cross,
                'hcsn_specific_incremental_utility':all(v<=.9 for v in cross.values()) and bool(np.all(point[('hcsn','selected')]<=1.05*ordinary))
                    and comparison['hcsn']['scores']['selected']['maximum_mesh_nmse_all_seeds']<=MESH_LIMIT})
    trajectories=[{'model_seed':r['model_seed'],'arm':r['arm'],'selected_theta':r['selected_theta'],
        'accepted_updates':r['accepted_updates'],'selected_iteration':r['selected_iteration'],
        'selected_feedback_parameter_changed':r['selected_feedback_parameter_changed'],'stop_reason':r['stop_reason'],
        'initial_training_loss':r['curve'][0]['training']['loss'],'last_training_loss':r['curve'][-1]['training']['loss'],
        'trials':len(r['trials']),'rejected_trials':sum(not t['accepted'] for t in r['trials']),
        'interval_projection_trials':sum(t['interval_projected'] for t in r['trials'])} for r in learning['records']]
    value={'scope':'one-dimensional recurrent learning DEV; original six-seed gate remains incomplete',
        'training_manifest_sha256':sha(trained/'MANIFEST.json'),'evaluation_manifest_sha256':sha(output/'MANIFEST.json'),
        'coordinate_order':keys,'groups':groups,'learning_trajectories':trajectories,
        'maximum_head_replay_error':maximum_replay,'maximum_saved_mse_error':maximum_mse,
        'state_learning_utility_all_four_groups':{a:all(g['arms'][a]['state_learning_utility_demonstrated_in_this_group'] for g in groups) for a in ARMS},
        'hcsn_specific_utility_all_four_groups':all(g['hcsn_specific_incremental_utility'] for g in groups),
        'actual_new_head_fits':learning['actual_new_head_fits'],'prior_diagnostic_head_fits':learning['prior_diagnostic_head_fits'],
        'actual_accepted_state_updates':learning['actual_accepted_state_updates'],
        'training_checkpoint_encoders':learning['actual_checkpoint_encoders'],
        'prior_diagnostic_checkpoint_encoders':learning['prior_diagnostic_checkpoint_encoders'],
        'evaluation_checkpoint_encoders':result['actual_checkpoint_encoders'],
        'memory_guard_after_actual_learning':learning['memory_guard'],
        'memory_read_bitwise_unchanged_after_actual_learning':learning['memory_read_bitwise_unchanged'],
        'scientific_qualification_claimed':False,'global_learning_stability_claimed':False}
    write(output/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('groups','coordinate_order')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--trained',required=True,type=Path)
    args=parser.parse_args();summarize(args.output,args.trained)
