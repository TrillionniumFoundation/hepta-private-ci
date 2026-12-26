"""Read-only functional/size qualification on the 32 original TRAIN publics.

No new public sample, anchor selection, optimizer, checkpoint modification,
selection, test, or independent-law input. Graphs and encodings are rebuilt
from their original identities to establish the new interface and costs.
"""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable]='1'
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time
import baseline_certificate as certificate
import safety_envelope as envelope

HERE=Path(__file__).resolve().parent
AUDIT=HERE.parent
sys.path[:0]=[str(AUDIT/'head147_v3'),str(AUDIT/'head147_v3/source')]
import context
import worlds


def identity(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    signal.alarm(60)
    start=time.process_time();wall=time.monotonic()
    input_paths={'publics':AUDIT/'ls159_run_v1/TRAIN_PUBLICS.json',
        'model':AUDIT/'head147_v3_prepared/MODEL.private.json.gz'}
    inputs={key:identity(path) for key,path in input_paths.items()}
    assert inputs['model']=={'bytes':161922,'sha256':'5eb60cd9e3199b635e73f720cd9aa96d68ff0f1dec38460e14904f98aaca76e5'}
    old_protocol=json.loads((AUDIT/'ls159_run_v1/PROTOCOL.json').read_text())
    publics=json.loads(input_paths['publics'].read_text())
    assert len(publics)==old_protocol['train_worlds']==32
    assert all('/train/' in p['id'] for p in publics)
    model=json.loads(gzip.decompress(input_paths['model'].read_bytes()))
    assert 'nominal_raw' not in model and 'nominal' not in model
    ctx,actor,law,enumerate_states=context.load_model_context(model)
    counts=Counter();prepared=[];pmfs=[]
    for public in publics:
        old=worlds.prepare(ctx,actor,law,enumerate_states,public,model,F(1),counts,teacher=False)
        world={'keys':old['augmented']['keys'],'edges':old['augmented']['edges'],
            'masks':old['law']['masks'],'posterior':old['posterior'],
            'baseline':bytes(old['e6'][i] for i,_ in old['augmented']['keys']),
            'hidden':old['hidden'],'scores':old['base_scores']}
        certificate.validate_world(world)
        pmf=certificate.distribution(world,world['baseline'])
        reference=worlds.evaluate(old,world['baseline'])
        assert reference['payoff']==pmf['payoff'] and reference['calls']==pmf['calls']
        prepared.append(world);pmfs.append(pmf)
    weights=[F(1,len(prepared))]*len(prepared)
    pooled=certificate.pool(pmfs,weights);eta=certificate.eta_optimizer(pooled['payoff'])
    baselines=[certificate.baseline_values(world,eta) for world in prepared]
    identity_certificate=certificate.certify(prepared,[w['baseline'] for w in prepared],baselines,weights,True)
    assert identity_certificate['safe'] and identity_certificate['actual_J_gain']==0
    groups=envelope.classes(prepared,baselines)
    rows=envelope.safety_rows(groups)
    opportunities=envelope.action_opportunities(groups,baselines,[p['occupancy'] for p in pmfs],weights)
    positive=[o for o in opportunities if o['baseline_occupancy_gain']>0]
    records={
        'schema':'hepta-safe-envelope-original32-train-functional-v1','inputs':inputs,
        'baseline_metrics':certificate.metrics(pooled,eta),'pooled_eta':eta,
        'physical_states':sum(len(w['hidden']) for w in prepared),
        'augmented_states':sum(len(w['keys']) for w in prepared),
        'classes':len(groups),'alias_classes':sum(len(g['nodes'])>1 for g in groups),
        'classes_with_safe_alternatives':sum(len(g['safe'])>1 for g in groups),
        'safe_alternative_counts_by_action':dict(Counter(o['action'] for o in opportunities)),
        'positive_baseline_occupancy_alternatives_by_action':dict(Counter(o['action'] for o in positive)),
        'positive_baseline_occupancy_classes':len({o['group'] for o in positive}),
        'positive_baseline_occupancy_root_alternatives':sum(any(prepared[wi]['keys'][n][0]==0 for wi,n in groups[o['group']]['nodes']) for o in positive),
        'safety_constraint_rows':len(rows),'dense_matrix_bytes_at_147_columns':len(rows)*147*8,
        'all_safety_constraints_feasible_at_zero':all(r['b']<=0 for r in rows),
        'zero_gap_safety_constraints':sum(r['baseline_gap']==0 for r in rows),
        'positive_occupancy_unsafe_rows':sum(any(pmfs[wi]['occupancy'][n]>0 for wi,n in groups[r['group']]['nodes']) for r in rows),
        'original_PMF_crosschecks':32,'identity_certificate_exact':True,
        'source_identities':{name:identity(HERE/name) for name in (
            'baseline_certificate.py','safety_envelope.py','qualify_existing_train_population.py')},
        'inherited_sources':{str(Path(module.__file__).relative_to(AUDIT)):identity(Path(module.__file__)) for module in (context,worlds)},
        'counts':dict(counts),'new_random_worlds':0,'new_model_candidates':0,'optimizer_calls':0,
        'selection_or_test_read':False,'nominal_law_loaded':False,
        'anchor_chosen':False,'quality_improvement_claimed':False,
        'limits':{'CPU':[45,46],'AS':1073741824,'wall_alarm':60,'threads':1},
        'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall,
        'peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'scope':'same original TRAIN publics; functional and representation census, not a new fit or policy result'}
    with (HERE/'ORIGINAL32_TRAIN_FUNCTIONAL_QUALIFICATION.json').open('x') as stream:
        json.dump(records,stream,ensure_ascii=False,indent=2,default=str);stream.write('\n')
    signal.alarm(0)
    print(json.dumps({k:v for k,v in records.items() if k not in ('source_identities','inherited_sources')},default=str))


if __name__=='__main__':
    main()
