"""Retrospective independent rational review: no imports from the primary code."""
from fractions import Fraction as Q
from pathlib import Path
import gzip
import hashlib
import json
import struct
import time

HERE=Path(__file__).resolve().parent
PRIMARY=HERE.parents[1]/'wsp_q147_compiler_20261204'

def digest(b):return hashlib.sha256(b).hexdigest()
def decode(h):
    b=bytes.fromhex(h)
    assert len(b)%8==0
    return [Q(x) for x in struct.unpack('<'+str(len(b)//8)+'d',b)]
def flatten(m):
    n=m['network']
    return [v for r in n['w1']for v in r]+n['b1']+[v for r in n['w2']for v in r]+n['b2']
def band_saved(x):return Q(x['lo']),Q(x['hi'])

def terminal(row):
    s=decode(row['candidate_scores_f64_le_hex'])
    allowed=[a for a in (0,4,5) if row['legal'][a]]
    best=allowed[0]
    for a in allowed[1:]:
        if s[a]>s[best]:best=a
    return best

def qs(row,values):
    p=decode(row['verifier_endpoint_f64_le_hex'])
    answer={0:(Q(0),Q(0)),4:(1-2*p[1],1-2*p[0]),5:(2*p[0]-1,2*p[1]-1)}
    for a in (1,2,3):
        if not row['legal'][a]:continue
        edges=[e for e in row['branches']if e['action']==a]
        assert edges
        low=high=Q(0)
        for e in edges:
            pl,ph=decode(e['normalized_probability_f64_le_hex'])
            fee,=decode(e['fee_f64_le_hex'])
            assert 0<=pl<=ph<=1
            vl,vh=values[e['next_native_state_index']]
            vl-=fee;vh-=fee
            low += (pl if vl>=0 else ph)*vl
            high += (ph if vh>=0 else pl)*vh
        answer[a]=(low,high)
    return {a:v for a,v in answer.items()if row['legal'][a]}

def recurse(rows,restricted,policy=None):
    values=[None]*len(rows);actions=[None]*len(rows)
    for i in sorted(range(len(rows)),key=lambda i:rows[i]['state']['tick'],reverse=True):
        for e in rows[i]['branches']:
            child=e['next_native_state_index']
            assert 0<=child<len(rows) and rows[child]['state']['tick']>rows[i]['state']['tick']
        q=qs(rows[i],values)
        if policy is not None:
            chosen=policy[i]
            assert chosen in q
            values[i]=q[chosen]
        else:
            allowed=[a for a in sorted(q)if not restricted or a in (1,2,3)or a==terminal(rows[i])]
            chosen=allowed[0]
            for a in allowed[1:]:
                if q[a][0]>q[chosen][0]:chosen=a
            values[i]=(max(q[a][0]for a in allowed),max(q[a][1]for a in allowed))
        actions[i]=chosen
    return actions,values

def main():
    started=time.perf_counter()
    plan_bytes=(PRIMARY/'PLAN.json').read_bytes();plan=json.loads(plan_bytes)
    assert digest(plan_bytes)=='cd16cfc34e1cd1de74aaa0f25210911aca797d581bdeba7decd263b9c62eb419'
    captured={}
    for name,pin in plan['inputs'].items():
        raw=Path(pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and digest(raw)==pin['sha256']
        captured[name]=json.loads(raw)
    root=PRIMARY/'output'
    before=captured['belief_candidate'];candidate_bytes=(root/'CANDIDATE_APPROVED.json').read_bytes()
    assert digest(candidate_bytes)=='1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7'
    after=json.loads(candidate_bytes);targets=json.loads((root/'TARGETS.json').read_bytes())
    matrix=json.loads(gzip.decompress((root/'CONSTRAINTS.json.gz').read_bytes()))
    old=[Q(v)for a in range(3)for v in before['network']['w2'][a]+[before['network']['b2'][a]]]
    new=[Q(v)for a in range(3)for v in after['network']['w2'][a]+[after['network']['b2'][a]]]
    delta=[n-o for n,o in zip(new,old)];assert len(delta)==147
    assert sum(map(abs,delta),Q(0))<=128 and max(map(abs,delta))<=16
    reconstructed=[];worlds=[];total_states=0;minimum_slack=None;internal_bad=[]
    margin=Q(1,2**20)
    for wi,world in enumerate(captured['native_reader']['worlds']):
        rows=world['rows'];n=len(rows);assert n==(442 if wi==0 else 350)
        optimal,re= recurse(rows,True)
        _,un= recurse(rows,False)
        _,selected=recurse(rows,True,optimal)
        _,b49=recurse(rows,True,[r['candidate_action']for r in rows])
        saved=targets[wi];assert len(saved['states'])==n
        wid=('0000','0032')[wi]
        assert saved['public_sha256']==world['public_sha256']
        audit=captured['audit_'+wid]['rows'];assert len(audit)==n
        for i,(row,s,retained)in enumerate(zip(rows,saved['states'],audit)):
            assert row['native_state_index']==s['state']==retained['native_state_index']==i
            assert row['state_sha256']==s['state_sha256']==retained['state_sha256']
            assert row['state_key_hex']==retained['state_key_hex']
            assert terminal(row)==s['fixed_terminal'] and optimal[i]==s['target']
            assert re[i]==band_saved(s['restricted_optimal_envelope'])
            assert un[i]==band_saved(s['unrestricted_optimal_envelope'])
            assert selected[i]==band_saved(s['selected_policy_value'])
            assert b49[i]==band_saved(s['b49_policy_value'])
            h=decode(retained['hidden_f64_le_hex']);assert len(h)==49 and h[-1]==1
            fixed=terminal(row);score=decode(row['candidate_scores_f64_le_hex'])[fixed]
            cont=[a for a in (1,2,3)if row['legal'][a]];wanted=optimal[i]
            old_q={a:sum((h[j]*old[(a-1)*49+j]for j in range(49)),Q(0))for a in cont}
            opponents=([fixed]+[a for a in cont if a!=wanted])if wanted in cont else cont
            for opponent in opponents:
                coeff={}
                if opponent in cont:
                    coeff.update({(opponent-1)*49+j:h[j]for j in range(49)})
                if wanted in cont:
                    for j in range(49):
                        k=(wanted-1)*49+j;coeff[k]=coeff.get(k,Q(0))-h[j]
                base_wanted=old_q[wanted]if wanted in cont else score
                base_other=old_q[opponent]if opponent in cont else score
                rhs=base_wanted-base_other-margin
                irow=len(reconstructed)
                actual={int(k):Q(v)for k,v in matrix['rows'][irow].items()}
                assert {k:v for k,v in actual.items()if v}=={k:v for k,v in coeff.items()if v}
                assert Q(matrix['final_rhs'][irow])==rhs
                assert Q(matrix['internal_rhs'][irow])==rhs-margin
                assert matrix['descriptions'][irow]=={'world':wid,'state':i,'target':wanted,'competitor':opponent}
                value=sum((v*delta[k]for k,v in coeff.items()),Q(0))
                slack=rhs-value;assert slack>=0
                if minimum_slack is None or slack<minimum_slack:minimum_slack=slack
                if value>rhs-margin:internal_bad.append(irow)
                reconstructed.append((coeff,rhs))
        worlds.append({'world':wid,'states':n,'all_target_and_all_value_bands_equal':True,
            'root_restricted':[str(x)for x in re[0]],'root_unrestricted':[str(x)for x in un[0]],
            'root_selected':[str(x)for x in selected[0]],'root_b49':[str(x)for x in b49[0]],
            'selected_changes':sum(a!=r['candidate_action']for a,r in zip(optimal,rows))})
        total_states+=n
    assert total_states==792 and len(reconstructed)==matrix['action_count']==651
    assert len(matrix['rows'])==len(matrix['final_rhs'])==len(matrix['internal_rhs'])==651+2*147+1
    baseline=flatten(before);proposed=flatten(after)
    assert len(baseline)==len(proposed)==4324
    changed=[i for i,(a,b)in enumerate(zip(baseline,proposed))if struct.pack('<d',a)!=struct.pack('<d',b)]
    assert set(changed)<=set(range(4128,4272))|{4320,4321,4322}
    after['network']=before['network'];assert after==before
    result={'schema':'hepta.q147-independent-rational-review.v1','status':'verified',
        'primary_modules_imported':False,'new_optimizations':0,'new_native_executions':0,
        'primary_plan_sha256':digest(plan_bytes),'candidate_sha256':digest(candidate_bytes),
        'review_source_sha256':digest(Path(__file__).read_bytes()),'states':total_states,
        'action_constraints':len(reconstructed),'exact_final_violations':0,
        'exact_minimum_final_slack':str(minimum_slack),'internal_violation_indices':internal_bad,
        'delta_l1_exact':str(sum(map(abs,delta),Q(0))),'delta_linf_exact':str(max(map(abs,delta))),
        'changed_q_words':changed,'protected_network_words':4177,'worlds':worlds,
        'seconds':time.perf_counter()-started,
        'limits':'finite retained normalized-law graph and affine constraints; native owner remains separately required'}
    with (HERE/'RESULT.json').open('x')as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__':main()
