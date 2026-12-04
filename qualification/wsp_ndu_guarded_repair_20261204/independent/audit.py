"""Independent rational vertex-polytope DP and fixed candidate readback."""
from collections import defaultdict
from fractions import Fraction as Q
from functools import lru_cache
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
import sys
import time
import traceback

S=1<<32
ZERO=(Q(0),Q(0))


def sha(raw):return hashlib.sha256(raw).hexdigest()


def decode(raw):
    assert len(raw)==8
    word=int.from_bytes(raw,'little');exponent=(word>>52)&2047;mantissa=word&((1<<52)-1)
    assert exponent!=2047
    if exponent:mantissa+=1<<52;power=exponent-1075
    else:power=-1074
    mantissa*=(-1 if word>>63 else 1)
    return Q(mantissa*(1<<power)) if power>=0 else Q(mantissa,1<<-power)


def number(x):return decode(struct.pack('<d',x))


def words(text):
    raw=bytes.fromhex(text);assert len(raw)%8==0
    return tuple(decode(raw[i:i+8]) for i in range(0,len(raw),8))


def probability(text):
    lo,hi=words(text);assert lo<=hi
    lo=max(Q(0),lo);hi=min(Q(1),hi);assert lo<=hi
    return lo,hi


def fee_q32(value):
    assert 0<=value<=1
    scaled=value*S
    quotient,remainder=divmod(scaled.numerator,scaled.denominator)
    if remainder*2>scaled.denominator or remainder*2==scaled.denominator and quotient%2:
        quotient+=1
    return quotient


def subtract(a,b):return a[0]-b[1],a[1]-b[0]


def intersection(a,b):
    out=max(a[0],b[0]),min(a[1],b[1]);assert out[0]<=out[1]
    return out


def affine(p,b,s):
    x,y=b+s*p[0],b+s*p[1]
    return min(x,y),max(x,y)


@lru_cache(None)
def vertices(masses):
    n=len(masses);assert n in (1,2,3)
    assert all(0<=a<=b<=1 for a,b in masses)
    assert sum(a for a,_ in masses)<=1<=sum(b for _,b in masses)
    result=set()
    for free in range(n):
        fixed=[i for i in range(n) if i!=free]
        for side in product((0,1),repeat=len(fixed)):
            point=[Q(0)]*n
            for i,k in zip(fixed,side,strict=True):point[i]=masses[i][k]
            point[free]=1-sum(point)
            if masses[free][0]<=point[free]<=masses[free][1]:
                assert sum(point)==1 and all(masses[i][0]<=point[i]<=masses[i][1] for i in range(n))
                result.add(tuple(point))
    assert result
    return tuple(sorted(result))


def expectation(masses,values):
    assert len(masses)==len(values) and all(a<=b for a,b in values)
    points=vertices(tuple(masses))
    lower=min(sum((p*x[0] for p,x in zip(point,values,strict=True)),Q(0)) for point in points)
    upper=max(sum((p*x[1] for p,x in zip(point,values,strict=True)),Q(0)) for point in points)
    return lower,upper


def coefficients(action,cost):
    if action==0:return Q(max(-S,-cost),S),Q(0)
    low=Q(-1);high=Q(max(-S,S-cost),S)
    if action==4:return high,low-high
    assert action==5
    return low,high-low


def band(value):return Q(value['lo']),Q(value['hi'])


def signs(values):
    return {'total':len(values),'nonnegative':sum(lo>=0 for lo,hi in values),
            'strict_positive':sum(lo>0 for lo,hi in values),
            'strict_negative':sum(hi<0 for lo,hi in values),
            'exact_zero':sum(v==ZERO for v in values),
            'indeterminate':sum(lo<0<=hi for lo,hi in values),
            'all_nonnegative':all(lo>=0 for lo,hi in values)}


