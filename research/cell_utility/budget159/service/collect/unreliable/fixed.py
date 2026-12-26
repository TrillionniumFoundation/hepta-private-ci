"""Minimum loss risk of a stationary fee filter with a specified speed."""
from .excursions import F,check,FULL,B,OWNERS,error_mass,MASS,D,lower,upper,tails,CAP,PILOT,cantelli
from ...support import counts,margin,TOTAL

def cost(c,f,w):
    return (1+F(5*w,B))*c+F(f,100-f)*(48+6*c)


def menu(w=516):
    return sorted((cost(c,f,w),c,f,k) for c,f,k in counts() if margin(c,f,FULL)>0)


def summary(rows):
    n=sum((100-f)*v for _,c,f,v in rows)
    failed=sum(f*v for _,c,f,v in rows)
    cmean=F(sum((100-f)*v*c for _,c,f,v in rows),n)
    cvar=F(sum((100-f)*v*c*c for _,c,f,v in rows),n)-cmean*cmean
    fee=F(sum(f*v*(48+6*c) for _,c,f,v in rows),n)
    feevar=F(sum(f*v*(48+6*c)**2 for _,c,f,v in rows),n)+fee*fee
    return ((752-cmean-fee,cvar+feevar),(-4848-6*cmean-fee,36*cvar+feevar),
            F(n,100*TOTAL),F(failed,n+failed))


def knapsack(items,n):
    # Min cost of n units, fractional final type, dual lower bound at clearing price.
    got=loss=0
    for price,size in sorted(items):
        take=min(size,n-got)
        got+=take
        loss+=take*price
        if got==n:
            check(loss==price*n+sum(v*min(0,p-price) for p,v in items))
            return loss/n
    raise ValueError("insufficient supply")


def envelope(arrivals):
    rows=menu()
    rate=F(B,arrivals)
    n=100*TOTAL*rate
    r=-knapsack([(-F(f,100-f),k*(100-f)) for _,c,f,k in rows],n)
    failure=r/(1+r)
    check(len(rows)==116 and all(14<=c<=78 and (not f or c<=53) for _,c,f,k in rows))
    check(not any(error_mass()[1001:]))
    # Bound the cost gap and variance simultaneously.
    lower_sum=0
    first=None
    for w,x in enumerate(error_mass()):
        if not x or w<480:
            continue
        minimum=knapsack([(cost(c,f,w),k*(100-f)) for _,c,f,k in rows],n)
        threshold=752-F(5600*w,B)
        beta=1+F(5*w,B)
        if minimum<=threshold:
            continue
        if first is None:
            first=w
        minimum=max(minimum,28*beta-threshold)
        variance_scale=max((B+35*w)*64/beta,B*(max(48+6*c for _,c,f,k in rows if f)+r*(48+6*53)))
        variance=variance_scale*(minimum-14*beta)
        lower_sum+=x*lower(cantelli(B*(threshold-minimum),variance)[0])
    crowded=tails(39999,summary(rows)[2],B-1)[0][1]
    late=tails(B+1000,failure,1000)[0][1]
    short=1-tails((OWNERS-1)*PILOT,FULL,119)[0][0]
    over=1-tails(CAP,rate,B-1)[0][0]
    individual=F(lower_sum,MASS*D)-crowded-late
    check(individual>0)
    joint=1-(1-individual)**OWNERS-short-OWNERS*over
    return dict(arrivals=arrivals,bottom=str(rate),failure_upper=upper(failure),
                first=first,crowded_upper=upper(crowded),late_upper=upper(late),
                short_upper=upper(short),over_upper=upper(over),
                individual_lower=lower(individual),joint_lower=lower(joint))


if __name__=="__main__":
    import json
    print(json.dumps(envelope(220000),indent=2,sort_keys=True))
