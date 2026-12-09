"""Certified box search for harmonic utility, with a law constraint or a joint penalty."""
from fractions import Fraction as F
from itertools import product
import heapq
from empirical_kernel import RISK_ERROR, INVERSE_ERROR

ZERO, ONE = F(0), F(1)
TOL=F(1,10**6)


def risk(m,point):
    x,y=point
    c,a,b,d,e,f=m["r"]
    return c+a*x+b*y+d*x*x+e*x*y+f*y*y


def harmonic_transform(z,i):
    return z/(1+i*z)


def inverse(m,point):
    p=m["p"]
    parts=[harmonic_transform(lo+s*(hi-lo),F(1,4)) for (lo,hi),s in zip(m["z"],point)]
    return harmonic_transform((1-p)*parts[0]+p*parts[1],F(1,8))


def risk_minimum(m,box,static):
    c,a,b,d,e,f=m["r"]
    if static:
        lo,hi=box[0]
        points={(lo,lo),(hi,hi)}
        if d+e+f:
            s=-(a+b)/(2*(d+e+f))
            if lo<=s<=hi:points.add((s,s))
    else:
        (lo,hi),(bottom,top)=box
        points=set(product((lo,hi),(bottom,top)))
        for x in (lo,hi):
            if f:
                y=-(b+e*x)/(2*f)
                if bottom<=y<=top:points.add((x,y))
        for y in (bottom,top):
            if d:
                x=-(a+e*y)/(2*d)
                if lo<=x<=hi:points.add((x,y))
        det=4*d*f-e*e
        if det:
            x,y=(b*e-2*f*a)/det,(a*e-2*d*b)/det
            if lo<=x<=hi and bottom<=y<=top:points.add((x,y))
    return min(points,key=lambda pair:(risk(m,pair),pair))


def solve(m,cap=None,*,static=False):
    queue=[]
    best=None
    best_point=None
    seq=0
    visited=0
    root=((ZERO,ONE),) if static else ((ZERO,ONE),(ZERO,ONE))
    def admit(box):
        nonlocal seq,best,best_point
        rp=risk_minimum(m,box,static)
        rl=max(ZERO,risk(m,rp)-RISK_ERROR)
        if cap is not None and rl>cap:
            return
        two=(box[0],box[0]) if static else box
        wp=tuple(interval[int(z[1]<z[0])] for interval,z in zip(two,m["z"]))
        lower=inverse(m,wp)-INVERSE_ERROR+(rl if cap is None else 0)
        if best is not None and lower>=best:
            return
        if static:
            candidates={(x,x) for x in box[0]}
        else:
            candidates=set(product(*two))
            candidates.add(wp)
        candidates.add(tuple((a+b)/2 for a,b in two))
        candidates.add(rp)
        for raw in candidates:
            point=tuple(F(round(v*(1<<48)),1<<48) for v in raw)
            # A candidate can lie just outside this cell after rounding; it is
            # still a valid global upper incumbent in the original domain.
            r=risk(m,point)+RISK_ERROR
            if cap is not None and r>cap:
                continue
            upper=inverse(m,point)+INVERSE_ERROR+(r if cap is None else 0)
            if best is None or upper<best or (upper==best and point<best_point):
                best,best_point=upper,point
        if best is None or lower<best:
            seq+=1
            heapq.heappush(queue,(lower,seq,box))
    admit(root)
    while queue and visited<12000:
        lower,_,box=queue[0]
        if best is not None and best-lower<=TOL:
            break
        heapq.heappop(queue)
        rank=max(range(len(box)),key=lambda j:box[j][1]-box[j][0])
        a,b=box[rank]
        mid=(a+b)/2
        for pair in ((a,mid),(mid,b)):
            admit(box[:rank]+(pair,)+box[rank+1:])
        visited+=1
    if best is None:
        return {"status":"infeasible" if not queue else "unresolved","subdivisions":visited}
    lower=min(best,queue[0][0]) if queue else best
    return {"status":"certified" if best-lower<=TOL else "bounded","lower":str(lower),
            "upper":str(best),"gap":float(best-lower),"upper_value":float(best),
            "point":[str(v) for v in best_point],"risk_upper":float(risk(m,best_point)+RISK_ERROR),
            "harmonic_utility_lower":float(1/(inverse(m,best_point)+INVERSE_ERROR)),
            "subdivisions":visited}
