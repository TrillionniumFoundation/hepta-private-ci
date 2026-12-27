"""Supremum radius for a score promise, including open binary64 boundaries."""
from robust import *


def widest(items,ok,threshold,domain):
    x,y=domain
    best=None
    for L,R in runs(items,ok,threshold):
        previous=at(L-1);following=at(R+1)
        left=max(previous,x);right=min(following,y)
        if left>right:continue
        A=max(L,ceil_word(x));B=min(R,floor_word(y))
        if A>B:continue
        mid=(left+right)/2
        for requested in (floor_word(mid),ceil_word(mid)):
            k=max(A,min(B,requested));centre=at(k)
            limit=min(centre-left,right-centre)
            included=centre-limit>previous and centre+limit<following
            if limit<0 or (limit==0 and not included):continue
            witness=limit,included,k
            if best is None or witness>best:best=witness
    if best is None:return None
    r,closed,k=best
    assert r>=0
    # Independently check the attaining point and every competing block via
    # directed rounding. A larger radius cannot fit even at the real midpoint.
    possible=[p for block in runs(items,ok,threshold)if (p:=shrink(block,domain,r))]
    assert bool(possible)==closed
    if closed:assert any(a<=k<=b for a,b in possible)
    r2=r+F(1,2**1100)
    assert not any(shrink(block,domain,r2)for block in runs(items,ok,threshold))
    if r>0:
        assert any(shrink(block,domain,r-F(1,2**1100))for block in runs(items,ok,threshold))
    return dict(supremum=float(r),exact=str(r),included=closed,centre=k)


def tolerance(items,bias,unit,anchor):
    base=locate(items,bias)
    masks=local_protection(items,base,anchor)
    domain=at(bias)-1,at(bias)+1
    rows={}
    for name,approved in masks.items():
        eligible=[q for q,good in zip(items,approved,strict=True)
                  if good and q.lo<=floor_word(domain[1])and q.hi>=ceil_word(domain[0])]
        if not eligible:continue
        peak=max(q.val.J for q in eligible)
        line={}
        for tag,value in [('optimal',peak),('positive',base.val.J+1),('safe',base.val.J)]:
            row=widest(items,approved,value,domain)
            if row is not None:
                k=row.pop('centre')
                row['shift']=float(at(k)-at(bias))
                row['gain']=(locate(items,k).val.J-base.val.J)/unit
            line[tag]=row
        rows[name]=line
    return rows
