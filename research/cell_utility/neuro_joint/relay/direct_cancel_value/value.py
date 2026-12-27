"""Value of one read under a fixed conditional product model."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_read.task import order
from ..direct_cancel_cells.model import probabilities,evaluate,loss,LABELS

PRICES = ("0","1/100","1/20","1/10")
FIXED = ("none","period_none","early","late","shuffle","depart","value","period_early")
RULES = FIXED+tuple(name+"@"+v for name in ("early","value") for v in PRICES)


def other_terms(values):
    """All leave-one-out products. Avoid division even at a zero marginal."""
    a = [F(1)]
    for x in values:
        a.append(a[-1]*x)
    product = a.pop()
    b = F(1)
    for j in reversed(range(len(a))):
        a[j] *= b
        b *= values[j]
    return product,a


def gains(base,legs):
    check(legs and all(min(v)>=0 and sum(v)==1 for v in legs),"leg distribution")
    p,other_s = other_terms([n+c for d,n,c in legs])
    q,other_n = other_terms([n for d,n,c in legs])
    if base:
        q = F(0)
    ans = []
    for i,(d,n,c) in enumerate(legs):
        ans.append(2*((p-q)*other_s[i]*d + q*other_n[i]*(1-n)))
    return tuple(ans)


def posterior(base,others,observed):
    if observed==0:
        return F(1),F(0),F(0)
    p,q = F(1),F(int(not base and observed!=2))
    for d,n,c in others:
        p *= n+c
        q *= n
    return 1-p,q,p-q


def verify(base,legs,prior,predicted):
    uncertainty = sum(p*loss(prior,k) for k,p in zip(LABELS,prior,strict=True))
    for i,row in enumerate(legs):
        next_value = F(0)
        marginal = [F(0)]*3
        for v,weight in enumerate(row):
            out = posterior(base,legs[:i]+legs[i+1:],v)
            for j,p in enumerate(out):
                next_value += weight*p*loss(out,LABELS[j])
                marginal[j] += weight*p
        check(tuple(marginal)==prior,"marginal")
        check(predicted[i]==uncertainty-next_value and predicted[i]>=0,"value identity")


def choose(case,live,rule,check_all=False):
    base,keys = case.base,case.keys
    days = tuple(day for _,day in keys)
    before = evaluate(base,days,None,live)
    legs = tuple(probabilities(day,live) for day in days)
    values = gains(base,legs)
    if check_all:
        verify(base,legs,before,values)
    name,_,price = rule.partition("@")
    if name in ("none","period_none"):
        return None,before,F(0)
    if name in ("early","period_early"):
        k = min(range(len(days)),key=days.__getitem__)
    elif name=="late":
        k = max(range(len(days)),key=days.__getitem__)
    elif name=="shuffle":
        k = keys.index(order(keys,"shuffle",{})[0])
    elif name=="depart":
        k = max(range(len(days)),key=lambda i:legs[i][0])
    else:
        check(name=="value","policy")
        k = max(range(len(days)),key=values.__getitem__)
    if price and values[k]<=F(price):
        return None,before,F(0)
    return k,before,values[k]
