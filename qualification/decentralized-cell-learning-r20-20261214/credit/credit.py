"""Historical sensitivity only. No trial registration, payments or state writes."""
import argparse, importlib.util, json, sys
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
from panel import ARMS, MODES, SHAPE, D, canonical, sha, read, pins
from ceiling import BETS, predict, search, test, savings

CHAIN_SHA='264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c'
PROTOCOL='553d13549120a49dc4d7b1cef6a7fd5bcf95bb9116b62a9a256235680db502b5'
PAIR=sha((D/'paired.json').read_bytes())
PRICES=(F(1,100),F(1,20),F(1,10000),F(1,1000000))
THRESHOLD=40

def chain(path):
    src=path/'scripts/dev_clustered_usefulness.py'
    assert sha(src.read_bytes())==CHAIN_SHA
    spec=importlib.util.spec_from_file_location('original_chain_v2',src)
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    assert m.FIXED_BETS==BETS and m.MIXTURE_ACCOUNTS==8
    return m

def digest(x):
    return sha(canonical(x).encode())

def summarise(v,scores):
    # Call the original chain recurrence and independently check each account.
    cs=(F(1),)*8
    total=F(0)
    best=F(0)
    when=None
    first=None
    exact=[]
    for i,x in enumerate(scores):
        assert type(x) is F and abs(x)<=1
        old=cs
        past=total
        cs,total,w=v.advance_mixture_capital(cs,i,total,x)
        independent=tuple(c+c*b*x for c,b in zip(old,(*BETS,predict(i,past)),strict=True))
        assert independent==cs and total==past+x and w==sum(cs)/8
        if w>best:
            best,when=w,i+1
        if first is None and i+1>=20 and w>=THRESHOLD:
            first=i+1
        if len(scores)<=80:
            exact.append(str(w))
    assert len(scores)>0
    wire=dict(capitals=list(map(v.pair,cs)),score_sum=v.pair(total),wealth=v.pair(w))
    return dict(steps=len(scores),path=exact,final=float(w),maximum=float(best),argmax=when,
        first_at_40_from_step_20=first,exact_hex=wire)

def inspect_panel(data):
    assert data['schema']=='r20-paired-historical-local-v1'
    assert tuple(data['arm_order'])==ARMS and tuple(data['mode_order'])==MODES
    assert tuple(data['stat_order'])==SHAPE
    assert data['shared_tasks']==len(data['tasks'])==40
    assert data['registry_attempts']==1344 and data['unpriced_upstream']==1
    assert data['joint_action_categories']=={'transfer':12,'overdue':3,'covered':25}
    rows=[]
    total=Counter()
    for i,task in enumerate(data['tasks']):
        assert len(task)==2
        members=[]
        for m,hist in enumerate(task):
            assert sum(n for n,row in hist)==16
            clean=[0]*len(ARMS)
            for n,row in hist:
                assert type(n) is int and n>0 and len(row)==len(ARMS)
                for j,r in enumerate(row):
                    assert len(r)==5 and all(type(x) is int and x>=0 for x in r)
                    y,w,e,d,t=r
                    assert y<=row[2][0]<=1 and e<=w<=12 and d<=23 and t in ((1,65) if j==4 else (0,))
                    total[ARMS[j],m]+=n*y
                    total['tickets']+=n*t
                    clean[j]+=n*y
                members.extend([row]*n)
            # Both modes share the clean-count vector, not necessarily action costs.
            assert clean[2] in (0,16)
            if m==1:
                assert first_clean==clean
            else:
                first_clean=clean
        rows.append(members)
    for m in range(2):
        assert [total[k,m] for k in ARMS]==[308,319,400,208,394]
    assert total['tickets']==1344
    return rows