def controls():
    assert expectation([(Q(0),Q(1)),(Q(0),Q(1))],[(Q(-2),Q(-2)),(Q(4),Q(4))])==(Q(-2),Q(4))
    assert expectation([(Q(1,4),Q(1,2)),(Q(1,2),Q(3,4))],[ZERO,(Q(2),Q(2))])==(Q(1),Q(3,2))
    assert expectation([(Q(1,10),Q(4,10)),(Q(1,10),Q(7,10)),(Q(2,10),Q(8,10))],[(Q(3),Q(3))]*3)==(Q(3),Q(3))
    try:vertices(((Q(3,4),Q(1)),(Q(3,4),Q(1))))
    except AssertionError:pass
    else:raise AssertionError('invalid probability simplex admitted')
    assert fee_q32(Q(1,2*S))==0 and fee_q32(Q(3,2*S))==2
    assert intersection((Q(-1),Q(2)),(Q(0),Q(1)))==(Q(0),Q(1))
    assert affine((Q(1,3),Q(2,3)),Q(0),Q(0))==ZERO
    assert coefficients(0,0)==(Q(0),Q(0))
    assert coefficients(5,2*S)==(Q(-1),Q(0))
    assert coefficients(4,S)==(Q(0),Q(-1))
    assert signs([(Q(0),Q(1))])['indeterminate']==0
    return {'passed':True,'positive_checks':10,'negative_checks':1,'polytope_method':'full_vertex_enumeration'}


class Graph:
    def __init__(self,world,responses):
        self.world=world;self.rows=responses['original']['worlds'][world]['rows'];self.n=len(self.rows)
        assert self.n==(442 if world==0 else 350)
        self.actions={};self.public=responses['original']['worlds'][world]['public_sha256']
        for label in ('original','belief_only','q_only','combined'):
            given=responses[label]['worlds'][world]
            assert given['public_sha256']==self.public and len(given['rows'])==self.n
            choices=[]
            for i,(row,reference) in enumerate(zip(given['rows'],self.rows,strict=True)):
                assert row['native_state_index']==i
                for key in ('state','state_key_hex','state_sha256','legal','branches','verifier_endpoint_f64_le_hex','baseline_action','baseline_scores_f64_le_hex'):
                    assert row[key]==reference[key]
                assert sha(bytes.fromhex(row['state_key_hex']))==row['state_sha256']
                assert json.loads(bytes.fromhex(row['state_key_hex']))==row['state']
                for who in ('baseline','candidate'):
                    score=words(row[who+'_scores_f64_le_hex'])
                    chosen=min((a for a in range(6) if row['legal'][a]),key=lambda a:(-score[a],a))
                    assert chosen==row[who+'_action']
                choices.append(row['candidate_action'])
            self.actions[label]=choices
        self.endpoints=[probability(r['verifier_endpoint_f64_le_hex']) for r in self.rows]
        self.edges=[];self.branch_count=0
        for i,row in enumerate(self.rows):
            grouped=defaultdict(list)
            for b in row['branches']:
                action=b['action'];j=b['next_native_state_index']
                assert action in (1,2,3) and row['legal'][action] and 0<=j<self.n
                assert self.rows[j]['state']['tick']>row['state']['tick']
                fee,=words(b['fee_f64_le_hex']);cost=fee_q32(fee)
                # Bind the represented native subtraction rather than decimal spelling.
                difference=float(number(self.rows[j]['state']['charges'])-number(row['state']['charges']))
                assert struct.pack('<d',difference).hex()==b['fee_f64_le_hex']
                grouped[action].append((j,fee,cost,probability(b['normalized_probability_f64_le_hex'])))
                self.branch_count+=1
            for action in (1,2,3):
                assert bool(grouped[action])==row['legal'][action]
                if grouped[action]:vertices(tuple(e[3] for e in grouped[action]))
            self.edges.append(dict(grouped))
        self.order=sorted(range(self.n),key=lambda i:(self.rows[i]['state']['tick'],i),reverse=True)
        assert self.rows[0]['state']['tick']==0 and max(r['state']['tick'] for r in self.rows)<=6
        # A topological forward propagation yields the complete closure once.
        self.costs=[{0} for _ in self.rows]
        for i in reversed(self.order):
            for branches in self.edges[i].values():
                for j,_,fee,_ in branches:
                    self.costs[j].update(c+fee for c in self.costs[i])
        self.domain=tuple((i,c) for i in range(self.n) for c in sorted(self.costs[i]))
        assert len(self.domain)==(3010 if world==0 else 2209)
        assert max(c for _,c in self.domain)<=6*S

    def terminal(self,i,a,c):return affine(self.endpoints[i],*coefficients(a,c))

    def evaluate_action(self,i,a,c,table,linear):
        if not linear and c>=2*S:return Q(-1),Q(-1)
        if a in (0,4,5):return self.terminal(i,a,0 if linear else c)
        branches=self.edges[i][a]
        children=[]
        for j,fee,qfee,_ in branches:
            value=table[j] if linear else table[j,c+qfee]
            children.append((value[0]-fee,value[1]-fee) if linear else value)
        return expectation([e[3] for e in branches],children)

    def policy(self,actions,linear):
        values={} if not linear else [None]*self.n
        for i in self.order:
            for c in ([0] if linear else sorted(self.costs[i])):
                value=self.evaluate_action(i,actions[i],c,values,linear)
                if linear:values[i]=value
                else:values[i,c]=value
        return values

    def difference(self,i,a,c,new_values,new_delta,base_values,base_actions,linear):
        value=self.evaluate_action(i,a,c,new_values,linear)
        old=base_actions[i];baseline=base_values[i] if linear else base_values[i,c]
        direct=subtract(value,baseline)
        if not linear and c>=2*S:coupled=ZERO
        elif a in (0,4,5) and old in (0,4,5):
            x,y=coefficients(a,0 if linear else c);u,v=coefficients(old,0 if linear else c)
            coupled=affine(self.endpoints[i],x-u,y-v)
        elif a==old:
            children=[new_delta[e[0]] if linear else new_delta[e[0],c+e[2]] for e in self.edges[i][a]]
            coupled=expectation([e[3] for e in self.edges[i][a]],children)
        else:coupled=direct
        return value,intersection(direct,coupled)


