"""Descriptive causal-response accounting on previously observed data only."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'));sys.path.insert(0,str(HERE/'readout_geometry'))
from trace import ARMS
from paired_tasks import REGIMES
from study_v2 import sha,write


def aggregate(rows):
    return {'mean_nmse':float(np.mean([r['nmse'] for r in rows])),
        'bias_nmse':float(np.mean([r['bias2']/r['zero_mse'] for r in rows])),
        'centered_nmse':float(np.mean([r['centered_mse']/r['zero_mse'] for r in rows])),
        'raw_mse_bias_fraction':float(sum(r['bias2'] for r in rows)/sum(r['mse'] for r in rows)),
        'reference_nmse':float(np.mean([r['reference_mse']/r['zero_mse'] for r in rows])),
        'raw_error_reference_cross_normalized':float(np.mean([r['raw_error_reference_cross']/r['zero_mse'] for r in rows])),
        'maximum_individual_seed_nmse':max(r['nmse'] for r in rows)}


def summarize(output):
    manifest=json.loads((output/'MANIFEST.json').read_text())
    if any(sha(output/n)!=s for n,s in manifest.items()):raise ValueError('changed original null-response artifact')
    result=json.loads((output/'RESULTS.json').read_text());strata=[];groups=[]
    for regime in REGIMES:
        for family in ('linear_filter','nonlinear_coupled_flow'):
            for arm in ARMS:
                for head in ('original','changed_metric'):
                    metrics={}
                    for variant in ('raw','subtract_zero_fast','subtract_zero_payload'):
                        rows=[r for r in result['rows'] if (r['regime'],r['family'],r['arm'],r['head'],r['variant'])==(regime,family,arm,head,variant)]
                        metrics[variant]=aggregate(rows)
                        clocks=[r['mesh_nmse'] for r in result['clock_rows'] if (r['regime'],r['family'],r['arm'],r['head'],r['variant'])==(regime,family,arm,head,variant)]
                        metrics[variant]['maximum_mesh_nmse']=max(clocks)
                        for layer in ('seen','interpolation','extrapolation'):
                            local=[r for r in rows if r['stratum']==layer]
                            strata.append({'regime':regime,'family':family,'arm':arm,'head':head,'variant':variant,'stratum':layer,**aggregate(local)})
                    groups.append({'regime':regime,'family':family,'arm':arm,'head':head,'variants':metrics,
                        'zero_payload_to_raw_mean_nmse_ratio':metrics['subtract_zero_payload']['mean_nmse']/metrics['raw']['mean_nmse'],
                        'zero_fast_to_raw_mean_nmse_ratio':metrics['subtract_zero_fast']['mean_nmse']/metrics['raw']['mean_nmse']})
    costs={}
    for arm in ARMS:
        empty=[r for r in result['encoders'] if r['arm']==arm and r['reference']=='zero_fast']
        matched=[r for r in result['encoders'] if r['arm']==arm and r['reference']=='zero_payload']
        costs[arm]={'new_zero_fast_batch1_seconds':sum(r['seconds'] for r in empty),
            'new_zero_payload_batch128_seconds':sum(r['seconds'] for r in matched),
            'reused_real_batch128_seconds':sum(r['reused_real_encoder_seconds'] for r in matched),
            'real_plus_matched_seconds':sum(r['matched_two_trajectory_seconds'] for r in matched),
            'matched_to_reused_real_time_ratio':sum(r['matched_two_trajectory_seconds'] for r in matched)/sum(r['reused_real_encoder_seconds'] for r in matched),
            'paired_fast_states_per_independent_trajectory':matched[0]['paired_fast_scalars_per_independent_trajectory'],
            'shared_slow_float_scalars':8,'shared_slow_boolean_scalars':2,
            'timing_scope':'actual archived calls from separate stages; no paired-performance confidence interval',
            'empty_reference_sharing_scope':'one shared batch-1 trajectory per synchronized model seed; per independent online trajectory still two fast states'}
    value={'scope':'already exposed geometry data, causal zero-fit diagnostic only',
        'original_manifest_sha256':sha(output/'MANIFEST.json'),'groups':groups,'strata':strata,'costs':costs,
        'maximum_direct_identity_error':max(v for r in result['identities'] for v in r['direct_difference_errors'].values()),
        'maximum_causal_decomposition_error':max(r['decomposition_error'] for r in result['identities']),
        'reference_head_and_identity_seconds':sum(r['reference_head_and_identity_seconds'] for r in result['identities']),
        'new_encoders':18,'reused_real_encoders':12,'new_head_fits':0,'new_parameter_updates':0,
        'fresh_population_used':False,'mean_error_used_to_generate_correction':False,
        'original_unknown_confirmation_recomputed':False,'scientific_qualification_claimed':False}
    write(output/'DESCRIPTIVE.json',value)
    print(json.dumps({k:v for k,v in value.items() if k not in ('groups','strata')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
    summarize(parser.parse_args().output)
