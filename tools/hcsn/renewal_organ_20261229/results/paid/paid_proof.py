"""Independent finite domain checks, charged failures, identifiability witnesses."""
from pathlib import Path
from hashlib import sha256
from random import Random
from collections import Counter
from itertools import permutations
from math import comb
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import paid_gate as p
from paid_gate import g,need
ID=tuple(range(7))
SWAP=(0,1,2,3,4,6,5)


def level(parent,target,arm,k):
    m=p.Level(parent,arm)
    while (q:=m.next_query()) is not None:
        m.observe((target>=q)^(k==m.calls+1))
    need(m.mapping()==target,'threshold')
    return m.calls


def exhaustive():
    out={}
    for d in ('icons','level'):
        domains=permutations(ID) if d=='icons' else ((u,v) for u in range(128) for v in range(128))
        table={key:Counter() for key in ['00','01','10','11']}
        n=0
        for pair in domains:
            base,target=(ID,pair) if d=='icons' else pair
            y=p.local(d,base,target)
            for a in (0,1):
                def price(clock):
                    return g.simulate(base,a,target,clock) if d=='icons' else level(base,target,a,clock)
                honest=price(0)
                all_costs=[honest]+[price(i) for i in range(1,honest+1)]
                lo,hi=p.range_after(d,a,base,target)
                need(lo<=min(all_costs)<=max(all_costs)<=hi,'post range')
                if d=='icons' and a==0:need(min(all_costs)==lo and max(all_costs)==hi,'tight')
                table[str(a)+str(y)].update(all_costs)
                n+=len(all_costs)
        out[d]=dict(replays=n,ranges={k:[min(v),max(v)] for k,v in table.items()})
        size=5040 if d=='icons' else 128
        q=next(q for q in range(40) if size*(q+1)<=1<<q)
        out[d].update(one_lie_lower=q,one_less_max=(1<<(q-1))//q)
    return out


def witness():
    prices=[g.simulate(ID,a,SWAP,flip) for a,flip in [(1,1),(0,1),(0,2)]]
    need(prices==[10,13,8] and p.range_after('icons',0,ID,SWAP)==(8,13),'private clock ambiguity')
    d={}
    for name,bits in [('honest',ID),('two_errors',SWAP)]:
        trial=g.launch(ID,1)
        while (q:=trial.next_query()) is not None:
            trial.observe((bits[q[0]]==q[1])^((name=='two_errors') and trial.calls+1 in (6,7)))
        d[name]=dict(history=trial.history,committed=trial.mapping())
    need(d['honest']==d['two_errors'],'error alias')
    return dict(same_observed_transfer=prices[0],possible_unselected_restarts=prices[1:],
                two_flips=d,prior_inverse_costs=[g.simulate(ID,k,ID) for k in (0,1)],
                prior_reverse_costs=[g.simulate(ID,k,ID[::-1]) for k in (0,1)])


def intervention():
    # Both the initial trajectory and total bill match. Only order differs.
    q=(100,260,100,260)
    stage=[]
    histories=[]
    engine=g.h.CarryAssembly()
    for high_last in (False,True):
        s=p.Paid('icons',ID,'hard',engine=engine)
        need(s.begin(((160,160,160,160),q),10000)==1,'same decision')
        records=[]
        for meter in ([100]*4+[260]*3 if high_last else [260]*3+[100]*4):
            i,j=s.next_query()
            bit=int(i==j)
            records.append((i,j,bit))
            need(s.observe(bit,meter,meter),'response')
        row=s.finish()
        histories.append((records,row['fee'],row['time'],s.parent,s.base,s.ledger.lower))
        stage.append(s.features.rows)
    need(histories[0]==histories[1],'matched trajectories')
    indices=[i for i,(u,v) in enumerate(zip(*stage)) if u!=v]
    need(indices==[7],'one weight')
    table=[]
    for price in (100,260):
        pair=[]
        for row in stage:
            z=p.Paid('icons',ID,'hard',engine=engine)
            # Restore the same logical history into identical independent fixtures.
            z.t=z.ones=1
            z.ledger.lower=-11
            z.ledger.twice=-22
            z.features.rows=row
            a=z.begin(((120,120,120,120),q),10000)
            cost=price if a else 120
            while (question:=z.next_query()) is not None:
                need(z.observe(question[0]==question[1],cost,cost),'reply')
            r=z.finish()
            need(z.parent==ID,'actual outcome')
            pair.append([a,r['fee']+r['time'],r['queries']])
        table.append(pair)
    need(table==[[[1,1411,7],[0,2896,12]],[[1,3651,7],[0,2896,12]]],'direction')
    return dict(trajectory=histories[0],index=indices[0],two_coefficients=[u[7] for u in stage],
        next_prices=[100,260],table=table,table_columns=['arm','total','queries'],calls=engine.calls)


def refusal():
    q=((100,100,100,100),)*2
    w=p.Paid('icons',ID,'hard')
    need(w.begin(q,1600) is None,'short deadline')
    h=p.Paid('icons',ID,'hard')
    v=h.features.rows
    h.begin(q,4000)
    need(not h.observe(1,100,10000),'overdue')
    need(h.closed=='tariff_breach' and h.parent==ID and h.features.rows==v,'uncommitted')
    m=p.Paid('icons',ID,'hard',budget=0)
    need(m.begin(q,4000)==1 and m.fixed and not m.on,'freeze')
    while (item:=m.next_query()) is not None:need(m.observe(True,100,100),'baseline')
    r=m.finish()
    return dict(short=dict(coverage=[0,1],reason=w.closed,paid=0),
        quote_breach=dict(coverage=[0,1],paid=h.fee+h.time+h.over,deadline=4000,
          reason=h.closed,protected_state_unchanged=True),
        no_risk=dict(coverage=[1,1],extra=r['extra'],cost=r['fee']+r['time']))


def stochastic():
    # Compare a valid exogenous constant stream against a deliberate post-draw tariff switch.
    # Unit is 256 ticks. The second stream violates the assumption by construction.
    lo,hi,alt=10*256,40*256,11*256
    n=192
    # Count all fair 192-bit strings that cross the time-uniform penalty at least once.
    survived=Counter({0:1})
    for t in range(1,n+1):
        fresh=Counter()
        for u,num in survived.items():
            for step in (1,-1):
                if (u+step)*(hi-lo)<=p.penalty(t*(hi-lo)**2):fresh[u+step]+=num
        survived=fresh
    failures=(1<<n)-sum(survived.values())
    need(failures*20<=1<<n,'probability line')
    rng=Random(411002)
    adaptive=p.Ledger()
    deterministic=p.Ledger()
    total=floor=0
    for i in range(n):
        a=rng.randrange(2)
        if adaptive.reserve(lo,alt,0,0):
            # The unchosen comparator cost is made low after seeing the decision.
            actual_baseline=lo if a else hi
            actual=alt if a else actual_baseline
            total+=actual_baseline-actual
            adaptive.settle(actual,0,a,True,(lo,hi))
        if a and deterministic.reserve(lo,alt,0,0):
            floor+=lo-alt
            deterministic.settle(alt,0,True,False,(lo,hi))
    need(total< -p.BUDGET and adaptive.lower>total and floor>=-p.BUDGET,'exogeneity matters')
    return dict(fair_strings=1<<n,crossings=failures,broken_exogeneity=dict(gain=total,
        false_floor=adaptive.lower,deterministic_actual=floor,reserve=p.BUDGET))


if __name__=='__main__':
    print(json.dumps(dict(domain=exhaustive(),clocks=witness(),intervention=intervention(),
              stopping=refusal(),fair_bound=stochastic()),indent=1,sort_keys=True))