def audit_world(g,guarded,native_targets,summary):
    base=g.actions['belief_only'];proposal=g.actions['combined']
    bl=g.policy(base,True);bn=g.policy(base,False)
    pl=g.policy(proposal,True);pn=g.policy(proposal,False)
    nl=[None]*g.n;dl=[None]*g.n;nn={};dn={};selected=[None]*g.n;fallback=[]
    assert len(guarded['states'])==g.n and len(guarded['augmented'])==len(g.domain)
    comparisons=0;failed_contexts=0
    for i in g.order:
        trial_l=g.difference(i,proposal[i],0,nl,dl,bl,base,True)
        trial_n={c:g.difference(i,proposal[i],c,nn,dn,bn,base,False) for c in sorted(g.costs[i])}
        fail=[c for c,(_,delta) in trial_n.items() if delta[0]<0]
        retain=trial_l[1][0]>=0 and not fail
        selected[i]=proposal[i] if retain else base[i]
        if not retain:fallback.append(i)
        saved=guarded['states'][i]
        assert saved['state']==i and saved['state_sha256']==g.rows[i]['state_sha256']
        assert saved['baseline_action']==base[i] and saved['proposed_action']==proposal[i]
        assert saved['selected_action']==selected[i] and saved['proposal_retained']==retain
        assert saved['cost_context_count']==len(g.costs[i])
        assert band(saved['linear_proposal_delta'])==trial_l[1]
        assert [x['cumulative_cost_raw'] for x in saved['ndu_failed_contexts']]==fail
        for c,r in zip(fail,saved['ndu_failed_contexts'],strict=True):assert band(r['delta'])==trial_n[c][1]
        if retain:
            nv,delta=trial_l;newn=trial_n
        else:
            nv,delta=g.difference(i,base[i],0,nl,dl,bl,base,True)
            newn={c:g.difference(i,base[i],c,nn,dn,bn,base,False) for c in sorted(g.costs[i])}
        assert delta[0]>=0 and all(d[0]>=0 for _,d in newn.values())
        nl[i]=nv;dl[i]=delta
        assert band(saved['selected_linear_delta'])==delta
        for c,(value,delta2) in newn.items():nn[i,c]=value;dn[i,c]=delta2
        t=native_targets['states'][i]
        assert t['state']==i and t['state_sha256']==g.rows[i]['state_sha256'] and t['target']==selected[i]
        assert t['baseline_action']==base[i] and t['proposal_action']==proposal[i]
        comparisons+=1;failed_contexts+=len(fail)
    assert sorted(fallback)==summary['fallback_states']==([] if g.world==0 else [46,67])
    assert list(g.domain)==[(x['state'],x['cumulative_cost_raw']) for x in guarded['augmented']]
    for item in guarded['augmented']:
        key=item['state'],item['cumulative_cost_raw']
        assert band(item['repaired_value'])==nn[key]
        assert band(item['baseline_value'])==bn[key]
        assert band(item['delta'])==dn[key]
    assert signs(dl)==summary['linear_retention']
    assert signs(list(dn.values()))==summary['ndu_retention']
    assert nl[0]==pl[0] and nn[0,0]==pn[0,0]
    assert band(summary['root_linear_value'])==nl[0]
    assert band(summary['root_ndu_value'])==nn[0,0]
    assert band(summary['root_linear_delta'])==dl[0] and band(summary['root_ndu_delta'])==dn[0,0]
    assert summary['changed_from_proposal']==sum(a!=b for a,b in zip(selected,proposal,strict=True))
    assert summary['changed_from_baseline']==sum(a!=b for a,b in zip(selected,base,strict=True))
    # Independently retain the old full-policy counterexample on every context.
    old_delta={}
    for i in g.order:
        for c in sorted(g.costs[i]):
            _,value=g.difference(i,proposal[i],c,pn,old_delta,bn,base,False)
            old_delta[i,c]=value
    assert signs(list(old_delta.values()))==summary['old_proposal_ndu_retention']
    assert sum(x[1]<0 for x in old_delta.values())==(0 if g.world==0 else 10)
    return selected,{'world':g.world,'states':g.n,'augmented_states':len(g.domain),
        'fallback_states':sorted(fallback),'failed_trial_contexts':failed_contexts,
        'linear_retention':signs(dl),'ndu_retention':signs(list(dn.values())),
        'old_proposal_ndu_retention':signs(list(old_delta.values())),
        'root_linear_value':[str(v) for v in nl[0]],'root_ndu_value':[str(v) for v in nn[0,0]],
        'roots_identical_to_prior_proposal':True,'all_target_and_augmented_records_exactly_match':True}


