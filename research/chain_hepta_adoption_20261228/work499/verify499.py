"""Enumerate every eligible route independently of the reachable-load scheduler."""
from pathlib import Path
from itertools import product
from collections import Counter
import hashlib
import json
import runpy

P=Path(__file__).resolve().parent
solve=runpy.run_path(str(P/'two_sender.py'))['plan']
NS=10**9
ENDPOINTS=((1400000,10000),(800000,10000))
POOL=(1500000,5000)
def ck(ok,msg):
    if not ok: raise ValueError(msg)

def score(costs,route,lanes,pools,owners):
    amounts=[sum(b for b,k in zip(costs,route) if k==i) for i in range(2)]
    grouped=[sum(b for b,j in zip(amounts,owners) if j==p) for p in range(len(pools))]
    t=max((d-(-b*NS//r) if b else 0)
          for b,(r,d) in zip(amounts+grouped,list(lanes)+list(pools)))
    return t,amounts

def audit(sizes,masks,lanes,pools,owners,fee,original):
    result=solve(sizes,masks,lanes,pools,owners,fee,original)
    costs=[n+fee for n in sizes]
    opts=[[j for j in (0,1) if m&(1<<j)] for m in masks]
    distinct=set()
    records=[]
    for route in product(*opts):
        t,amounts=score(costs,route,lanes,pools,owners)
        moved=sum(v!=w for v,w in zip(original,route))
        optional=sum(b for b,j,m in zip(costs,route,masks) if j and m==3)
        distinct.add(optional)
        records.append((t,moved,route,amounts,optional))
    winner=min(records)
    ck(winner==(result['deadline_ns'],result['changes'],tuple(result['route']),
                result['sender_B'],result['selected_sum_B']),'minimum with ties')
    ck(result['optimal_assignments']==sum(r[0]==winner[0] for r in records),'optimal route count')
    ck(result['feasible_assignments']==len(records) and result['distinct_sums']==len(distinct),'assignment counts')
    for marker,t in (('prior',winner[0]-1),('at_deadline',winner[0])):
        proof=result[marker]
        if t<0:
            ck(proof is None,'zero')
            continue
        low,high=proof['interval_B']
        found={r[4] for r in records if r[0]<=t}
        legal={x for x in distinct if low<=x<=high}
        ck(found==(legal if proof['shared_pool_ok'] else set()),'all admissible sums')
        ck(proof['feasible']==bool(found) and proof['attainable_loads']==len(legal),'decision')
        ck(proof['first_ge_lower_B']==min((x for x in distinct if x>=low),default=None),'next value')
    return result

def synthetic():
    cases=explicit=0
    for n in range(6):
        sizes=[1,3,2,7,9][:n]
        for masks in product((1,2,3),repeat=n):
            original=[int(m==2 or m==3 and i%2) for i,m in enumerate(masks)]
            for owners,pools in [((0,1),((1700000,15),(800000,0))),((0,0),((1150000,21),))]:
                result=audit(sizes,masks,((700000,50),(1200000,20)),pools,owners,n%3,original)
                cases+=1
                explicit+=result['feasible_assignments']
    return dict(instances=cases,routes=explicit)

def measurements(p,chosen):
    ck(p['side_B']==4+32*2+25*35==943,'preheld metadata')
    ck([m>>1 for m in ([3,6,5]*8+[3])]==p['survivor_masks'],'survivor masks')
    ck(p['routes']==[[i%3 for i in range(25)]]+[[1,1,2]*8+[1]]*2,'actual route')
    ck(p['side_choices']==chosen[5],'independent selection')
    raw=[b for i,b in chosen[1]]
    encoded=[b for i,b in chosen[5]]
    mask=[3,6,5]*8+[3]
    counts=[]
    for j in range(3):
        saved=[b for stream in (raw,encoded) for b,m in zip(stream,mask) if m>>j&1]
        read=[b for stream,route in zip((raw,encoded,raw),p['routes']) for b,i in zip(stream,route) if i==j]
        counts.append([len(read),sum(read),len(saved),sum(saved),
                 sum(saved)+37*len(saved)+5*len(read)+5,sum(read)+37*(len(saved)+len(read))+45])
    ck(p['provider_counts']==counts,'independent store and fetch accounting')
    return dict(B_body_B=sum(encoded),B_requests_B=125,B_replies_B=sum(encoded)+25*37,
              B_body_by_role_B=[sum(b for b,j in zip(encoded,p['routes'][1]) if j==k) for k in range(3)],
              side_not_transferred_B=943,all_reads_body_B=sum(row[1] for row in counts),
              put_get_end_bidirectional_B=sum(row[4]+row[5] for row in counts))

def case(sizes,masks,owners,original,legacy):
    pools=(POOL,)*(max(owners)+1)
    p=audit(sizes,masks,ENDPOINTS,pools,owners,37,original)
    cost=[n+37 for n in sizes]
    t=p['deadline_ns']
    old,old_loads=score(cost,original,ENDPOINTS,pools,owners)
    reused,_=score(cost,legacy,ENDPOINTS,pools,owners)
    # Divisible byte relaxation: free bytes may be split at arbitrary byte boundaries.
    # Independent search over every integral number of such bytes.
    a,b=p['forced_B']
    free=p['flexible_B']
    lower=min(score([a+free-x,b+x],(0,1),ENDPOINTS,pools,owners)[0] for x in range(free+1))
    ck(lower<=t<=old,'order')
    return dict(minimum_ns=t,baseline_ns=old,gain_ns=old-t,
        reuse_raw_winner_ns=reused,divisible_bytes_lower_ns=lower,discreteness_gap_ns=t-lower,
        original_replies_B=old_loads,best_replies_B=p['sender_B'],
        optimal_routes=p['optimal_assignments'],possible_routes=p['feasible_assignments'],
        forced_B=p['forced_B'],flexible_B=p['flexible_B'],
        distinct_sums=p['distinct_sums'],selected_B=p['selected_sum_B'],prior=p['prior'],at_deadline=p['at_deadline'],
        changed_to_role2=[i for i,(x,y) in enumerate(zip(original,p['route'])) if x!=y],
        route=[j+1 for j in p['route']])

def thresholds(total,original,best):
    # Both standalone sender rates are below the dedicated pool rate, and startup is later.
    # One common pool is limiting when its own deadline exceeds these two cutoffs.
    delay=POOL[1]
    low=(NS*total-1)//(original-delay-1)
    high=(NS*total+best-delay-1)//(best-delay)
    pool_time=lambda r: delay-(-NS*total//r)
    ck(pool_time(low)>=original>pool_time(low+1),'no gain boundary')
    ck(pool_time(high-1)>best>=pool_time(high),'unconstrained boundary')
    return dict(max_common_rate_Bps_no_rescheduling_gain=low,min_common_rate_Bps_unconstrained=high)

def main():
    raw=(P/'sizes499.json').read_bytes()
    ck(hashlib.sha256(raw).hexdigest()=='28baa128ec107b8af1e9bc8537c6f11a2ff413f879ccd39a8bd2296c3f9019ea','projection')
    p=json.loads(raw)
    ck(len(p['sizes'])==25 and all(len(v)==5 and min(v)>0 for v in p['sizes']),'rows')
    choices={}
    for count in (1,3,5):
        rows=[]
        for group in p['sizes']:
            winner=min(group[:count])
            rows.append([group.index(winner),winner])
        choices[count]=rows
    physical=measurements(p,choices)
    original=[j-1 for j in p['routes'][1]]
    legacy=original.copy()
    legacy[22]=1
    out={}
    for count,rows in choices.items():
        lengths=[n for m,n in rows]
        shared=case(lengths,p['survivor_masks'],(0,0),original,legacy)
        own=case(lengths,p['survivor_masks'],(0,1),original,legacy)
        if count==1:
            ck(own['route']==[j+1 for j in legacy] and own['minimum_ns']==46506250,'prior raw solution')
        bound=thresholds(sum(lengths)+925,own['baseline_ns'],own['minimum_ns'])
        out[str(count)]=dict(method_counts=dict(Counter(k for k,n in rows)),
            payload_B=sum(lengths),response_B=sum(lengths)+925,request_B=125,
            shared=shared,separate=own,thresholds=bound)
    print(json.dumps(dict(candidates=out,physical=physical,small=synthetic(),eligible_routes_per_policy=256,
       primary_route_evaluations=3*2*256,physical_rescheduling=False,throughput_measured=False),
       indent=2,sort_keys=True))
if __name__=='__main__': main()
