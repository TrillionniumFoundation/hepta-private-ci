"""Check the old routes and solve one-tail layouts with exhaustive and subset-capacity witnesses."""
from pathlib import Path
from itertools import product
from collections import Counter
import hashlib
import json
import math
import runpy

HERE=Path(__file__).resolve().parent
NS=10**9
DEP=HERE.parent/'work485'

def ck(v,name):
    if not v: raise ValueError(name)
def fixed(path,pin):
    b=path.read_bytes()
    ck(hashlib.sha256(b).hexdigest()==pin,path.name)
    return b
fixed(DEP/'grouped_delivery.py','26b62b766c015b731561c73498a488053d469307a7eac0caab9fe69f09618d43')
fixed(DEP/'replica_deadline.py','3f16846c8a5d58bd8c894cae8944575a4fb923fa3f6b2684bd4c6048284156c2')
plan=runpy.run_path(str(HERE/'tail_plan.py'))['plan']

def valid(c,order):
    _,masks,t,tm,*_=c
    active=list(masks)+([tm] if t else [])
    return len(order)==len(active) and all(mask>>j&1 for mask,j in zip(active,order))
def cost(c,order):
    unit,masks,tail,_,senders,pools,own,fee,per,shared=c
    sizes=[unit]*len(masks)+([tail] if tail else [])
    loads=[0]*len(senders)
    group=[0]*len(pools)
    counts=[0]*len(senders)
    for b,j in zip(sizes,order):
        counts[j]+=1
        loads[j]+=b+per
        group[own[j]]+=b+shared
    loads=[b+(fee if b else 0) for b in loads]
    def at(b,r,d):
        return d+(b*NS+r-1)//r if b else 0
    t=max(at(b,r,d) for b,(r,d) in zip(loads+group,list(senders)+list(pools)))
    return dict(ns=t,pieces=counts,sender_B=loads,pool_B=group)
def witness(c,j,t):
    # Enumerate counts directly in the original byte model. No scaled clocks.
    unit,masks,tail,_,senders,pools,owner,fee,per,shared=c
    if t<0:
        ck(not masks and not tail,'empty demand')
        return dict(empty=True)
    slots=[]
    for role,settings,overhead,target,activation in (
        ('sender',senders,per,j,fee),('pool',pools,shared,owner[j] if tail else None,0)):
        caps=[]
        for i,(r,d) in enumerate(settings):
            def fits(k):
                if k==0 and target!=i: return True
                amount=activation+k*(unit+overhead)+(tail+overhead if target==i else 0)
                return NS*amount<=(t-d)*r
            if not fits(0):
                return dict(tail_unavailable=[role,i])
            caps.append(sum(fits(k) for k in range(1,len(masks)+1)))
        slots.append(caps)
    a,b=slots
    for subset in range(1,1<<len(senders)):
        forced=sum(mask&~subset==0 for mask in masks)
        available=sum(min(b[p],sum(a[i] for i,k in enumerate(owner) if k==p and subset>>i&1))
                      for p in range(len(pools)))
        if forced>available:
            return dict(senders=subset,full_required=forced,full_slots=available)
    raise ValueError('no prior obstruction')
def audit(c):
    t,order,cert=plan(*c)
    ck(valid(c,order) and cost(c,order)['ns']==t,'attainment')
    tail,mask=c[2:4]
    choices=[k for k in range(len(c[4])) if mask>>k&1] if tail else [None]
    ck([b['tail_sender'] for b in cert['branches']]==choices,'tail alternatives')
    branches={}
    for row in cert['branches']:
        j=row['tail_sender']
        v=row['assignment']
        minimum=row['minimum_ns']
        ck(valid(c,v) and (not tail or v[-1]==j),'tail branch')
        ck(cost(c,v)['ns']==minimum,'branch attainment')
        branches[j]=(minimum,witness(c,j,minimum-1))
    ck(t==min(r[0] for r in branches.values()),'branch union')
    return t,order,branches

def exhaustive():
    out=Counter()
    def one(c):
        t,order,branches=audit(c)
        opts=[[j for j in range(len(c[4])) if m>>j&1] for m in (*c[1],*([c[3]] if c[2] else []))]
        lowest={}
        for assignment in product(*opts):
            x=cost(c,assignment)['ns']
            key=assignment[-1] if c[2] else None
            lowest[key]=min(lowest.get(key,x),x)
            out['explicit_routes']+=1
        ck(lowest=={j:x for j,(x,w) in branches.items()} and t==min(lowest.values()),'brute comparison')
        out['instances']+=1
        out['tail_branches_or_no_tail']+=len(branches)
        out['senders_'+str(len(c[4]))]+=1
    for n in (1,2,3):
        for scenario in (0,1):
            own=([0,0,1] if scenario==0 else [0,1,1])[:n]
            if scenario:
                lanes=[(7,13),(17,5),(11,0)][:n]
                pools=[(13,11),(31,7)][:max(own)+1]
                params=9,4,2,3,4
            else:
                lanes=[(800000,17),(1400000,2),(1500000,9)][:n]
                pools=[(1500000,8),(1000000,1)][:max(own)+1]
                params=13,1,0,0,0
            u,t,f,h,g=params
            for length in range(3):
                for masks in product(range(1,1<<n),repeat=length):
                    for mask in range(1<<n):
                        one((u,masks,t if mask else 0,mask,lanes,pools,own,f,h,g))
    # Additional short-duration, mixed-fee and repeated-mask instances.
    for mask in range(1,8):
        one((41,[3,5,6,2,7,7],37,mask,
             [(3000000000,1),(4000000000,0),(1500000000,4)],
             [(7000000000,0),(2200000000,3)],[0,1,0],8,37,0))
    return dict(out)

