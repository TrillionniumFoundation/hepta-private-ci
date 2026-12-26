"""Law-free sufficient certificate for equality of expected length in rounded conditional evaluation."""
from ..schedule import profiles,compare
from ...reproduce import require


def clock(node,t=0):
    a,children = node
    if not children:
        return t+1,()
    if len(children)==1:
        return clock(children[0],t+1)
    require(len(children)==3,"three outcomes")
    return t+1,tuple(clock(x,t+1) for x in children)


def ends(c):
    return {c[0]} if not c[1] else set().union(*(ends(x) for x in c[1]))


def certify(a,b):
    if a==b:
        return True
    if a[1] and b[1] and a[0]==b[0]:
        return all(certify(x,y) for x,y in zip(a[1],b[1],strict=True))
    return len(ends(a)|ends(b))==1


def choose(ctx,p,baseline,proposed):
    if baseline==proposed:
        return "same",baseline
    before,after = (profiles(ctx,p,x) for x in (baseline,proposed))
    q = compare(before,after)
    require(q["paid_more"]==0,"actual costs")
    if not q["cheaper"]:
        return "no_real_saving",baseline
    if q["earlier"] or not certify(clock(baseline),clock(proposed)):
        return "duration",baseline
    return "used",proposed