def complete_envelope(envelopes):
    # A numeric prerequisite only, never a statistical or operational approval.
    if not envelopes:
        raise ValueError('missing cost envelope')
    for lo,hi in envelopes:
        if hi is None:
            raise ValueError('unbounded complete cost')
        if type(lo) not in (int,F) or type(hi) not in (int,F) or not 0<=lo<=hi<=1:
            raise ValueError('invalid complete cost')
    return sum(F(lo) for lo,hi in envelopes),sum(F(hi) for lo,hi in envelopes)

def denied(data):
    assert data['unpriced_upstream']==1
    try:
        complete_envelope([(F(1,1000000),F(1,1000000))]*data['registry_attempts']+
                          [(0,None)]*data['unpriced_upstream'])
    except ValueError as ex:
        assert str(ex)=='unbounded complete cost'
    else:
        raise AssertionError('unknown full costs must stop admission')
    assert complete_envelope([(0,1)])==(0,1)
    finite=complete_envelope([(F(1,1000000),F(1,1000000))]*data['registry_attempts'])
    assert finite==(F(21,15625),)*2
    return dict(full_cost_rejected=True,diagnostic_known_ridge_tickets=list(map(str,finite)),reasons=['unbounded upstream ticket for ridge',
        'no complete matched counterfactual tickets','fixed historical simulator inputs',
        'no prospective conditional-mean guarantee','no global use or risk owner'],
        prospective_trials=0,new_user_samples=0,new_risk_accounts=0,chain_writes=0,
        useful_work_authorized=False,adoption_authorized=False,settlement_authorized=False)

def run_pair(v,rows,old,new,rho,profile):
    # The two environmental conditions intentionally share one common task.
    ia,ib=map(ARMS.index,(old,new))
    terms=v.MixtureTerms(digest([PAIR,old]),digest([PAIR,new]),digest([PAIR,'paired-development']),
        digest([PAIR,'clean-unit-loss',profile,tuple(map(str,PRICES))]),cost_weight=F(rho),
        cost_cap=F(1),net_margin=F(0),minimum_clusters=20,maximum_clusters=40)
    tw=terms.wire()
    assert tw['schema']==v.MIXTURE_SCHEMA
    assert tw['maximum_clusters']==len(rows)
    charges=[F(0),F(0)]
    def metric(r,side):
        cost=sum(a*b for a,b in zip(PRICES,r[1:],strict=True)) if rho else F(0)
        charges[side]+=cost
        return 1-r[0],cost
    fixed=lambda z:v.Interval(z,z)
    committed=[]
    grouped=[]
    refs=[]
    clean=0
    for i,task in enumerate(rows):
        assert len(task)==32<=v.MAX_MEMBERS
        gains=[]
        for j,row in enumerate(task):
            # Local replay slots within aggregate histograms, not new user identities.
            key=digest([PAIR,'historical-slot',i,j])
            pa,pc=metric(row[ia],0)
            ca,cc=metric(row[ib],1)
            clean+=pa-ca
            item=v.Measurement(key,fixed(pa),fixed(ca),fixed(pc),fixed(cc))
            lo,hi=item.bounds(terms.cost_cap,terms.cost_weight)
            assert lo==hi==pa-ca-rho*(cc-pc)
            gains.append(lo)
            committed.append(item.wire())
        refs.extend(gains)
        grouped.append(sum(gains)/32)
    assert len(set(x['member'] for x in committed))==len(committed)==1280
    assert sum(grouped)*32==clean-rho*(charges[1]-charges[0])
    scores=[x/(1+rho) for x in grouped]
    sig=summarise(v,scores)
    assert sig['steps']==40
    result=dict(terms_hash=digest(tw),measurement_hash=digest(committed),
        parent=old,candidate=new,profile=profile,clean_gain=clean,costs=list(map(str,charges)),
        diagnostic_sum_gain=str(sum(grouped)*32),mean_gain=str(sum(grouped)/40),
        task_counts=[sum(x>0 for x in grouped),sum(x<0 for x in grouped),grouped.count(0)],
        task_gains=list(map(str,grouped)),v2=sig)
    if old=='constant5' and not rho:
        # Invalid control, never use the flattened path to admit a candidate.
        bad=summarise(v,refs)
        assert bad['steps']==1280 and bad['first_at_40_from_step_20'] and sig['first_at_40_from_step_20'] is None
        result['invalid_unclustered_control']=bad
    return result