def count_routes(c,baseline):
    # States group assignments by used full-piece counts per sender.
    # Also track a witness minimizing changed source identities, independent of T.
    states={(0,0,0):(1,0,())}
    for i,mask in enumerate(c[1]):
        new={}
        for counts,(qty,changes,route) in states.items():
            for j in range(3):
                if not (mask>>j & 1): continue
                updated=tuple(k+(index==j) for index,k in enumerate(counts))
                current=(changes+(baseline[i]!=j),route+(j,))
                n,w,order=new.get(updated,(0,*current))
                new[updated]=(n+qty,*min(current,(w,order)))
        states=new
    total=Counter()
    best=None
    for counts,(qty,changes,route) in states.items():
        for j in range(3):
            if c[3]>>j&1:
                row=route+(j,)
                x=cost(c,row)['ns']
                total[x]+=qty
                choice=(x,changes+(baseline[-1]!=j),row)
                best=choice if best is None else min(choice,best)
    ck(sum(total.values())==math.prod(m.bit_count() for m in [*c[1],c[3]]),'counting identity')
    return dict(possible=sum(total.values()),full_load_vectors=len(states),best_routes=total[best[0]],
            minimum_changes=best[1],recommended=best[2],score=cost(c,best[2]))

def physical(p):
    sizes=p['sizes']
    ck(sizes==[4096]*24+[2048] and p['masks']==[3,6,5]*8+[3],'recorded layout')
    ck([e['version'] for e in p['reads']]==[1,2,1] and p['exit']==0 and p['exit_before_read']==2,'event order')
    ck(p['request_B']==5 and p['reply_overhead_B']==37 and p['unique_piece_ids']==50,'frame')
    for n,entry in enumerate(p['reads']):
        ck(entry['route']==[(1 if n and i%3==0 else i%3) for i in range(25)],'recorded selection')
    for j,store in enumerate(p['providers']):
        copies=[b for b,m in zip(sizes,p['masks']) if m>>j&1]*2
        data=[b for r in p['reads'] for b,k in zip(sizes,r['route']) if k==j]
        sent=sum(copies)+37*len(copies)+5*len(data)+5
        replied=sum(data)+37*(len(copies)+len(data))+45
        ck(store==dict(role=j,status=0,get=len(data),put=len(copies),fetched_B=sum(data),
            stored_B=sum(copies),sent_to_store_B=sent,reply_B=replied),'physical accounting')
    return dict(payload_B=sum(sizes),get_inbound_B=25*5,get_outbound_B=sum(sizes)+25*37,
                both_B=sum(sizes)+25*42,complete_fetches=3,registered_roles=3)

def benchmark(layout,owners,sender_h=37,pool_h=37,fee=0):
    senders=[(1400000,10000),(1400000,10000),(800000,10000)]
    pools=[(1500000,5000)]*(max(owners)+1)
    results={}
    for exit0 in (False,True):
        masks=[m&~int(exit0) for m in layout['masks']]
        case=(4096,masks[:-1],2048,masks[-1],senders,pools,owners,fee,sender_h,pool_h)
        observed=layout['reads'][int(exit0)]['route']
        ck(valid(case,observed),'historical eligibility')
        t,order,proof=audit(case)
        original=cost(case,observed)
        opt=count_routes(case,observed)
        ck(opt['score']['ns']==t and valid(case,opt['recommended']),'independent optimum')
        delta=[i for i,(a,b) in enumerate(zip(observed,opt['recommended'])) if a!=b]
        ck(len(delta)==opt['minimum_changes'],'minimum route edits')
        singles=[]
        for i,m in enumerate(masks):
            for j in range(3):
                if observed[i]==j or not (m>>j&1): continue
                proposal=observed.copy()
                proposal[i]=j
                if cost(case,proposal)['ns']==t:
                    singles.append([i,j])
        if opt['minimum_changes']==1:
            ck(singles,'single edit')
        results['after' if exit0 else 'before']=dict(
             recorded_route_cost=original,minimum_ns=t,saved_against_recorded_ns=original['ns']-t,
             optimal_one_edit_routes=(singles if opt['minimum_changes']==1 else []),
             branch_obstructions={str(j):dict(minimum_ns=u,at_ns=u-1,cut=ob) for j,(u,ob) in proof.items()},
             planner_route=order,minimum_edit_indices=delta,**opt)
    results['exit_change_ns']=results['after']['minimum_ns']-results['before']['minimum_ns']
    return results

def main():
    layout=json.loads(fixed(HERE/'roles496.json','d6e19b70c53b7413197d067518a1cf8c2ec784b54f4fbc215502fb7708266d4e'))
    primary=benchmark(layout,[0,0,1])
    other={}
    for label,owners,h,g,f in (
             ('pool12',[0,1,1],37,37,0),('common',[0,0,0],37,37,0),
             ('separate',[0,1,2],37,37,0),('sender_overhead_only',[0,0,1],37,0,0),
             ('payload_only',[0,0,1],0,0,0),('one_8B_fee_only',[0,0,1],0,0,8)):
        row=benchmark(layout,owners,h,g,f)
        other[label]=dict(owners=owners,reply_fee=h,pool_reply_fee=g,sender_fee=f,
            best_ns=[row[w]['minimum_ns'] for w in ('before','after')],
            recorded_route_model_ns=[row[w]['recorded_route_cost']['ns'] for w in ('before','after')],
            exit_change_ns=row['exit_change_ns'])
    print(json.dumps(dict(physical=physical(layout),small=exhaustive(),shared01=primary,other=other,
              clocks_calibrated=False,optimized_routes_executed=False),sort_keys=True,indent=2))
if __name__=='__main__':
    main()
