"""Amortized CPU charges, outside utility or inside terminal net reward."""
from prior import F,np


def mean_tail(values):
    """Equal-weight schedules. Exact upper 1/20 tail with a split boundary atom."""
    n=len(values)
    need=n
    total=0
    for x in sorted(values,reverse=True):
        take=min(need,20)
        total+=take*x
        need-=take
        if not need:
            break
    return F(sum(values),n),F(total,n)


def floor_rate(q):
    return int(q*10**10//1)/10**10


def guaranteed(nanos,gains):
    assert len(nanos)==len(gains) and all(t>0 for t in nanos)
    win=sum(gains,F(0))/len(gains)
    mean,tail=mean_tail(nanos)
    mean/=10**9
    tail/=10**9
    assert mean<=tail<=20*mean
    return dict(gain_floor=float(win),mean_s=float(mean),tail_s=float(tail),
        outside=floor_rate(win/mean),inside=floor_rate(win/(mean+tail/4)),
        crude=floor_rate(win/(6*mean)))


def observed(nanos,items,reference):
    """Numerical break-even by reordering all terminal losses after each charge."""
    clock=np.asarray(nanos,dtype=float)*1.e-9
    n=len(clock)
    mu=np.mean([a[0]-.01*a[3] for a,loss in items])
    data=[(x,p/n,clock[j]) for j,(_,table) in enumerate(items) for x,p in table.items() if p>0]
    values,prob,cost=np.asarray(data).T
    assert abs(prob.sum()-1)<1.e-10
    def diff(price):
        losses=values+price*cost
        order=np.argsort(losses)[::-1]
        cut=np.minimum(.05,np.cumsum(prob[order]))
        cv=20*float(np.diff(cut,prepend=0.)@losses[order])
        return float(mu-price*clock.mean()-cv/4-reference)
    gain=diff(0.)
    assert gain>=-1.e-10
    outside=max(0.,gain/clock.mean())
    lo,hi=0.,outside+1.e-10
    assert diff(hi)<=1.e-10
    for _ in range(52):
        m=(lo+hi)/2
        if diff(m)>0:
            lo=m
        else:
            hi=m
    return dict(gain=float(gain),outside=float(outside),inside=(lo+hi)/2)