def extract_head(model):
    return [number(v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]


def flatten(model):
    n=model['network']
    return [v for row in n['w1'] for v in row]+n['b1']+[v for row in n['w2'] for v in row]+n['b2']


def audit_constraints(data,graphs,selected,producer):
    old=json.loads(data['combined_model']);belief=json.loads(data['belief_model']);new=json.loads(data['candidate'])
    h0=extract_head(old);h1=extract_head(new);delta=[a-b for a,b in zip(h1,h0,strict=True)]
    assert len(delta)==147
    before,after=flatten(old),flatten(new);assert len(before)==len(after)==4324
    changed=[i for i,(a,b) in enumerate(zip(before,after,strict=True)) if struct.pack('<d',a)!=struct.pack('<d',b)]
    assert changed==producer['changed_q_words'] and len(changed)==11
    assert all(4128<=i<4272 or i in (4320,4321,4322) for i in changed)
    assert {k:v for k,v in new.items() if k!='network'}=={k:v for k,v in old.items() if k!='network'}
    assert old['network']['w2'][3]==belief['network']['w2'][3]
    assert old['network']['b2'][3]==belief['network']['b2'][3]
    rows=[];rhs=[];inner=[];descriptions=[]
    combined=json.loads(gzip.decompress(data['response_combined']))
    for wi,g in enumerate(graphs):
        retained=json.loads(data['audit_'+str(wi)])['rows']
        assert len(retained)==g.n
        for i,(r,a) in enumerate(zip(combined['worlds'][wi]['rows'],retained,strict=True)):
            for field in ('state_key_hex','state_sha256','legal','baseline_scores_f64_le_hex','verifier_endpoint_f64_le_hex'):
                assert r[field]==a[field]
            assert r['native_state_index']==a['native_state_index']==i
            h=words(a['hidden_f64_le_hex']);assert len(h)==49 and h[-1]==1 and all(-1<=x<=1 for x in h)
            scores=words(r['candidate_scores_f64_le_hex'])
            terminal=min((x for x in (0,4,5) if r['legal'][x]),key=lambda x:(-scores[x],x))
            cont=[x for x in (1,2,3) if r['legal'][x]]
            target=selected[wi][i];assert r['legal'][target]
            comparisons=([terminal]+[x for x in cont if x!=target]) if target in cont else cont
            if target not in cont:assert target==terminal
            def affine_score(action):
                if action in cont:
                    vector={49*(action-1)+j:x for j,x in enumerate(h)}
                    return vector,sum((v*h0[j] for j,v in vector.items()),Q(0))
                return {},scores[action]
            target_vector,target_base=affine_score(target)
            for competitor in comparisons:
                other_vector,other_base=affine_score(competitor)
                row={j:other_vector.get(j,Q(0))-target_vector.get(j,Q(0)) for j in set(other_vector)|set(target_vector)}
                rows.append(row);rhs.append(target_base-other_base-Q(1,2**20));inner.append(target_base-other_base-Q(1,2**19))
                descriptions.append({'world':wi,'state':i,'target':target,'competitor':competitor})
    archive=json.loads(gzip.decompress(data['constraints']))
    assert len(rows)==archive['action_count']==651
    saved=[{int(j):Q(v) for j,v in r.items()} for r in archive['rows']]
    assert rows==saved[:651] and descriptions==archive['descriptions']
    assert rhs==list(map(Q,archive['final_rhs'][:651])) and inner==list(map(Q,archive['internal_rhs'][:651]))
    for j in range(147):
        assert saved[651+2*j]=={j:Q(1),147+j:Q(-1)}
        assert saved[652+2*j]=={j:Q(-1),147+j:Q(-1)}
    assert len(saved)==946 and saved[-1]=={147+j:Q(1) for j in range(147)}
    assert list(map(Q,archive['final_rhs'][651:]))==[Q(0)]*294+[Q(128)]
    assert archive['final_rhs'][651:]==archive['internal_rhs'][651:]
    internal_fail=[]
    for i,(row,b,b2) in enumerate(zip(rows,rhs,inner,strict=True)):
        value=sum((v*delta[j] for j,v in row.items()),Q(0))
        assert value<=b
        if value>b2:internal_fail.append({'constraint':i,'excess':str(value-b2)})
    assert internal_fail==producer['exact_internal_violations'] and len(internal_fail)==19
    l1=sum(map(abs,delta),Q(0));linf=max(map(abs,delta))
    assert l1<=128 and linf<=16
    assert str(l1)==producer['delta_l1'] and str(linf)==producer['delta_linf']
    assert sha(data['candidate'])==producer['candidate_sha256']
    assert producer['exact_final_feasible'] is True and producer['exact_internal_2delta_feasible'] is False
    return {'action_rows':651,'epigraph_rows':295,'protected_network_words':4177,
        'changed_q_words':changed,'delta_l1':str(l1),'delta_linf':str(linf),
        'delta_l1_display':float(l1),'delta_linf_display':float(linf),
        'final_margin_feasible':True,'internal_doubled_margin_feasible':False,
        'internal_doubled_margin_violations':19,'candidate_sha256':sha(data['candidate'])}


def read_inputs(plan):
    out={}
    for name,pin in plan['inputs'].items():
        path=Path(pin['path']);a=path.stat();raw=path.read_bytes();b=path.stat()
        assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
        assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],name
        out[name]=raw
    return out


