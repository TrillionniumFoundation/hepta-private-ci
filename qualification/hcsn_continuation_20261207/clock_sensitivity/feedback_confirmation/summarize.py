"""Unchanged utility threshold, all models/views, and full realized new costs."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import ARMS
from response_alignment.summarize import mean,pointwise_ratio,describe
from study_v2 import sha,write


def run(output,trained):
    for folder in (output,trained):
        manifest=json.loads((folder/'MANIFEST.json').read_text())
        if any(sha(folder/n)!=s for n,s in manifest.items()):raise ValueError('changed original evidence')
    result=json.loads((output/'RESULTS.json').read_text());training=json.loads((trained/'RESULTS.json').read_text())
    costs,groups,strata={},{},[]
    for arm in ARMS:
        selected=[r for r in result['calls'] if r['arm']==arm];records=[r for r in training['records'] if r['arm']==arm]
        timings={method:[sum(c['seconds'] for r in selected if r['method']==method and r['repetition']==rep for c in r['calls'])
            for rep in (0,1)] for method in ('baseline','learned')}
        receipts=selected[0]['calls'][0]['receipts']
        costs[arm]={'inference_repeated_seconds':timings,'inference_total_seconds':{m:sum(t) for m,t in timings.items()},
            'learned_to_baseline_inference_ratio':sum(timings['learned'])/sum(timings['baseline']),
            'actual_fresh_checkpoint_encoders':sum(len(r['calls']) for r in selected),
            'training_encoding_seconds':sum(c['seconds'] for r in records for row in r['calls'] for c in row['calls']),
            'training_head_fit_seconds':sum(f['seconds'] for r in records for f in r['fits']),
            'training_derivative_seconds':sum(r['derivative_seconds'] for r in records),
            'training_encoders':sum(len(c['calls']) for r in records for c in r['calls']),
            'training_head_fits':sum(len(r['fits']) for r in records),'actual_state_updates':sum(r['accepted_updates'] for r in records),
            'state_parameter_freedoms':2,'head_coefficients':104,
            'online_fast_state_scalars_by_mesh':[r['state_scalars']*(1 if arm=='ordinary_linear' else 2) for r in receipts],
            'same_size_zero_tangent_workspace_executed':True}
    rows=[]
    for regime in ('normal','paired_extra_write'):
        for family in ('linear_filter','nonlinear_coupled_flow'):
            select=lambda arm,method:[r for r in result['rows'] if (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,method)]
            for arm in ARMS:
                baseline,learned=select(arm,'baseline'),select(arm,'learned')
                ratio=mean(learned,'nmse')/mean(baseline,'nmse');worst=pointwise_ratio(learned,baseline)
                individual=pointwise_ratio(learned,baseline,True)
                mesh=max(r['mesh_nmse'] for r in result['clock_rows'] if (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,'learned'))
                quality=ratio<=.9 and worst<=1.05 and mesh<=1e-4
                against={other:{'mean_ratio':mean(learned,'nmse')/mean(select(other,'learned'),'nmse'),
                    'maximum_pointwise_ratio':pointwise_ratio(learned,select(other,'learned')),
                    'cost_ratio':costs[arm]['inference_total_seconds']['learned']/costs[other]['inference_total_seconds']['learned']}
                    for other in ARMS if other!=arm}
                rows.append({'regime':regime,'family':family,'arm':arm,'baseline':describe(baseline),'learned':describe(learned),
                    'mean_ratio':ratio,'maximum_pointwise_ratio':worst,'maximum_individual_seed_ratio':individual,
                    'individual_seed_retention_pass':individual<=1.05,'maximum_mesh_nmse':mesh,'self_utility_gate':quality,
                    'own_inference_cost_ratio':costs[arm]['learned_to_baseline_inference_ratio'],'against_ordinary':against,
                    'hcsn_specific_gate':quality and all(v['mean_ratio']<=.9 and v['maximum_pointwise_ratio']<=1.05 and v['cost_ratio']<=1
                        for v in against.values()) if arm=='hcsn' else None})
                for layer in ('seen','interpolation','extrapolation'):
                    strata.append({'regime':regime,'family':family,'arm':arm,'stratum':layer,
                        'baseline':describe([r for r in baseline if r['stratum']==layer]),
                        'learned':describe([r for r in learned if r['stratum']==layer])})
    description={'scope':'one fresh population with paired event intervention, same two world equations; no new task family',
        'groups':rows,'strata':strata,'costs':costs,
        'hcsn_self_utility':all(r['self_utility_gate'] for r in rows if r['arm']=='hcsn'),
        'hcsn_specific_utility':all(r['hcsn_specific_gate'] for r in rows if r['arm']=='hcsn'),
        'new_learning_body_seconds':training['seconds'],'fresh_body_seconds':result['seconds'],
        'learning_cache_seconds':training['cache_seconds'],'fresh_cache_seconds':result['cache_seconds'],
        'fresh_target_generation_seconds':result['data_generation_seconds'],'fresh_head_metrics_seconds':result['head_and_metrics_seconds'],
        'earlier_method_selection_cost_is_additional':True,'prior_cost_records':['feedback_plane','response_credit','response_alignment',
            'null_response_fresh','null_response','readout_geometry','state_learning_training','dynamic_development'],
        'old_unknown_recomputed':False,'old_six_seed_gate':None,'confidence_interval':None}
    write(output/'DESCRIPTIVE.json',description)
    print(json.dumps({k:v for k,v in description.items() if k not in ('groups','strata')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained'):parser.add_argument('--'+n,required=True,type=Path)
    a=parser.parse_args();run(a.output,a.trained)
