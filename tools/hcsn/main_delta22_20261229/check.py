"""Restore the original qualification, then compare all witnessed policies to frozen grid scores."""
import sys,json
from pathlib import Path
import numpy as np
from ..main_delta13_20261229.check import identity,read
from ..main_delta11_20261229.check import check
from ..main_delta16_20261229.check import inventory
from ..main_delta21_20261229.check import HEAD as BASE,DOC as PRIOR

HEAD="8062c188d558b116635b6491d886f3ea558ce719"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta22_20261229"
COND="experiments/multimodal_output_portfolio/conditional_ndu_control_20261229"
REPLAY="experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229"
ACTOR="experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1"

def run(root,qual,cmp,replay):
    revision=read(DOC/'SOURCES.json')
    n=inventory(root,revision,BASE,HEAD,1,5)
    check({v['filename']:v['sha'] for v in revision['changes']}==
          read(PRIOR/'VERIFIED.json')['pending_at_this_revision'],'recovered object list')
    pins=read(DOC/'INPUTS.json')
    check(len(pins)==27 and all(identity(root/k)==v for k,v in pins.items()),'remote input')
    job=read(DOC/'PROCESS.json')
    check(job['source']==identity(DOC/'INPUTS.json') and job['report_sha']==identity(DOC/'REPLAY.json')
          and job['exit']==0,'job binding')
    lock=root/COND/'SOURCE_FREEZE.json'
    src=read(lock)['scientific_sources']
    check(len(src)==19 and all(identity(root/k)==v for k,v in src.items()),'complete original freeze')
    pro=read(root/COND/'PRE_RUN_PROTOCOL.json')
    for name,h in pro['actor_artifacts'].items():
        check(identity(root/ACTOR/name)==h,name)
    a=read(qual)
    check(a['all_passed'] and a['training_steps']==0 and a['source_freeze_sha256']==identity(lock)
          and len(a['contexts'])==60 and len(a['scalar_cases'])==84,'original entry')
    r=read(replay)
    check(r['all_passed'] and r['replayed_policies']==296 and r['actor_parameters_updated']==r['training_steps']==0
          and r['source_sha256']==pro['replay_sources'] and r['upstream_sha256']==pro['replay_upstream'],'actual replay')
    check([p['count'] for p in r['policies']]==[148,148] and r['raw_actor_gate_outcomes']==[False]*4,'raw outcomes')
    replay_inputs={Path(k).name:v for k,v in pro['actor_artifacts'].items()}
    check(len(r['input_sha256'])==7 and all(replay_inputs[k]==v for k,v in r['input_sha256'].items()),'actors')
    d=read(cmp/'COMPARISON.json')
    seal=read(cmp/'CONTINUOUS_SEAL.json')
    check(d['replay_sha256']==seal['replay_sha256']==identity(replay) and d['qualification_sha256']==identity(qual)
          and d['source_freeze_sha256']==identity(lock) and not seal['old_integer_oracle_values_opened']
          and seal['continuous_sha256']==identity(cmp/'CONTINUOUS_SOLUTIONS.npz'),'order receipts')
    check(d['training_steps']==d['fresh_dp_oracle_calls']==0 and d['execution_complete'] and
          len(d['seeds'])==4 and len(d['cold'])==61,'counts')
    for k in ('conditional_target_passed','diagnostic_identities_passed','train_value_replay_passed','grid_bounds_passed'):
        check(d[k],k)
    rows=[i for s in d['seeds'] for i in s['diagnosis']]
    check(len(rows)==244 and all(-2e-11<=i['conditional_regret']<=i['gap']+2e-11 and
         abs(sum(i['face_components'].values())-i['gap'])<1e-10 for i in rows),'identities')
    with np.load(cmp/'GRID_SCORES.npz',allow_pickle=False) as v,np.load(
        root/ACTOR/'results/assess/SCORED_POLICIES.npz',allow_pickle=False) as old:
        regret=old['oracle_value'][None,:,:,None]-v['value']
        check(regret.shape==(4,37,2,4) and np.array_equal(regret,v['regret']) and
               regret.min()>=-3.e-11 and (regret-v['gap']).max()<=3.e-11,'regret bounds')
        mean=regret[:,:36].mean(axis=(0,1))
        check(np.max(abs(mean-d['observed_development_regret_mean']))<1e-13,'development')
        baseline=old['integer_regret'][:,:36].mean(axis=(0,1))
        known=regret[:,36].mean(axis=0)
    return dict(commit=HEAD,changes=5,bytes=n,sources=19,original=a['summary'],replayed=296,
        replay_output_error=max(t['max_output_error'] for t in r['policies']),
        raw_gates=r['raw_actor_gate_outcomes'],directions=sum(t['directions'] for t in r['autograd']),
        decompositions=len(rows),grid_cells=regret.size,old_raw_refined=baseline.tolist(),
        development=mean.tolist(),regression=known.tolist(),slsqp=d['slsqp_target_passed'],training_steps=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
