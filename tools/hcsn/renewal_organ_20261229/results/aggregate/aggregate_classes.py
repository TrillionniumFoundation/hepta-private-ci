"""Sharp fixed-class conditional ambiguity and small class mixture shift thresholds."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from aggregate_core import F,check,emit,COST,LIMIT,FX,POINTS,frozen,avg,probabilities,point

def limits(row):
    n=row['counts']
    diff=[a-b for a,b in zip(row['new'],row['old'])]
    lo=[max(0,-d) for d in diff]
    hi=[min(b,m-a) for a,b,m in zip(row['new'],row['old'],n)]
    residual=row['losses']-sum(lo)
    check(0<=residual<=sum(hi)-sum(lo),'joint residual')
    return n,diff,lo,hi,residual

def transport(row,p,upper):
    n,d,lo,hi,remaining=limits(row)
    l=lo[:]
    for j in sorted(range(10),key=lambda j:p[j]/n[j],reverse=upper):
        u=min(remaining,hi[j]-l[j])
        l[j]+=u
        remaining-=u
    w=[a+b for a,b in zip(d,l)]
    check(sum(w)==row['wins'] and sum(l)==row['losses'],'paired total')
    check(all(0<=w[i]<=row['new'][i] and 0<=l[i]<=row['old'][i]
              and row['new'][i]-w[i]==row['old'][i]-l[i] and row['new'][i]+l[i]<=n[i] for i in range(10)),
              'pair class counts')
    wp=sum(x*u/m for x,u,m in zip(p,w,n))
    lp=sum(x*u/m for x,u,m in zip(p,l,n))
    return dict(stats=point(wp,lp),wins=w,losses=l)
def one(row):
    n,d,lo,hi,remaining=limits(row)
    p=tuple(F(t,row['n']) for t in n)
    r=min(p)
    nominal=point(*probabilities(row)[:2])
    worst_by_measure={}
    curves={}
    for i in range(10):
        for j in range(10):
            if i==j:continue
            target=tuple(q+r*((t==i)-(t==j)) for t,q in enumerate(p))
            bad=transport(row,target,True)
            for key in ['raw_fee_break_even','linear_fee_floor','loss_rate']:
                sign=-1 if key=='loss_rate' else 1
                slope=sign*(nominal[key]-bad['stats'][key])/r
                if key not in worst_by_measure or slope>worst_by_measure[key]['slope']:
                    margin=LIMIT-nominal[key] if key=='loss_rate' else nominal[key]-COST
                    critical=F(0) if margin<=0 else (margin/slope if slope>0 and margin<=r*slope else None)
                    worst_by_measure[key]=dict(slope=slope,receiver=i,donor=j,strict_limit=critical,
                                           at_two_percent=nominal[key]-sign*slope*F(1,50))
    chosen=worst_by_measure['linear_fee_floor']
    for eps in [F(1,100),F(1,50),F(1,20)]:
        target=tuple(q+eps*((t==chosen['receiver'])-(t==chosen['donor']))for t,q in enumerate(p))
        curves[str(eps)]=[transport(row,target,upper)for upper in [True,False]]
    return dict(changes=d,loss_min=[max(t,row['losses']-sum(hi)+hi[i])for i,t in enumerate(lo)],
            loss_max=[min(t,lo[i]+remaining)for i,t in enumerate(hi)],valid_through=r,
            worst=worst_by_measure,example_fixed_shift=curves)

if __name__=='__main__':
    emit({k:one(r) for k,r in frozen().items() if 'counts'in r})
