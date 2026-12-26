"""Enumerate every paired 12-person resample for D versus S on GRID panels 6 and 7.

Only the multiplicities are integer-exact. Evaluations use the published floating totals.
"""
from collections import Counter
import hashlib
from itertools import combinations, islice, product
import json
from math import comb, factorial
from pathlib import Path

import numpy as np
import reprice_check as portable


PINS={6:"384313d8483b3e8c835dbd430677761bd35dd76cd48da31512357ace8c4bc4d9",
      7:"9501988940b1c1730d4c65c91ad31eb8efece7aa72eba9c411dc71730fd136fe"}
HERE=Path(__file__).resolve().parent
LEVELS=((1,60),(1,40),(1,20),(1,2),(39,40))


def blocks(n,size=16384):
    # The n-1 separator indices among n items and n-1 separators.
    cuts=combinations(range(2*n-1),n-1)
    fac=np.array([factorial(i) for i in range(n+1)],np.int64)
    while part:=list(islice(cuts,size)):
        m=np.diff(np.asarray(part,np.int64),axis=1,prepend=-1,append=2*n-1)-1
        d=fac[m].prod(1)
        if (m<0).any() or (m.sum(1)!=n).any() or (fac[n]%d!=0).any():
            raise ArithmeticError("multinomial")
        yield m,fac[n]//d


def quantiles(x,w):
    order=np.argsort(x)
    cum=np.cumsum(w[order])
    levels={}
    for p,q in LEVELS:
        k,r=divmod((int(cum[-1])-1)*p,q)
        lo,hi=x[order[np.searchsorted(cum,[k+1,k+2])]]
        levels[f"{p}/{q}"]=float(lo+(hi-lo)*r/q)
    return levels


def tiny():
    # Direct enumeration of ordered draws validates weights, batching and interpolation.
    for n in range(2,6):
        brute=Counter(tuple(j.count(i) for i in range(n)) for j in product(range(n),repeat=n))
        compact={tuple(row):int(k) for m,w in blocks(n,7) for row,k in zip(m,w)}
        if compact!=brute:
            raise ArithmeticError("small law")
        x=np.array([sum((j+2)*v*v for j,v in enumerate(row)) for row in compact],float)
        w=np.array(list(compact.values()),np.int64)
        y=np.quantile(np.repeat(x,w),[p/q for p,q in LEVELS],method="linear")
        np.testing.assert_allclose(y,list(quantiles(x,w).values()),rtol=0,atol=1.e-11)


def evaluate(number):
    source=(HERE/f"panel{number}_v1.json").read_bytes()
    if hashlib.sha256(source).hexdigest()!=PINS[number]:
        raise ValueError("aggregate changed")
    panel=json.loads(source)
    portable.verify(panel)
    result=json.loads((HERE/portable.RESULT[number]).read_bytes())
    orig=result["contrasts"]["D-S"]
    n=np.asarray(panel["counts"],np.int64)
    rows=np.asarray(panel["rows"],float)
    arms=[(rows[plan["S"]],rows[plan["D"]]) for plan in panel["plans"].values()]
    if any(np.any(a[:,4:]!=b[:,4:]) for a,b in arms):
        raise ValueError("other groups do not cancel")
    errors=[]
    def compare(m):
        cells=m@n[:,:4]
        size=cells.sum(1)
        total=m@n.sum(1)
        if (size<=0).any():
            raise ValueError("empty initial group")
        delta=np.zeros(len(m))
        for a,b in arms:
            s=m@a[:,:4]
            d=m@(b[:,:4]-a[:,:4])
            mu=s/np.maximum(cells,1)
            h=np.sum(s*(1-mu),axis=1)/size
            step=np.sum(d*(1-2*mu-d/np.maximum(cells,1)),axis=1)/size
            delta+=size/total*step*(1-2*h-step)
        return delta/len(arms)
    chunks=[]
    masses=[]
    support=np.zeros((13,2),np.int64)
    near=0
    nearest=np.inf
    for m,w in blocks(12):
        value=compare(m)
        selected=m[::64]
        count=selected@n
        check=np.mean([portable.value(count,selected@b)-portable.value(count,selected@a)
                       for a,b in arms],axis=0)
        errors.extend(abs(check-value[::64]))
        present=(m>0).sum(1)
        np.add.at(support[:,0],present,w)
        np.add.at(support[:,1],present,w*(value<=0))
        near+=int(w[abs(value)<1.e-12].sum())
        nearest=min(nearest,float(abs(value).min()))
        chunks.append(value)
        masses.append(w)
    delta=np.concatenate(chunks)
    weights=np.concatenate(masses)
    mass=int(weights.sum())
    # With s named participants the surjection count follows by inclusion-exclusion.
    for s in range(1,13):
        true=comb(12,s)*sum((-1)**(s-k)*comb(s,k)*k**12 for k in range(s+1))
        if true!=support[s,0]:
            raise ArithmeticError("support count")
    if mass!=12**12 or len(delta)!=comb(23,11) or not np.isfinite(delta).all():
        raise ArithmeticError("law")
    y=float(compare(np.ones((1,12),np.int64))[0])
    errors.append(abs(y-orig["delta"]))
    if max(errors)>2.e-13 or not np.isfinite(errors).all():
        raise ArithmeticError("value")
    base=float(np.average(delta,weights=weights))
    qs=quantiles(delta,weights)
    q=qs["1/60" if number==6 else "1/20"]
    fail=int(weights[delta<=0].sum())
    if fail!=support[:,1].sum() or (q>0)!=orig["passed"]:
        raise ArithmeticError("reconcile inference")
    return dict(panel=number,pin=PINS[number],compositions=len(delta),ordered=mass,
                full=y,weighted_mean=base,sd=float(np.sqrt(np.average((delta-base)**2,weights=weights))),
                nonpositive=fail,proportion=fail/mass,below_1e_minus12_abs=near,smallest_abs=nearest,
                by_distinct=support.tolist(),quantiles=qs,locked_sample=orig["lower"],
                full_law_lower=q,passed=q>0,crosschecks=len(errors),max_discrepancy=float(max(errors)))


if __name__=="__main__":
    tiny()
    print(json.dumps(dict(panels=[evaluate(n) for n in (6,7)],small_ordered_checks=[2,3,4,5]),
                     indent=2,sort_keys=True,allow_nan=False))