def controls(v):
    flags=[]
    for invalid in ([],[(0,None)],[(1,0)],[(0,2)],[(False,1)],[(0.0,1)]):
        try:
            complete_envelope(invalid)
        except ValueError as e:
            flags.append(str(e))
        else:
            raise AssertionError('expected cost refusal')
    for interval in (v.Interval(0,2),v.Interval(1,0),v.Interval(False,1),v.Interval(0.0,1)):
        try:
            interval.checked(1)
        except ValueError as e:
            flags.append(str(e))
        else:
            raise AssertionError('expected interval refusal')
    # Widen one paired terminal outcome while holding all exposure slots fixed.
    point=v.Interval(0,0)
    unknown=v.Interval(0,1)
    all_missing=v.Measurement(digest('absent'),unknown,unknown,unknown,unknown)
    one_missing=v.Measurement(digest('candidate_missing'),point,unknown,point,point)
    assert all_missing.bounds(1,1)==(-2,2)
    assert one_missing.bounds(1,1)==(-1,0)
    return dict(refusals=flags,missing_both=[-2,2],missing_candidate_loss=[-1,0])

def run(root,v):
    assert sha((D/'PROTOCOL.md').read_bytes())==PROTOCOL
    data=read(D/'paired.json')
    assert pins(root)==data['inputs']
    rows=inspect_panel(data)
    results={}
    for a,b in [('language','wire'),('constant5','ridge'),('language','truth')]:
        for weight,name in [(0,'clean_only'),(1,'local_prices')]:
            results[f'{a}_to_{b}/{name}']=run_pair(v,rows,a,b,weight,name)
    assert results['language_to_wire/clean_only']['clean_gain']==22
    assert F(results['language_to_wire/local_prices']['diagnostic_sum_gain'])==F(18516,1000)
    def replay(scores):
        return v.unpair(summarise(v,scores)['exact_hex']['wealth'])
    opt={}
    for target in ['action14','ideal']:
        gains=[]
        for task in rows:
            vec=[(r[2][0] if target=='action14' else 1)-r[0][0] for r in task]
            assert sum(vec[:16])==sum(vec[16:])
            gains.append(sum(vec[:16]))
        assert sum(gains)==(92 if target=='action14' else 332)
        if target=='action14':
            prices=[sum(sum(F(y)*p for y,p in zip(r[0][1:],PRICES,strict=True)) for r in task)/32
                    for task in rows]
            study=savings(gains,prices,replay)
        for scale in (1,2):
            r=search(gains,scale,replay)
            opt[target+'_scale'+str(scale)]=r
    assert opt['action14_scale1']['maximum']['approx']<4
    assert opt['action14_scale2']['maximum']['approx']<2
    assert opt['ideal_scale2']['maximum']['approx']<17
    return dict(schema='r20-v2-relative-use-sensitivity-v1',chain_source_sha256=CHAIN_SHA,
        input_sha256=PAIR,protocol_sha256=PROTOCOL,task_count=40,paired_slots_per_task=32,
        scoring='one-minus-clean',illustrative_costs=list(map(str,PRICES)),profiles=results,
        order_envelopes=opt,savings=study,small_exhaustion=test(),controls=controls(v),admission=denied(data))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--chain',type=Path,required=True)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    result=run(a.root.resolve(),chain(a.chain.resolve()))
    buf=json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if a.out:
        with a.out.open('x') as f:f.write(buf)
    else:
        assert buf==(D/'results.json').read_text()
    print('verified V2 arithmetic and order bounds, no admission')
