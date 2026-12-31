"""One existing TRAIN fixture; zero optimizer, model edits, or new worlds."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
import baseline_certificate as certificate
import safety_envelope as envelope

HERE=Path(__file__).resolve().parent
AUDIT=HERE.parent
PIN={'bytes':250305,'sha256':'47da84d74aa9297f910170787ccc6254ed4f90d53db8cd4612677cafdd9f2bd6'}


def identity(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def load_fixture():
    path=AUDIT/'ls159_run_v1/FIRST_TRAIN_WORLD.private.json.gz'
    assert identity(path)==PIN
    record=json.loads(gzip.decompress(path.read_bytes()))
    keys=[(i,F(fee)) for i,fee in record['augmented_keys']]
    index={key:n for n,key in enumerate(keys)}
    physical_edges=[[None if row is None else [(F(p),j,F(fee)) for p,j,fee in row]
        for row in state] for state in record['edges']]
    rows=[]
    for physical,fee in keys:
        rows.append([None if row is None else [(p,index[(child,fee+cost)],cost) for p,child,cost in row]
                     for row in physical_edges[physical]])
    baseline=bytes.fromhex(record['e6'])
    hidden=[None]*len(record['states'])
    for n,(physical,_) in enumerate(keys):
        value=np.asarray(record['phi'][n][:49],dtype=np.float64)
        if hidden[physical] is None:
            hidden[physical]=value
        else:
            assert envelope.words(hidden[physical])==envelope.words(value)
    scores=[]
    for output in record['out']:
        posterior=float(1/(1+np.exp(-np.clip(output[3],-700,700))))
        scores.append([0.,*output[:3],1-2*posterior,2*posterior-1])
    world={'keys':keys,'edges':rows,'masks':record['masks'],
           'posterior':list(map(F,record['posterior'])),
           'baseline':bytes(baseline[i] for i,_ in keys),'hidden':hidden,'scores':scores}
    return world,record,physical_edges


def main():
    start=time.process_time()
    world,record,physical_edges=load_fixture()
    certificate.validate_world(world)
    old=certificate.distribution(world,world['baseline'])
    eta=certificate.eta_optimizer(old['payoff'])
    values=certificate.baseline_values(world,eta)
    result=certificate.certify([world],[world['baseline']],[values],require_all_states=True)
    assert result['support_gain']==result['actual_J_gain']==0 and result['safe']
    sys.path.insert(0,str(AUDIT/'head147_v3/source'))
    import risk_graph as original
    original_law={'n':len(record['states']),'edges':physical_edges,'masks':record['masks']}
    original_aug={'keys':world['keys'],'index':{key:n for n,key in enumerate(world['keys'])}}
    crosscheck=original.policy_pmf(original_law,world['posterior'],original_aug,world['baseline'],Counter())
    assert crosscheck['payoff']==old['payoff'] and crosscheck['calls']==old['calls']
    groups=envelope.classes([world],[values])
    rows=envelope.safety_rows(groups)
    opportunities=envelope.action_opportunities(groups,[values],[old['occupancy']],[F(1)])
    # No best anchor is selected and no constraint optimization is run.
    report={'schema':'hepta-safe-envelope-existing-train-functional-v1',
        'world':PIN,'physical_states':len(record['states']),'augmented_states':len(world['keys']),
        'baseline_metrics':result['baseline'],'pooled_eta':eta,
        'representation_classes':len(groups),'alias_classes':sum(len(g['nodes'])>1 for g in groups),
        'classes_with_safe_alternatives':sum(len(g['safe'])>1 for g in groups),
        'safe_alternative_action_counts':dict(Counter(o['action'] for o in opportunities)),
        'positive_baseline_occupancy_safe_alternative_action_counts':dict(Counter(
            o['action'] for o in opportunities if o['baseline_occupancy_gain']>0)),
        'safety_constraint_rows':len(rows),'zero_affine_edit_all_safety_rows_feasible':all(r['b']<=0 for r in rows),
        'first_argmax_baseline_classes_verified':True,'all_class_safe_sets_contain_baseline':True,
        'baseline_identity_certificate':result,'original_PMF_crosscheck_exact':True,
        'sources':{name:identity(HERE/name) for name in ('baseline_certificate.py','safety_envelope.py','qualify_existing_train.py')},
        'original_PMF_source':identity(AUDIT/'head147_v3/source/risk_graph.py'),
        'new_worlds':0,'new_model_candidates':0,'Actor_calls':0,'fit_calls':0,'optimizer_calls':0,
        'selection_or_test_read':False,'scope':'one already frozen TRAIN fixture; not a capability or quality experiment',
        'CPU_seconds':time.process_time()-start}
    output=HERE/'EXISTING_TRAIN_FUNCTIONAL_QUALIFICATION.json'
    with output.open('x') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2,default=str)
        stream.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('sources','baseline_identity_certificate')},default=str))


if __name__=='__main__':
    main()
