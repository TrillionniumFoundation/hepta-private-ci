"""Integrate finite train counts, private feedback and simulated task responses exactly."""
from collections import Counter
from fractions import Fraction as F
from math import comb

from . import moments as m,menu as u


def profile_scores(selector,endpoints):
    return tuple(tuple(tuple(sum(int(endpoints[i,j,k,g]) for i,j in enumerate(profile))
                             for g in range(len(u.FIELDS))) for k in range(2))
                 for profile in selector.profiles)


def tasks(selector,profiles,samples,target,denominator,depth,method):
    """Each prediction sees only permitted history. Common denominator retained until export."""
    mu=m.truth(target)
    total=[F(0)]*len(u.FIELDS)
    for k in range(depth+1):
        plus,minus=m.history(mu,depth,k)
        choices=Counter()
        if method=="oracle":
            choices[selector.index(plus/(plus+minus))]=1
            scale=1
        elif method=="local":
            choices[selector.index(F(k+1,depth+2))]=1
            scale=1
        elif method=="last":
            if not depth:
                choices[selector.index(F(1,2))]=1
                scale=1
            else:
                choices[selector.index(F(0))]+=depth-k
                choices[selector.index(F(1))]+=k
                scale=depth
        elif method in ("ignore","always"):
            choices[selector.blind if method=="ignore" else selector.index(F(1))]=1
            scale=1
        else:
            pairs,scale=samples
            for state,count in pairs:
                if method=="pair":
                    p=m.posterior(m.fit(state),depth,k)
                elif method=="pooled":
                    p=(1+m.fit(state)[1])/2
                else:
                    m.check(method=="single")
                    p=state
                choices[selector.index(p)]+=count
        m.check(sum(choices.values())==scale)
        for j in range(len(total)):
            for h,freq in enumerate((plus,minus)):
                total[j]+=freq*F(sum(profiles[i][h][j]*count for i,count in choices.items()),
                                   scale*denominator)
    ok,coverage,error,cost=total
    m.check(0<=ok<=coverage<=1 and ok+error<=coverage and 0<=cost<=2)
    net=ok-error-(1-coverage+cost)/10
    return dict(zip((*u.FIELDS,"net"),(*total,net),strict=True))


def first_sign_only(name,n):
    probability=(1+m.truth(name)[1])/2
    x=probability.numerator
    den=probability.denominator
    pairs=tuple((F(j+1,n+2),comb(n,j)*x**j*(den-x)**(n-j)) for j in range(n+1))
    m.check(sum(count for _,count in pairs)==den**n)
    return pairs,den**n


def numeric(row):
    return {k:float(v) for k,v in row.items()}


def panel(selector,profiles,train,target,denom):
    def score(samples,d,method):
        return tasks(selector,profiles,samples,target,denom,d,method)
    controls={name:[score(None,d,name) for d in m.DEPTHS]
              for name in ("ignore","always","last","local","oracle")}
    controls["single"]=[score(first_sign_only(train,64),0,"single")]*4
    controls["pooled"]=[score(m.sample(train,64),0,"pooled")]*4
    controls["duplicate"]=[score(m.sample(train,64,True),d,"pair") for d in m.DEPTHS]
    results={}
    for n in m.SIZES:
        results[n]=[score(m.sample(train,n),d,"pair") for d in m.DEPTHS]
    for row in [*controls.values(),*results.values()]:
        m.check(all(z["net"]<=x["net"] for z,x in zip(row,controls["oracle"],strict=True)))
    primary=results[64][3]
    required=("ignore","single","last","duplicate")
    checks={k:primary["net"]>controls[k][3]["net"] for k in required}
    checks["near_optimal"]=controls["oracle"][3]["net"]-primary["net"]<=F(1,100)
    checks["risk"]=primary["wrong_proposal"]<=F(1,50)
    falls={str(d):[n for n in m.SIZES[1:] if results[n][d]["net"]<results[n//2][d]["net"]]
           for d in m.DEPTHS}
    return dict(checks=checks,passes=all(checks.values()),decreases=falls,
                added_label=[float(results[64][i]["net"]-results[64][i-1]["net"]) for i in (1,2,3)],
                exact_net=str(primary["net"]),oracle_gap=float(controls["oracle"][3]["net"]-primary["net"]),
                estimates={str(n):list(map(numeric,row)) for n,row in results.items()},
                controls={k:list(map(numeric,row)) for k,row in controls.items()})
