"""Independent saved-evidence audit; no trainer, Actor, solver, world or RNG.

This checker implements Bellman substitution and score/action checks locally
instead of importing the producer's verifier or exact value helpers.
"""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,math,time
import numpy as np
ROOT=Path('/tmp/hepta196-autograd-design33-2a7-v1')
OUT=Path(__file__).resolve().parent
LEDGER=[]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(relative):
    path=ROOT/relative;raw=path.read_bytes()
    LEDGER.append({'path':relative,'bytes':len(raw),'sha256':sha(raw)})
    return raw
def j(relative):
    raw=read(relative)
    return json.loads(gzip.decompress(raw) if relative.endswith('.gz') else raw)
def z(relative):
    with np.load(io.BytesIO(read(relative)),allow_pickle=False) as data:
        return {name:data[name].copy() for name in data.files}
def word(x):
    if not math.isfinite(float(x)):raise ValueError('nonfinite stored word')
    return F(float(x))
def head(model):
    return [word(value) for row,bias in zip(model['network']['w2'],model['network']['b2']) for value in [*row,bias]]
def sqdist(first,second):return sum(((a-b)**2 for a,b in zip(first,second)),F(0))
def save(name,value):
    with (OUT/name).open('x') as handle:json.dump(value,handle,sort_keys=True,indent=2);handle.write('\n')