def main():
    root=Path(sys.argv[1]).resolve();raw_plan=(root/'PLAN.json').read_bytes();assert sha(raw_plan)==sys.argv[2]
    plan=json.loads(raw_plan)
    for name,pin in plan['sources'].items():assert sha((root/name).read_bytes())==pin
    out=root/'output';out.mkdir();start=time.perf_counter();cpu=time.process_time();data={}
    result={'schema':'hepta-guarded-ndu-repair-independent-exact-audit-v1','status':'running',
        'plan_sha256':sha(raw_plan),'producer_imports':False,'numpy_scipy_torch_imports':False,
        'model_fits':0,'witness_fits':0,'native_calls':0,'new_random_draws':0,
        'fresh_pool_changes':0,'native_forward_matching_claimed_by_this_audit':False}
    try:
        (out/'CONTROLS.json').write_text(json.dumps(controls(),sort_keys=True,indent=2)+'\n')
        data=read_inputs(plan)
        producer=json.loads(data['producer_result'])
        assert producer['status']=='qualified_affine_candidate'
        assert producer['plan_sha256']==sha(data['producer_plan'])
        prior_plan=json.loads(data['prior_ndu_plan'])
        prior_python=json.loads(data['prior_ndu_python_result'])
        prior_native=json.loads(data['prior_ndu_native_receipt'])
        prior_audit=json.loads(data['prior_ndu_independent_native'])
        assert prior_native['passed'] is True and prior_audit['passed'] is True
        assert prior_native['native_path_calls']==prior_audit['native_paths']==prior_python['distinct_native_path_signatures']==2661
        assert prior_native['native_result_sha256']==prior_audit['native_result_sha256']
        assert prior_native['fixture_sha256']==prior_python['native_fixture_sha256']
        assert prior_audit['q32_words_compared']==12996 and prior_audit['fee_conversions_compared']==10332
        assert prior_native['all_sources_and_old_binary_unchanged'] is True
        for label in ('original','belief_only','q_only','combined'):
            pin=prior_plan['inputs']['inputs/'+label+'.response.json.gz']
            assert pin['sha256']==sha(data['response_'+label]) and pin['bytes']==len(data['response_'+label])
        responses={label:json.loads(gzip.decompress(data['response_'+label])) for label in ('original','belief_only','q_only','combined')}
        assert responses['belief_only']['candidate_sha256']==sha(data['belief_model'])
        assert responses['combined']['candidate_sha256']==sha(data['combined_model'])
        graphs=[Graph(w,responses) for w in (0,1)]
        guarded=json.loads(gzip.decompress(data['guarded_targets']));native_targets=json.loads(data['native_targets'])
        chosen=[];summaries=[]
        for wi,g in enumerate(graphs):
            actions,summary=audit_world(g,guarded[wi],native_targets[wi],producer['guarded_policy'][wi])
            chosen.append(actions);summaries.append(summary)
        constraint=audit_constraints(data,graphs,chosen,producer)
        assert sum(s['states'] for s in summaries)==792 and sum(s['augmented_states'] for s in summaries)==5219
        result.update(status='PASS',worlds=summaries,constraints=constraint,
            vertices_cached=vertices.cache_info().currsize,branch_counts=[g.branch_count for g in graphs],
            previous_2661_native_paths_not_reexecuted=True,
            prior_native_path_reuse_scope='unchanged complete state/fee/terminal graph; native forward matching remains separate',
            producer_result_sha256=sha(data['producer_result']),candidate_sha256=sha(data['candidate']),
            all_exact_scalar_and_record_comparisons_passed=True)
    except BaseException as error:
        result.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        if data:assert read_inputs(plan)==data
        result['input_bytes_unchanged']=bool(data)
        result['wall_seconds']=time.perf_counter()-start;result['cpu_seconds']=time.process_time()-cpu
        result['python']=sys.version
        with (out/'RESULT.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
        print(json.dumps({k:v for k,v in result.items() if k!='traceback'},sort_keys=True))
    if result['status']!='PASS':raise SystemExit(2)


if __name__=='__main__':main()
