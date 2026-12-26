"""Independent integer optimization for four equal groups with two paid positions each."""
from fractions import Fraction as F
from functools import lru_cache
import json
import sys
from .changes1115 import changes, need, HERE

D = 2**32
S = 10**16


@lru_cache(None)
def reward(m, upper):
    """Bounds on (1-exp(-m/160))/4 rounded outwards to a common grid."""
    need(0 <= m <= 160)
    t, total = F(-1,4), F(0)
    for n in range(1, 45+int(upper)):
        t *= F(-m,160*n)
        total += t
    den = 10**44
    return F(-(-total*den//1) if upper else total*den//1,den)


def paid(m, upper):
    return (7*reward(m,upper)+reward(19,upper))/8


def T(x):
    need(0 <= x < F(1,2))
    return x*(1-x)


@lru_cache(4096)
def value(p, t, upper):
    need(F(1,2)<=p<=1 and 0<=t<=1)
    a,b,d = [paid(m,upper) for m in (86,126,14)]
    w = reward(24,upper)
    low = (1-t)*((1-p)*b+p*d)+t*(p*a+(1-p)*d)
    high = p*b+(1-p)*d
    x = (18*w+17*low+high)/36
    y = (18*w+low+17*high)/36
    return T((T(x)+T(y))/2)


def score(p,k,upper,den=D):
    q,r = divmod(k,4)
    left = (4-r)*value(p,F(q,2*den),upper)
    right = r*value(p,F(q+1,2*den),upper) if r else 0
    return (left+right)/4


def ticket_max(lo,hi,den=D):
    need(F(1,2)<=lo<=hi<=1 and den>0)
    def sign(p):
        b = [paid(126,i) for i in (False,True)]
        a = [paid(86,i) for i in (False,True)]
        d = [paid(14,i) for i in (False,True)]
        # p*A - (1-p)*B, signed interval
        if p*(a[0]-d[1]) > (1-p)*(b[1]-d[0]):
            return 1
        need(p*(a[1]-d[0]) < (1-p)*(b[0]-d[1]))
        return -1

    def worst(k,u):
        return min(score(p,k,u,den) for p in (lo,hi))

    left,right = 0,8*den
    if sign(lo)==1:
        left = right
    elif sign(hi)==-1:
        right = left
    else:
        while right-left>1:
            k = (left+right)//2
            if score(lo,k,False,den)>score(hi,k,True,den):
                left = k
            else:
                need(score(lo,k,True,den)<score(hi,k,False,den))
                right = k
    best = max({left,right},key=lambda k:worst(k,False))
    for k in (best-1,best+1):
        if 0<=k<=8*den:
            need(worst(best,False)>worst(k,True))
    return best,worst(best,False),worst(best,True)


def reconcile(row):
    lo,hi = (F(p,100) for p in row["reliability_percent"])
    k,lower,upper = ticket_max(lo,hi)
    laws = row["balanced_law"]
    need(k==row["balanced_total"] and sum(n for n,_ in laws)==D)
    slots = [0]*4
    for n,counts in laws:
        need(type(n) is int and n>0 and len(counts)==4)
        for i,count in enumerate(counts):
            need(type(count) is int and 0<=count<=2)
            slots[i] += n*count
    need(max(slots)-min(slots)<=1 and sum(slots)==k)
    a,b = map(int,row["balanced_value"])
    need(a<=S*lower<=S*upper<=b and b-a<=1)
    return dict(percent=row["reliability_percent"],optimal_count=k,
                slots=slots,score_floor=a,score_ceil=b)


def tiny(document,replica):
    need(replica==document and replica["parameters"]==260032)
    before,after = (document[k] for k in ("original","rank_one"))
    need([r["tokens"] for r in before]==[200,23,18,24,34,182])
    need([r["tokens"] for r in before[1:]]==[r["tokens"] for r in after])
    for a,b in zip(before[1:],after,strict=True):
        need(a["max_absolute"]["key"]==b["max_absolute"]["key"])
    maxima = {k:max(v["max_absolute"][k] for v in before+after) for k in ("logit","key")}
    need(sum(v["tokens"] for v in before+after)==document["positions"]==762)
    need(all(0<=v<.001 for v in maxima.values()))
    return dict(positions=762,maxima=maxima)


def main(hepta,chain):
    refs = json.loads((HERE/"changes1238_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"cf5c24de")
    c,bridge = changes(chain,refs["chain"],"428c912e")
    need(not bridge)
    def read(k,name):
        result, = [r for (key,p),r in data.items() if key==k and p.endswith("/"+name+".json")]
        return result
    table = read("ce3f7c61","reliability_v1")
    need(table["tickets"]==D and int(table["denominator"])==S)
    return dict(hepta=h,chain=c,tickets=[reconcile(v) for v in table["trials"]],
                tiny=tiny(read("941570b1","tiny_verify"),json.loads((HERE/"observed1238.json").read_bytes())))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