def main():
    began=time.monotonic()
    manifest=j('INPUT_MANIFEST.json');pins={row['path']:row for row in manifest['files']}
    result=j('output/verification/RESULT.json')
    frozen=j('output/train/CANDIDATE_FREEZE.json')
    bp_raw=read('output/train/CANDIDATE_FROZEN_PRIVATE.json.gz')
    assert sha(bp_raw)==frozen['sha256']=='5a4cdf9a5117e12dc6699fdd59f4d6e609d3aab3be7abadf30aca49ec4d0da50' and frozen['endpoint']==2048
    parent=j('inputs/train/parent.json.gz')
    reference=j('inputs/train/reference.json.gz')
    models={'reference':reference,'v2':j('inputs/eval/v2.json.gz'),'autograd':json.loads(gzip.decompress(bp_raw))}
    rep=z('inputs/train/representations.npz');groups=j('inputs/train/groups.json')
    order=j('inputs/eval/world_order.json')['inputs']
    assert len(order)==33 and len(groups)==8202
    group_of={}
    for gi,group in enumerate(groups):
        for index in group['members']:
            assert index not in group_of
            group_of[index]=gi
    assert set(group_of)==set(range(13452))
    norm_checks={};par=head(parent);ref=head(reference);refnorm=sqdist(ref,par)
    for name,model in models.items():
        theta=head(model);norm=sqdist(theta,par)
        assert all(model[k]==reference[k] for k in reference if k!='network')
        assert all(model['network'][k]==reference['network'][k] for k in ['w1','b1'])
        bdelta=[a-b for a,b in zip(theta[147:],ref[147:])]
        trust=max(abs(sum((word(h)*d for h,d in zip(row,bdelta)),F(0))) for row in rep['hidden49'])
        assert str(norm)==result['arm_checks'][name]['head_norm_squared_exact']
        assert str(trust)==result['arm_checks'][name]['trust_max_exact']
        assert (norm<=16 and trust<=1)==result['arm_checks'][name]['region_pass']
        assert (norm<=refnorm)==result['arm_checks'][name]['reference_distance_not_exceeded']
        norm_checks[name]={'head_norm_squared_exact':str(norm),'head_norm':math.sqrt(float(norm)),
            'trust_max_exact':str(trust),'radius4_and_trust1_pass':norm<=16 and trust<=1,
            'reference_distance_not_exceeded':norm<=refnorm}
    summaries={name:{law:{'negative_states':0,'positive_states':0,'roots':[]} for law in ['independent','learned']} for name in models}
    counters={'physical_states':0,'saved_action_checks':0,'actual_fixed_witness_comparisons':0,
              'direct_Bellman_substitutions':0,'exact_state_comparisons':0,'safe_action_advantage_checks':0}
    reconstructed=[set(range(6)) for _ in groups]
    for item in order:
        assert item['phase'] in ('old','train','validation')
        tag=item['phase']+'_'+format(item['index'],'02d')
        world=j('inputs/eval/worlds/'+tag+'.json.gz')
        prior=j('inputs/eval/reference_values/'+tag+'.json.gz')
        forward=z('output/verification/'+tag+'_forward.private.npz')
        values=j('output/verification/'+tag+'_values.private.json.gz')
        n=len(world['states']);offset=counters['physical_states'];masks=world['masks']
        assert np.array_equal(np.asarray(masks,bool),rep['masks'][offset:offset+n])
        for name in models:
            q=forward[name+'_q'];actions=forward[name+'_actions'];assert q.shape==(n,6) and np.isfinite(q).all()
            assert np.array_equal(forward[name+'_mass'].view(np.uint64),forward['reference_mass'].view(np.uint64))
            assert np.array_equal(forward[name+'_bank'].view(np.uint64),forward['reference_bank'].view(np.uint64))
            for i in range(n):
                legal=[a for a,b in enumerate(masks[i]) if b]
                action=max(legal,key=lambda a:float(q[i,a]))
                assert action==int(actions[i])
                group=groups[group_of[offset+i]]
                assert action in group['safe']
                w=group['witness']
                for u in legal:
                    if u not in group['safe']:
                        assert word(q[i,w])-word(q[i,u])>=(F(1,2**20) if u<w else F(0))
                        counters['actual_fixed_witness_comparisons']+=1
                counters['saved_action_checks']+=1
        safe=[{a for a,b in enumerate(mask) if b} for mask in masks]
        for lawname in ['independent','learned']:
            raw=world['raw_laws'][lawname]
            rewards=[[word(x) for x in row] for row in raw['terminal_rewards']]
            edges=[]
            for i,rows in enumerate(raw['edges']):
                out={}
                for a in [1,2,3]:
                    row=rows[a-1]
                    if masks[i][a]:
                        total=sum((word(x[0]) for x in row),F(0));assert total>0
                        out[a]=[(word(p)/total,ch,word(fee)) for p,ch,fee in row]
                        assert all(p>=0 and i<ch<n and world['states'][ch]['tick']==world['states'][i]['tick']+1 for p,ch,fee in out[a])
                    else:assert not row
                edges.append(out)
            def action_value(V,i,a):
                if a in (0,4,5):return rewards[i][a]
                return sum((p*(V[ch]-fee) for p,ch,fee in edges[i][a]),F(0))
            refV=list(map(F,values[lawname]['stored_reference']))
            assert refV==list(map(F,prior[lawname]['candidate_values']))
            assert refV==list(map(F,values[lawname]['reference']))
            for i in range(n):
                acceptable=set()
                for a,b in enumerate(masks[i]):
                    if b:
                        if action_value(refV,i,a)>=refV[i]:acceptable.add(a)
                        counters['safe_action_advantage_checks']+=1
                safe[i]&=acceptable
            for name in models:
                V=list(map(F,values[lawname][name]));assert len(V)==n
                actions=forward[name+'_actions']
                for i in range(n):
                    assert V[i]==action_value(V,i,int(actions[i]))
                    counters['direct_Bellman_substitutions']+=1
                delta=[x-y for x,y in zip(V,refV)];assert all(x>=0 for x in delta)
                summaries[name][lawname]['negative_states']+=sum(x<0 for x in delta)
                summaries[name][lawname]['positive_states']+=sum(x>0 for x in delta)
                summaries[name][lawname]['roots'].append(delta[world['root']])
                counters['exact_state_comparisons']+=n
        for i in range(n):reconstructed[group_of[offset+i]]&=safe[i]
        counters['physical_states']+=n
    assert reconstructed==[set(g['safe']) for g in groups]
    for name in models:
        for lawname in ['independent','learned']:
            entry=summaries[name][lawname];roots=entry.pop('roots')
            entry.update(mean_root_delta_exact=str(sum(roots,F(0))/33),minimum_root_delta_exact=str(min(roots)),
                         negative_roots=sum(x<0 for x in roots),positive_roots=sum(x>0 for x in roots))
            assert entry==result['summary'][name][lawname]
    assert counters['physical_states']==13452 and counters['saved_action_checks']==40356
    assert counters['direct_Bellman_substitutions']==80712 and counters['actual_fixed_witness_comparisons']==95664
    assert result['bp_gate_pass'] is False and result['gate_target']=='reference'
    assert read('output/verification/GATED_CHECKPOINT_PRIVATE.json.gz')==read('inputs/train/reference.json.gz')
    training_ledger=j('output/train/READ_LEDGER.json')
    assert len(training_ledger)==4 and all(row['role']=='train' for row in training_ledger)
    for row in LEDGER:
        if row['path'].startswith('inputs/'):
            pin=pins[row['path'][7:]]
            assert (row['sha256'],row['bytes'])==(pin['sha256'],pin['bytes'])
    audit={'schema':'independent-autograd196-saved-evidence-review-v1','status':'PASS','cost':counters,
        'norm_and_region':norm_checks,'recomputed_summaries':summaries,
        'raw_endpoint_sha256':frozen['sha256'],'result_sha256':sha((ROOT/'output/verification/RESULT.json').read_bytes()),
        'raw_BP_original_scores_and_values_pass':True,'raw_BP_minimum_norm_acceptance_failed':True,
        'rollback_reference_bytes_identical':True,'group_safe_intersections_reconstructed':True,
        'training_read_ledger_four_train_files':True,'read_ledger_is_not_OS_isolation':True,
        'new_actor_calls':0,'new_training_steps':0,'new_solver_calls':0,'new_worlds':0,'new_entropy':0,
        'wall_seconds':time.monotonic()-began,'checker_sha256':sha(Path(__file__).read_bytes())}
    save('READ_LEDGER.json',LEDGER);save('REVIEW.json',audit)
    print(json.dumps({'status':audit['status'],'cost':counters,'wall_seconds':audit['wall_seconds']}))

if __name__=='__main__':main()
