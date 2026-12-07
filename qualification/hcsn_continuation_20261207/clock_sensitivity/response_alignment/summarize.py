"""All pointwise and cost gates for aligned heads, without validation selection."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import ARMS
from study_v2 import sha,write


def mean(rows,name):
    return float(np.mean([r[name] for r in rows]))


def pointwise_ratio(a,b,individual=False):
    names=('time','dt','coordinate','seed') if individual else ('time','dt','coordinate')
    key=lambda r:tuple(r[n] for n in names)
    return max(mean([r for r in a if key(r)==k],'mse')/mean([r for r in b if key(r)==k],'mse')
        for k in sorted({key(r) for r in a}))


def describe(rows):
    return {'mean_nmse':mean(rows,'nmse'),'bias_nmse':float(np.mean([r['bias2']/r['zero_mse'] for r in rows])),
        'centered_nmse':float(np.mean([r['centered_mse']/r['zero_mse'] for r in rows])),
        'maximum_individual_seed_nmse':max(r['nmse'] for r in rows)}


def run(output,trained):
    for folder in (output,trained):
        manifest=json.loads((folder/'MANIFEST.json').read_text())
        if any(sha(folder/n)!=s for n,s in manifest.items()):raise ValueError('changed original artifacts')
    result=json.loads((output/'RESULTS.json').read_text());training=json.loads((trained/'RESULTS.json').read_text())
    groups,strata,costs=[],[],{}
    for arm in ARMS:
        calls=[r for r in result['calls'] if r['arm']==arm]
        totals=[sum(r['seconds'] for r in calls if r['repetition']==i) for i in (0,1)]
        train=[r for r in training['calls'] if r['arm']==arm]
        receipts=calls[0]['calls'][0]['receipts'];state_key='fast_state_scalars' if arm=='ordinary_linear' else 'state_scalars'
        costs[arm]={'fresh_repeated_totals_seconds':totals,'all_fresh_encoding_seconds':sum(totals),
            'new_training_encoding_seconds':sum(r['seconds'] for r in train),
            'actual_new_training_encoders':sum(len(r['calls']) for r in train),
            'training_reused_real_batches':sum(int(r['cached_real_reused']) for r in train),
            'fit_seconds':sum(r['fit_seconds'] for r in training['records'] if r['arm']==arm),
            'online_fast_state_scalars':[r[state_key]*(1 if arm=='ordinary_linear' else 2) for r in receipts],
            'same_size_tangent_workspace_executed':True}
    for regime in ('normal','paired_extra_write'):
        for family in ('linear_filter','nonlinear_coupled_flow'):
            select=lambda arm,method:[r for r in result['rows'] if
                (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,method)]
            for arm in ARMS:
                baseline,aligned=select(arm,'baseline'),select(arm,'aligned')
                ratio=mean(aligned,'nmse')/mean(baseline,'nmse');worst=pointwise_ratio(aligned,baseline)
                mesh=max(r['mesh_nmse'] for r in result['clock_rows'] if
                    (r['regime'],r['family'],r['arm'],r['method'])==(regime,family,arm,'aligned'))
                against={other:{'mean_ratio':mean(aligned,'nmse')/mean(select(other,'aligned'),'nmse'),
                    'maximum_pointwise_ratio':pointwise_ratio(aligned,select(other,'aligned')),
                    'cost_ratio':costs[arm]['all_fresh_encoding_seconds']/costs[other]['all_fresh_encoding_seconds']}
                    for other in ARMS if other!=arm}
                utility=ratio<=.9 and worst<=1.05 and mesh<=1e-4
                groups.append({'regime':regime,'family':family,'arm':arm,'baseline':describe(baseline),'aligned':describe(aligned),
                    'mean_ratio':ratio,'maximum_pointwise_ratio':worst,
                    'maximum_individual_seed_ratio':pointwise_ratio(aligned,baseline,True),'maximum_mesh_nmse':mesh,
                    'self_utility_gate':utility,'against_ordinary':against,
                    'hcsn_specific_gate':utility and all(r['mean_ratio']<=.9 and r['maximum_pointwise_ratio']<=1.05 and
                        r['cost_ratio']<=1 for r in against.values()) if arm=='hcsn' else None})
                for layer in ('seen','interpolation','extrapolation'):
                    strata.append({'regime':regime,'family':family,'arm':arm,'stratum':layer,
                        'baseline':describe([r for r in baseline if r['stratum']==layer]),
                        'aligned':describe([r for r in aligned if r['stratum']==layer])})
    value={'scope':'fresh readout objective alignment only; theta fixed','groups':groups,'strata':strata,'costs':costs,
        'hcsn_self_utility':all(r['self_utility_gate'] for r in groups if r['arm']=='hcsn'),
        'hcsn_specific_utility':all(r['hcsn_specific_gate'] for r in groups if r['arm']=='hcsn'),
        'old_unknown_recomputed':False,'old_six_seed_gate':None,'confidence_interval':None}
    write(output/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('groups','strata')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);parser.add_argument('--trained',required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained)
