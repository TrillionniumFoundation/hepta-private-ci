"""Exact one-step sensitivity to externally specified miss costs, using outward rational bounds."""
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
S=10**32


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def root(x):
    x=F(x)
    require(x>=0,"negative root")
    u=isqrt(S*S*x.numerator//x.denominator)
    return F(u,S),F(u+1,S)


def law(panel,arm):
    c=panel["counts"][arm]
    n=panel["inside"]+panel["outside"]
    w=F(c["wrong"]+c["outside_false"],n)
    m=F(c["miss"],n)
    require(0<=w<=w+m<=1,"probabilities")
    return w,m


def stats(p,k):
    w,m=p
    u=w+m*k
    variance=w+m*k*k-u*u
    return u,variance


def cost(p,k,beta):
    u,v=stats(p,k)
    lo,hi=root(1+v)
    return ((u+beta*(lo-1))/2,(u+beta*(hi-1))/2)


def diff(a,b,k,beta):
    x,y=cost(a,k,beta)
    u,v=cost(b,k,beta)
    return u-y,v-x


def derivative(p,lo,hi,beta):
    # r' = m/2 (1+ beta*(k-mu)/sqrt(1+var)).
    w,m=p
    # mu and the second raw moment increase, so use cross-endpoints.
    upper=w+m*hi**2-(w+m*lo)**2
    lower=max(0,w+m*lo**2-(w+m*hi)**2)
    values=[((1-m)*k-w)/d for k in (lo,hi) for d in (root(1+lower)[0],root(1+upper)[1])]
    return m*(1+beta*min(values))/2,m*(1+beta*max(values))/2


def slope_bounds(a,b,n=128):
    low,high=[],[]
    for i in range(n):
        for beta in (0,1):
            x,y=derivative(a,F(i,n),F(i+1,n),beta)
            u,v=derivative(b,F(i,n),F(i+1,n),beta)
            low.append(u-y)
            high.append(v-x)
    return min(low),max(high)


def enclose(bounds):
    return [x.numerator*10**12//x.denominator if i==0 else
            -((-x.numerator*10**12)//x.denominator) for i,x in enumerate(bounds)]


def cross(a,b,beta):
    left,right=F(0),F(1)
    require(diff(a,b,left,beta)[1]<0 and diff(a,b,right,beta)[0]>0,"endpoints")
    if beta==0:
        exact=(a[0]-b[0])/(b[1]-a[1])
        return exact,exact
    for _ in range(55):
        mid=(left+right)/2
        lo,hi=diff(a,b,mid,beta)
        if hi<0:
            left=mid
        elif lo>0:
            right=mid
        else:
            raise ArithmeticError("raise root precision")
    return left,right


def evaluate(panel):
    a,b=[law(panel,k) for k in ("original","joint")]
    lo,hi=slope_bounds(a,b)
    tests={}
    for k in (F(0),F(1,4),F(1,2),F(1)):
        bounds=[diff(a,b,k,beta) for beta in (0,1)]
        low=min(x[0] for x in bounds)
        high=max(x[1] for x in bounds)
        # P04, c=1/2, M=1, delta=1, beta<=1, two possible actions, no immediate cost change.
        guaranteed=max(F(0),low,-high)*F(2,3)
        tests[str(k)]=dict(delta=enclose((low,high)),strict_tv_radius=guaranteed.numerator*10**12//guaranteed.denominator)
    if lo>0:
        roots={str(beta):enclose(cross(a,b,beta)) for beta in (0,1)}
        # This pair of endpoint brackets also bounds every root for beta in [0,1].
        mode="unique_sign_change"
    else:
        require(b[0]<a[0] and b[0]+b[1]<a[0]+a[1],"no first-order dominance")
        require(hi<0 and tests["0"]["delta"][1]<0,"dominance verification")
        roots=None
        mode="lower_loss_for_all"
    return dict(original=list(map(str,a)),child=list(map(str,b)),slope=enclose((lo,hi)),
                mode=mode,roots=roots,tests=tests)


def run():
    raw=(HERE/"role_intent_results.json").read_bytes()
    panels=json.loads(raw)["panels"]
    return dict(results_sha=sha256(raw).hexdigest(),scale=10**12,source="db55ef2e792dd03a86b890ce6ad3e177fbaa083f",
                panel={k:evaluate(v) for k,v in panels.items()},admission=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
