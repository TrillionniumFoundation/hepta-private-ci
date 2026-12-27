"""Effect floors by inverting log wealth with the upper secant of the shift penalty."""
from fractions import Fraction as F
import json

from fremont_reference import recorded
from scale_audit import check

G = 10**8
SCALE = 10**12
CASES = {"iid":(F("1.526"),F("1.1825"),11),"ood":(F("2.051"),F("1.11"),25),
         "pooled":(F("2.051"),F("1.17625"),25)}


def upper(x):
    # log x = 2 * atanh(z). For z < 0 truncation is already an upper bound.
    z = (x-1)/(x+1)
    check(-1<z<1)
    p = 2*sum(z**i/i for i in range(1,48,2))
    if z>0:
        p += 2*z**49/(49*(1-z*z))
    return p


def floor(n,v,k,D,b,B):
    m = F(v,G)
    check(m>=k and 0<b<D<B)
    left,right = upper(F(b,D)),upper(F(B,D))
    check(left<0<m/n<=right)
    w = (m-n*left)/(right-left)
    check(0<w<=n)
    mass = (n-w)+w*b/B
    d = b*(m-k)/(mass+m-k)
    check(0<=d<b and d>=b*(m-k)/(n+m-k))
    check(d*((n-w)/(b-d)+w/(B-d))<=d*mass/(b-d)==m-k)
    return d


def study(stem,k):
    source = recorded("strong_receipt.json" if stem=="strong" else "pairlog_result.json")
    old = recorded(stem+"_effect.json")
    t = source["prefixes"][-1]
    check(t["passed"] and old["passed"] and old["units"]==SCALE)
    n = t["pairs"]
    check(n==old["stages"][-1]["pairs"])
    report = {}
    for law,cert in t["cert"].items():
        for name,r in cert["groups"].items():
            T,a,D = CASES[name]
            check(a*G==r["child"])
            # True Y, including the unknown minimizer of the parent risk.
            supports = [(5,5-1-T,5+1+T),(8,F(2),F(14)),
                        (D,D-1-a-20*(T-a),D+19+20*T-a)]
            m,c,u = [floor(n,v,k,*limits) for v,limits in zip(r["log_lower"],supports,strict=True)]
            j = m+u/4+c/100
            raw = [m,u,c,j]
            group = name+"/"+law
            bounds = [x*SCALE//1 for x in raw]
            previous = old["stages"][-1]["lower"][group]
            check(all(x>=y for x,y in zip(bounds,previous,strict=True)))
            # Under a TV shift of the world law. Rollout conditionals and support stay fixed.
            sensitivity = [2*(1+T),40*(1+T),12,12*(1+T)+F(12,100)]
            tv = [x*SCALE//d for x,d in zip(raw,sensitivity,strict=True)]
            report[group] = dict(floors=bounds,previous=previous,TV=tv)
    check(len(report)==6)
    return dict(pairs=n,threshold=k,groups=report,
                minimum=[min(row["floors"][i] for row in report.values()) for i in range(4)],
                all_component_TV=min(min(row["TV"][:3]) for row in report.values()),
                all_utility_TV=min(row["TV"][3] for row in report.values()))


if __name__=="__main__":
    print(json.dumps(dict(scale=SCALE,labels=["mean","risk_reduction","calls_reduction","J"],
                          plain=study("pairlog",6),matched=study("strong",11)),sort_keys=True,indent=2))
