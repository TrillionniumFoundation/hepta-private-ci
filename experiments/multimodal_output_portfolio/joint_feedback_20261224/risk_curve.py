"""A uniform Fisher curvature bound for homogeneous recursive losses."""
import math
from window_control import FEE
from clarify_control import HIST

STATIC=(1.,1.,1.)
RISING=(1.,1.5,2.)
FALLING=(1.,.75,.5)
SCHEDULES={'static':STATIC,'rising':RISING,'falling':FALLING}


def F(r,x):
    return math.expm1(r*x)/r if r else x


def prefix(mask):
    return (32+(8 if mask else 0)+sum(f for i,f in enumerate(FEE) if mask&(1<<i)))/256


def charge(mask):
    return prefix(mask)+float(mask.bit_count()<2)/256


def bound(profile,k,beta=24.):
    """Track range in untransformed loss, max gradient deviations and upper curvature."""
    intervals={}
    for mask in sorted({m for m,_ in HIST},key=int.bit_count,reverse=True):
        depth=mask.bit_count()
        r=profile[depth]
        # Terminal answer is a smooth minimum of k linear losses. Its gradient
        # equals a convex combination plus a constant relative entropy penalty.
        c=charge(mask)
        lo,hi=c-1.,c
        gamma=math.exp(r*c)/beta
        a,b=F(r,lo),F(r,hi)+gamma*math.log(k)
        K=0.
        if depth<2:
            t=profile[depth+1]
            for j in range(4):
                if mask&(1<<j):
                    continue
                l,h,u,v,J=intervals[mask|(1<<j)]
                slope=max(math.exp((r-t)*z) for z in (l,h))
                curv=max(0.,max((r-t)*math.exp((r-2*t)*z) for z in (l,h)))
                K=max(K,slope*J+curv*(v-u)**2/4)
                # For x in [l,h], d/dx [F_r(x)+exp((r-t)x)(g-F_t(x))]
                # has sign (r-t)(g-F_t(x)). At g=u use u <= F_t(l),
                # at g=v use v >= F_t(h), hence extrema at endpoints.
                if not (u<=F(t,l)+1e-12 and v>=F(t,h)-1e-12):
                    raise ValueError('invalid envelope')
                a=min(a,*(F(r,z)+math.exp((r-t)*z)*(u-F(t,z)) for z in (l,h)))
                b=max(b,*(F(r,z)+math.exp((r-t)*z)*(v-F(t,z)) for z in (l,h)))
                lo=min(lo,l)
                hi=max(hi,h)
            b+=math.exp(r*prefix(mask))*math.log(5-depth)/beta
        intervals[mask]=(lo,hi,a,b,K)
    return intervals[0][-1]


def violation():
    # A single mandatory revelation splits off an unresolved two-point loss.
    # The parent converts that child's risk before averaging. The rest is fixed.
    r,t=1.,.5
    def score(p,q):
        a=1-p+p*math.exp(t)
        return a**(r/t)+(q-p)*(r/t)*a**(r/t-1)*math.expm1(t)-.02*(q*math.log(p)+(1-q)*math.log1p(-p))
    a,b=score(.5,.5),score(.65,.5)
    if not b<a:
        raise ValueError('no violation')
    return dict(truth=a,wrong=b,advantage=a-b)


if __name__=='__main__':
    print({k:bound(v,36) for k,v in SCHEDULES.items()},violation())
