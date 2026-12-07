"""Descriptive available-shard results; never downgrade the six-seed gate."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np


def run(source, output, work, seeds):
    sys.path.insert(0,str(work/'qualification/hcsn_continuation_20261207/clock_sensitivity'))
    from study_v2 import ARMS, PROFILES, SEEDS, PRIMARY, STRONG_CONTROL, sha, write
    from robust_head import EVAL_CONDITIONS
    from summarize_v2 import mean_where
    if len(set(seeds))!=len(seeds) or not set(seeds)<set(SEEDS):
        raise ValueError('this description is only for a strict, nonduplicate subset; full qualification uses frozen summarize_v2')
    rows,encoders,clocks,paired,verified=[],[],[],[],[]
    for seed in seeds:
        check=json.loads((source/f'VERIFIED_{seed}.json').read_text())
        assert check['reconstructed_mse_count']==1512 and check['reconstruction_max_error']<=1e-14
        folder=source/f'seed_{seed}'
        assert sha(folder/'MANIFEST.json')==check['manifest_sha256']
        assert sha(folder/'EVALUATION.json')==check['evaluation_sha256']
        result=json.loads((folder/'EVALUATION.json').read_text())
        verified.append(check)
        rows.extend(result['rows'])
        encoders.extend(dict(model_seed=seed,**r) for r in result['encoder_rows'])
        clocks.extend(json.loads((source/f'CLOCK_{seed}.json').read_text())['rows'])
        paired.extend(dict(model_seed=seed,**r) for r in result['paired_cost_rows'])
    assert len({v['protocol_sha256'] for v in verified})==1
    assert len({v['global_seal_sha256'] for v in verified})==1
    for pop in ('880701','880703'):
        assert len({v['population_sha256'][pop] for v in verified})==1
    candidate=dict(arm='hcsn',profile=PRIMARY,head='stable')
    reference=dict(arm='hcsn',profile='legacy32',head='stable')
    task=mean_where(rows,'nmse',**candidate)/mean_where(rows,'nmse',**reference)
    conditions={c:mean_where(rows,'mse',**candidate,condition=c)/mean_where(rows,'mse',**reference,condition=c) for c in EVAL_CONDITIONS}
    feature=[mean_where(clocks,'feature_difference',**candidate,pair=i) for i in range(3)]
    variance=float(np.mean([r['prediction_variance']/r['target_variance'] for r in rows if all(r[k]==v for k,v in candidate.items())]))
    seed_costs={str(seed):mean_where(paired,'encoder_seconds',profile=PRIMARY,model_seed=seed)/mean_where(paired,'encoder_seconds',profile=STRONG_CONTROL,model_seed=seed) for seed in seeds}
    describe={'status':'INCOMPLETE_FROZEN_SIX_SEED_CONFIRMATION', 'all_gates_pass':None,
        'observed_seeds':seeds,'required_seeds':SEEDS,'missing_seeds':[s for s in SEEDS if s not in seeds],
        'observed_fraction':f'{len(seeds)}/{len(SEEDS)}','scientific_scope':'descriptive available original shards; not the preregistered six-seed test',
        'protocol_sha256':verified[0]['protocol_sha256'],'global_seal_sha256':verified[0]['global_seal_sha256'],
        'task_nmse_ratio':task,'condition_mse_ratios':conditions,
        'archived_id_mse_ratio':mean_where(rows,'mse',**candidate,condition='id')/mean_where(rows,'mse',arm='hcsn',profile='archived_legacy32',head='prior_ridge',condition='id'),
        'final_mesh_output_ratio':mean_where(clocks,'output_difference',**candidate,pair=2)/mean_where(clocks,'output_difference',**reference,pair=2),
        'feature_differences':feature,'feature_refinement_ratios':[feature[i+1]/feature[i] for i in range(2)],
        'prediction_variance_ratio':variance,
        'encoder_cost_ratio_to_double_step':mean_where(encoders,'encoder_seconds',arm='hcsn',profile=PRIMARY)/mean_where(encoders,'encoder_seconds',arm='hcsn',profile='legacy64_x2'),
        'paired_native_cost_ratio':mean_where(paired,'encoder_seconds',profile=PRIMARY)/mean_where(paired,'encoder_seconds',profile=STRONG_CONTROL),
        'paired_native_seed_cost_ratios':seed_costs,
        'six_seed_cost_interval':None,'six_seed_signflip_test':None,
        'finite_and_admitted':all(np.isfinite(r['mse']) for r in rows) and all(r['mass_error']<=(1e-4 if r['profile']=='legacy32' else 1e-10) and r['minimum_state']>=(-1e-7 if r['profile']=='legacy32' else -1e-12) for r in encoders),
        'reconstructed_mse_count':sum(v['reconstructed_mse_count'] for v in verified),
        'reconstruction_max_error':max(v['reconstruction_max_error'] for v in verified),
        'frozen_head_replay_max_error':max(v['frozen_head_replay_max_error'] for v in verified),
        'actual_encoder_calls':714*len(seeds),'new_encoder_calls':0,'new_fits':0,
        'hcsn_superiority_over_other_arms_claimed':False}
    all_arms=[]
    for arm in ARMS:
        for profile in PROFILES:
            for head in ('ordinary','stable'):
                key=dict(arm=arm,profile=profile,head=head)
                all_arms.append({**key,'mean_nmse':mean_where(rows,'nmse',**key),
                    'view_mse':[mean_where(rows,'mse',**key,condition=c) for c in EVAL_CONDITIONS],
                    'view_nmse':[mean_where(rows,'nmse',**key,condition=c) for c in EVAL_CONDITIONS],
                    'output_mesh_differences':[mean_where(clocks,'output_difference',**key,pair=i) for i in range(3)],
                    'feature_mesh_differences':[mean_where(clocks,'feature_difference',**key,pair=i) for i in range(3)],
                    'encoder_seconds':mean_where(encoders,'encoder_seconds',arm=arm,profile=profile)})
    output.mkdir(parents=True,exist_ok=False)
    write(output/'DESCRIPTIVE_PARTIAL.json',describe)
    write(output/'ALL_ARMS_PARTIAL.json',{'view_order':EVAL_CONDITIONS,'rows':all_arms})
    write(output/'MANIFEST.json',{'analysis_source_sha256':sha(Path(__file__)),
        'input_verification_sha256':{str(s):sha(source/f'VERIFIED_{s}.json') for s in seeds},
        'outputs':{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()}})
    print(json.dumps(describe),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('source','output','work'):
        parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--seeds',required=True,type=int,nargs='+')
    args=parser.parse_args()
    run(args.source,args.output,args.work,args.seeds)
