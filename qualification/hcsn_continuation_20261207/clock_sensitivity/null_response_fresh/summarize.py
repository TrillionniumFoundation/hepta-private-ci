"""Prespecified dual-response metrics and unchanged pointwise utility gates."""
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


def pointwise_ratio(a,b):
    keys=sorted({(r['time'],r['dt'],r['coordinate']) for r in a});ratios=[]
    for k in keys:
        select=lambda rows:[r for r in rows if (r['time'],r['dt'],r['coordinate'])==k]
        ratios.append(mean(select(a),'mse')/mean(select(b),'mse'))
    return max(ratios)


def describe(rows):
    return {'mean_nmse':mean(rows,'nmse'),
        'bias_nmse':float(np.mean([r['bias2']/r['zero_mse'] for r in rows])),
        'centered_nmse':float(np.mean([r['centered_mse']/r['zero_mse'] for r in rows])),
        'maximum_individual_seed_nmse':max(r['nmse'] for r in rows)}


def run(output):
    manifest=json.loads((output/'MANIFEST.json').read_text())
    if any(sha(output/n)!=s for n,s in manifest.items()):raise ValueError('changed original result')
    result=json.loads((output/'RESULTS.json').read_text());groups=[];strata=[];costs={}
    for arm in ARMS:
        calls=[r for r in result['calls'] if r['arm']==arm]
        totals=[sum(r['seconds'] for r in calls if r['call_index'] in pair) for pair in ((0,1),(2,3))]
        real=[sum(r['seconds'] for r in calls if r['call_index']==i) for i in (0,3)]
        costs[arm]={'candidate_repeated_totals_seconds':totals,'raw_repeated_totals_seconds':real,
            'all_executed_encoder_seconds':sum(r['seconds'] for r in calls),
            'dual_to_single_ratios':[a/b for a,b in zip(totals,real)],
            'online_fast_state_scalars':[2*r['state_scalars'] for r in calls[0]['receipts']],
            'same_size_tangent_workspace_executed':True,'shared_slow_floats':8,'shared_slow_booleans':2}
    for regime in ('normal','paired_extra_write'):
        for family in ('linear_filter','nonlinear_coupled_flow'):
            for prior in ('original','changed_metric'):
                select=lambda arm,variant:[r for r in result['rows'] if
                    (r['regime'],r['family'],r['prior'],r['arm'],r['variant'])==(regime,family,prior,arm,variant)]
                for arm in ARMS:
                    raw,response=select(arm,'raw'),select(arm,'response')
                    ratio=mean(response,'nmse')/mean(raw,'nmse');worst=pointwise_ratio(response,raw)
                    mesh=max(r['mesh_nmse'] for r in result['clock_rows'] if
                        (r['regime'],r['family'],r['prior'],r['arm'],r['variant'])==(regime,family,prior,arm,'response'))
                    against={other:{'mean_ratio':mean(response,'nmse')/mean(select(other,'response'),'nmse'),
                        'maximum_pointwise_ratio':pointwise_ratio(response,select(other,'response')),
                        'cost_ratio':sum(costs[arm]['candidate_repeated_totals_seconds'])/
                            sum(costs[other]['candidate_repeated_totals_seconds'])} for other in ARMS if other!=arm}
                    utility=ratio<=.9 and worst<=1.05 and mesh<=1e-4
                    groups.append({'regime':regime,'family':family,'prior':prior,'arm':arm,
                        'raw':describe(raw),'response':describe(response),'mean_response_to_raw_ratio':ratio,
                        'maximum_pointwise_response_to_raw_ratio':worst,'maximum_mesh_nmse':mesh,
                        'self_utility_gate':utility,'against_ordinary':against,
                        'hcsn_specific_gate':utility and all(r['mean_ratio']<=.9 and
                            r['maximum_pointwise_ratio']<=1.05 and r['cost_ratio']<=1. for r in against.values()) if arm=='hcsn' else None})
                    for layer in ('seen','interpolation','extrapolation'):
                        strata.append({'regime':regime,'family':family,'prior':prior,'arm':arm,'stratum':layer,
                            'raw':describe([r for r in raw if r['stratum']==layer]),
                            'response':describe([r for r in response if r['stratum']==layer])})
    value={'scope':'fresh mechanism DEV; same world equations, new instances and read times',
        'original_manifest_sha256':sha(output/'MANIFEST.json'),'groups':groups,'strata':strata,'costs':costs,
        'primary_hcsn_self_utility':all(r['self_utility_gate'] for r in groups if r['arm']=='hcsn' and r['prior']=='changed_metric'),
        'primary_hcsn_specific_utility':all(r['hcsn_specific_gate'] for r in groups if r['arm']=='hcsn' and r['prior']=='changed_metric'),
        'old_unknown_recomputed':False,'old_six_seed_gate':None,'confidence_interval':None,
        'maximum_identity_error':max(r['direct_identity_error'] for r in result['checks']),
        'maximum_paired_past_error':max(r['paired_past_error'] for r in result['checks'])}
    write(output/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('groups','strata')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
    run(parser.parse_args().output)
