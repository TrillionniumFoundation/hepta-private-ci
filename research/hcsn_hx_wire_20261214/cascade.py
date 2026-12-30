"""Integer interval test of actual one-tick delayed boundary-only transfer."""
from collections import Counter
import json
from hx_crossing import I, S, check, d, exp, zero
import hx_sampled as cell

SMALL = S//10**14
W = I(1,3000)
BAND = 401*S//100
BUDGET = 230*S//10**6


def update(x,u,noise,force=zero):
    check(-68*S//100 <= x.lo <= x.hi < cell.N*S//cell.GRID,"margin interval")
    x,u = cell.step(x,u)
    e = I.raw(-noise,noise)
    return x+force+e,u+e


def guarded(x):
    check(-68*S//100 <= x.lo <= x.hi < cell.N*S//cell.GRID, "invariant margin range")
    return x


def wire(m,x,noise):
    result = I(35,100)*m+I(26,10)*(x-d)+I.raw(-noise,noise)
    check(-BAND <= result.lo <= result.hi <= BAND, "wire bounds")
    return result


def transfer(m):
    # Evaluate tanh at the two endpoints (monotonicity).
    def value(k):
        f = exp(2*W*I.raw(k,k))
        return I(171,1000)*(f-1)/(f+1)
    return I.raw(value(m.lo).lo,value(m.hi).hi)


def entry(noise):
    # Initialize both cells at rest. Only the sender receives a drive at t=1.
    e = I.raw(-noise,noise)
    x,a = I(35,100)+e,e
    y,b = d+e,e
    m = wire(zero,x,noise)
    n = wire(zero,y,noise)
    hits = [None,None]
    for t in range(2,68):
        y,b = update(y,b,noise,transfer(m))
        x,a = update(x,a,noise)
        m = wire(m,guarded(x),noise)
        n = wire(n,guarded(y),noise)
        for i,(r,s) in enumerate(((x,a),(y,b))):
            if cell.inside(r,s) and hits[i] is None:
                hits[i] = t
    check(None not in hits,"both enter")
    check(cell.inside(y,b),"receiver inside at 67")
    return dict(first_verified_entries=hits, receiver_margin_67=[y.lo,y.hi],
                sender_margin_67=[x.lo,x.hi], receiver_wire_67=[n.lo,n.hi])


def no_delivery(noise):
    # A rectangular coordinate enclosure loses the stabilizing rotation.
    # Use the quadratic norm induced by Q on the small silent neighborhood.
    q,r,z = I(42,100),I(28,100),I(38,100)
    lam = I(169,100)
    check(((q-I(8,100))*(z-I(8,100))-r*r).lo>0 and
          ((1-q)*(1-z)-r*r).lo>0,".08 I < Q < I")
    for i in range(326,330):
        def slopes(poly):
            _,a,b,c = poly
            return [v*cell.GRID for v in (a,a+b,a+2*b+3*c)]
        call,panic = cell.cell(i)
        for dc,dp in zip(slopes(call),slopes(panic)):
            a = 1-I(38,100)*(1+I(8,10)*dc+I(18,10)*dp)
            c = I(152,1000)*I(18,10)*dp
            check(139*S//100 <= a.lo <= a.hi <=144*S//100,"local J11")
            check(-43*S//100 <= c.lo <= c.hi <= -41*S//100,"local J21")
    b,e = I(38,100),I(848,1000)
    for a in (I(139,100),I(144,100)):
        for c in (I(-43,100),I(-41,100)):
            xx = lam*q-(q*a*a+2*r*a*c+z*c*c)
            xy = lam*r-(q*a*b+r*(a*e+b*c)+z*c*e)
            yy = lam*z-(q*b*b+2*r*b*e+z*e*e)
            check(xx.lo>0 and (xx*yy-xy*xy).lo>0,"norm bound")
    check(326*1000 <= 319*cell.GRID and 321*cell.GRID <=330*1000,"local domain")
    radius = zero
    for t in range(67):
        # Additive disturbances, including transmission noise on muted link.
        radius = I(13,10)*radius+I.raw(0,2*noise)
    reach = 4*radius.hi
    check(reach<S//1000,"self consistency")
    w = 4*reach+2*noise
    return dict(least_margin=d.lo-reach, receiver_margin_67=[d.lo-reach,d.hi+reach],
                receiver_wire_67=[-w,w])


def return_map():
    # The permitted additional forcing is two-sided and can change every step.
    check((I(171,1000)*I.raw(BAND,BAND)*W).hi+SMALL <= BUDGET, "bound for persistent coupling")
    check((I(35,100)*I.raw(BAND,BAND)+I(26,10)).hi+SMALL < BAND,"wire invariant with slack")
    nx,nu = 16,200
    ret = Counter()
    def cover(x,u,depth):
        left,right = x,u
        passed = False
        for t in range(1,28):
            if not (-68*S//100 <= x.lo <= x.hi < cell.N*S//cell.GRID):
                break
            x,u = update(x,u,SMALL,I.raw(-BUDGET,BUDGET))
            if x.lo>0:
                passed = True
            if t>=21 and passed and cell.inside(x,u):
                ret[t] += 1
                return
        check(depth<6, "unresolved box")
        # Refine rather than accepting a failed interval.
        x,u = left,right
        mid = (u.lo+u.hi)//2
        if depth%2==0:
            cover(x,I.raw(u.lo,mid),depth+1)
            cover(x,I.raw(mid,u.hi),depth+1)
        else:
            mid = (x.lo+x.hi)//2
            cover(I.raw(x.lo,mid),u,depth+1)
            cover(I.raw(mid,x.hi),u,depth+1)
    for i in range(nx):
        for j in range(nu):
            x = I(-38,100)+I.raw(i*S,(i+1)*S)*I(17,100*nx)
            u = I(-30,100)+I.raw(j*S,(j+1)*S)*I(25,100*nu)
            cover(x,u,0)
    return dict(initial_boxes=nx*nu,verified_leaves=sum(ret.values()),returns=dict(ret))


def main():
    # cell.step normally adds a larger symmetric perturbation. Use independent
    # budgets for the margin and recovery coordinates and restore on exit.
    original = cell.ERROR
    try:
        cell.ERROR = 0
        for i in range(cell.N):
            cell.cell(i)
        result = dict(denominator=S,noise=SMALL,extra_force=BUDGET,
                      exact=entry(0),noisy=entry(SMALL),muted=no_delivery(SMALL))
        check(result["noisy"]["receiver_wire_67"][1]<result["muted"]["receiver_wire_67"][0],
              "wire bands separated")
        result["return_map"] = return_map()
        print(json.dumps(result,indent=2))
    finally:
        cell.ERROR = original


if __name__ == "__main__":
    main()
