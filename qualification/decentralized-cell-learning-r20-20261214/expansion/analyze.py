"""Group the matched HIA cases under several dependence assumptions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from math import prod
from pathlib import Path
import argparse, importlib.util, json, sys
from specialize import D, PROTOCOL, digest, pins, sha, read
from power import study, BETS

SOURCE='264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c'

def load_chain(path):
    f=path/'scripts/dev_clustered_usefulness.py'
    assert sha(f.read_bytes())==SOURCE
    spec=importlib.util.spec_from_file_location('original_v2',f)
    v=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=v
    spec.loader.exec_module(v)
    assert v.MIXTURE_ACCOUNTS==8 and v.FIXED_BETS==BETS
    assert (v.MAX_MEMBERS,v.MAX_CLUSTERS)==(64,4096)
    return v

def case(v,row,i,source):
    def mode(a):
        old,new,writes,extra,y=row[a:a+5]
        assert 0<=old-new<=4 and 0<=extra<=writes<=12 and y in (0,1)
        common=F(writes,100)+F(extra,20)
        return (F(1-y),common+F(old,10000),common+F(new,10000))
    one,two=mode(3),mode(8)
    loss,p,q=((x+y)/2 for x,y in zip(one,two,strict=True))
    row_id=digest([source,'paired-conditions',i])
    fix=lambda h:v.Interval(h,h)
    claim=v.Measurement(row_id,fix(loss),fix(loss),fix(p),fix(q))
    lo,hi=claim.bounds(F(1),F(1))
    assert lo==hi==F(row[3]-row[4]+row[8]-row[9],20000)
    return lo,claim.wire()

def grouped(v,gs):
    sizes=Counter(map(len,gs))
    n=len(gs)
    gains=[sum(g)/len(g) for g in gs]
    scores=[g/2 for g in gains]
    assert len(scores)<=4096
    assert max(scores)<=F(1,5000) and min(scores)>=0
    # Zero adaptive bet follows from d<=8192, x/2<=1/10000.
    # Apply original V2 once per cluster on unit accounts to get the factor,
    # then collect identical rational factors by count before multiplying.
    factor_counts=Counter()
    total=F(0)
    for i,x in enumerate(scores):
        assert v.predictable_mixture_bet(i,total)==0
        factors,total,w=v.advance_mixture_capital((F(1),)*8,i,total,x)
        assert factors[-1]==1 and w==sum(factors)/8
        factor_counts[factors]+=1
    end=tuple(prod(z[j]**count for z,count in factor_counts.items()) for j in range(8))
    freq=Counter(scores)
    check=tuple(prod((1+b*x)**k for x,k in freq.items()) for b in (*BETS,F(0)))
    assert check==end and total==sum(scores)
    mix=sum(end)/8
    problems=[]
    if n<20:
        problems.append('below_minimum_cluster_count')
    if max(sizes)>64:
        problems.append('exceeds_member_limit')
    return dict(groups=n,sizes={str(k):z for k,z in sorted(sizes.items())},shape_errors=problems,
        member_weighted_gain=str(total_weighted(gs)),equal_group_gain=str(sum(gains)/n),
        equal_group_approx=float(sum(gains)/n),nonzero_groups=sum(x>0 for x in gains),
        score_frequencies={str(k):z for k,z in sorted(freq.items())},all_orders_max=float(mix),
        exact_component_digest=digest([v.pair(z) for z in end]),
        exact_final_digest=digest(v.pair(mix)),adaptive_bet_nonzero=0,
        below_40=mix<40,real_sampling_verified=False,trial_registered=False)

def total_weighted(gs):
    return sum(sum(g) for g in gs)/sum(map(len,gs))

def analyze(v,root):
    assert sha((D/'PROTOCOL.md').read_bytes())==PROTOCOL
    source=sha((D/'panel.json').read_bytes())
    panel=read(D/'panel.json')
    assert panel['inputs']==pins(root) and panel['protocol']==PROTOCOL
    rows=panel['rows']
    assert len(rows)==panel['scenarios']==2171
    expected=read(root/'telecom/evidence/deployed.json')
    assert panel['machine_sha256']==expected['binary']
    assert panel['canonical_cube']==expected['check']['compared_sha256']
    for key,offset in [('original',3),('joint',8)]:
        rep=panel['mode_report'][key]
        ref=expected['splits']['extra/'+key]
        assert rep['earlier']==ref and rep['mismatches']==0
        sums=[sum(x[j] for x in rows) for j in range(offset,offset+5)]
        assert sums==[ref['reads'],rep['new_reads'],ref['writes'],ref['extra'],ref['clean']]
        assert sums[0]-sums[1]==sum(rep['retired'].values())==rep['retired_total']
        assert sums[1]==sum(rep['retained'].values())
    metrics=[case(v,z,i,source) for i,z in enumerate(rows)]
    assert len(set(q['member'] for g,q in metrics))==2171
    gains=[g for g,q in metrics]
    groups={}
    for key,col in [('exact',0),('goals',1),('connected',2)]:
        batch=defaultdict(list)
        for row,g in zip(rows,gains,strict=True):
            batch[row[col]].append(g)
        assert len(batch)==panel['group_counts'][key]
        groups[key]=grouped(v,list(batch.values()))
    assert panel['group_counts']['common_initial_identity']==1
    groups['fixture']=grouped(v,[gains])
    groups['individual_optimistic']=grouped(v,[[z] for z in gains])
    assert groups['connected']==groups['fixture']
    assert all(rec['below_40'] for rec in groups.values())
    assert sum(gains)==F(sum(r['retired_total'] for r in panel['mode_report'].values()),20000)
    return dict(schema='r20-shared-conditions-v1',protocol=PROTOCOL,chain_sha256=SOURCE,
        paired_sha256=source,counterfactual_measurement_sha256=digest([q for g,q in metrics]),
        local_total_gain_per_average_mode=str(sum(gains)),groups=groups,
        prospective_best_case=study(v),unpriced=['training','rollout','deployment','verification',
            'communication','maintenance','host decision cost','restoration','opportunity'],
        actual_trials=0,real_consumers=0,complete_cost=False,useful_work_authorized=False,
        settlement_authorized=False,adoption_authorized=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--chain',required=True,type=Path)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    result=analyze(load_chain(a.chain.resolve()),a.root.resolve())
    buf=json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if a.out:
        with a.out.open('x') as f:f.write(buf)
    else:
        assert buf==(D/'results.json').read_text()
    print('verified sensitivity groups, V2 and future power frontier')
