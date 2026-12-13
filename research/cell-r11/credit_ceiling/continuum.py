"""All nonnegative inverse temperatures of pooled credit, with exact 10^-13 majority ties.

The proof only uses integer polynomial signs and rational root intervals. A gap between
root intervals is a region where all decisions are determined. Inside overlapping
intervals relax only the ambiguous comparisons in favor of the selector.
"""
from replay import *
from math import comb,log,log1p
from fractions import Fraction
from functools import lru_cache

DEN=10**13


def polynomial(record, logs):
    series,window=record[:2]
    mem=logs[series*6+window-1]
    prior=mem[5:17]
    vote=record[7:19]
    major=int(record[5])
    powers=prior.max()-prior
    coeff=[0]*(int(powers.max())+1)
    for e,v in zip(powers,vote):
        coeff[int(e)]+=DEN*int(v)+major
    assert coeff[0] and coeff[-1] and sum(coeff)
    return tuple(coeff),max(int(mem[4]),1)


@lru_cache(maxsize=None)
def roots(coeff):
    """Return disjoint dyadic boxes outside which the sign is proved constant.

    Local coefficients q satisfy Q(u)=(1+u)^d P(u/(1+u)). One strict sign suffices
    when all other coefficients are weakly aligned. No root-finding library involved.
    """
    d=len(coeff)-1
    q0=tuple(sum(v*comb(d-j,i-j) for j,v in enumerate(coeff[:i+1])) for i in range(d+1))
    uncertain=[]
    def split(q,k,depth):
        if min(q)>=0 or max(q)<=0:
            return
        if depth==108:
            uncertain.append((Fraction(k,1<<depth),Fraction(k+1,1<<depth),q[0],q[-1]))
            return
        # x = u/(2+2u),  x = (1+2u)/(2+2u) respectively.
        a=[sum(q[i]*comb(d-i,j-i) for i in range(j+1))<<(d-j) for j in range(d+1)]
        b=[sum(q[i]*comb(i,j) for i in range(j,d+1))<<j for j in range(d+1)]
        assert a[-1]==b[0]
        # For these archived polynomials there are no exactly dyadic interior roots.
        assert a[-1]!=0
        split(a,2*k,depth+1)
        split(b,2*k+1,depth+1)
    split(q0,0,0)
    return tuple((lo,hi,int(left*right<0))for lo,hi,left,right in uncertain)


def events(a,l):
    todo=[]
    start=[]
    end=[]
    for i,row in enumerate(a):
        coeff,m=polynomial(row,l)
        left=1 if coeff[0]>0 else -1
        right=1 if sum(coeff)>0 else -1
        start.append(left)
        end.append(right)
        for lo,hi,mult in roots(coeff):
            todo.append((lo**m,hi**m,i,mult))
    # Sort in u=exp(-rate). Identical transitions of the same vote polynomial
    # are tied together. All overlapping intervals are kept conservative.
    todo.sort()
    groups=[]
    for lo,hi,i,mult in todo:
        if not groups or lo>groups[-1][1]:
            groups.append([lo,hi,[]])
        else:
            groups[-1][1]=max(groups[-1][1],hi)
        groups[-1][2].append((i,mult))
    return np.array(start),np.array(end),groups


def solution(a,l):
    start,end,groups=events(a,l)
    n=len(a)
    g=a[:,1]
    y=a[:,4]
    reset=a[:,19]
    meta=a[:,20]
    baseline=np.array([np.sum((meta==y)&(g==j))-np.sum((reset==y)&(g==j)) for j in range(1,7)])
    targets=np.maximum(0,baseline[3:])+12
    limits=[72+max(0,int(sum(baseline))),*targets.tolist()]
    def net(act):
        d=(act==y).astype(int)-(reset==y)
        arr=np.bincount(g,weights=d,minlength=7).astype(int)[1:]
        return np.array([arr.sum(),*arr])
    assert np.array_equal(end,reset)
    active=start.copy()
    achieved=[];upper=[];speeds=[]
    left=Fraction(0)
    overlap=0
    total=0
    for lo,hi,indices in groups:
        assert lo>left
        achieved.append(net(active))
        u=(left+lo)/2
        speeds.append(-log1p(float(u-1)) if u>Fraction(1,2) else log(u.denominator)-log(u.numerator))
        outcome=active.copy()
        bad=set()
        by_shape={}
        for i,mult in indices:
            assert i not in bad
            bad.add(i)
            if mult%2: active[i]*=-1
            # Relax each uncertain action independently, giving correct labels
            # at exact ties as well as all potential intermediate combinations.
            outcome[i]=y[i]
            by_shape[polynomial(a[i],l)]=True
        if len(indices)>1:
            overlap+=1
        total+=len(indices)
        upper.append(net(outcome))
        left=hi
    assert np.array_equal(active,end)
    achieved.append(net(active))
    speeds.append(0.)
    if not upper:
        upper.append(net(active))
    lower=np.stack(achieved)
    higher=np.vstack([lower,upper])
    # Joint margin already subtracts the correct per-window stronger baseline.
    ids=[0,4,5,6]
    result=dict(events=n,uncertain_boxes=total,groups=len(groups),overlaps=overlap,
                baseline=baseline.tolist(),threshold=limits,
                attainable=lower.max(0).tolist(),ceiling=higher.max(0).tolist(),
                rates_at_examples=[float(speeds[i])for i in lower.argmax(0)],
                best_common_slack=int((lower[:,ids]-limits).min(1).max()),
                ceiling_common_slack=int((higher[:,ids]-limits).min(1).max()))
    return result,lower,higher


if __name__=="__main__":
    logs,points,names=load("hour193")
    result,lower,higher=solution(points,logs)
    print(result,flush=True)
    Path("dyadic.json").write_text(json.dumps(result,indent=2)+"\n")
