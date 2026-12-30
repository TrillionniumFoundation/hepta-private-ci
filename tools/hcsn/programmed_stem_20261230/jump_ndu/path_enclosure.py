"""Continuous-time reference by a quadratic defect enclosure, independent of step_once."""
from fractions import Fraction as F
from math import log1p, sinh, sqrt
from kernel import ACTIONS, C, P, Term, ZERO, check, f, largest, reward, seed, up


def field(v):
    rows = []
    for i,actions in enumerate(ACTIONS):
        shift = f(v[i])
        rows.append([reward(a,v[1-i]-v[i],ZERO).sub(shift) for a in actions])
    return [largest(row) for row in rows],rows


def propose(v,h):
    # A floating point path generator only. All of its errors, including
    # incomplete fixed-point iteration, enter the endpoint defect.
    x = tuple(map(float,v))
    def rhs(z):
        a,b=z
        d=b-a
        return (.5*d-.5-(sqrt(1+.5*d*d)-1)-a-.25*log1p(2*sinh(a/2)**2),
                max(-.125*d-.25-(sqrt(1+.125*d*d)-1),
                    -.625*d-(sqrt(1+.625*d*d)-1))-b-.25*log1p(2*sinh(b/2)**2))
    a0 = rhs(x)
    y = x
    for _ in range(6):
        a1=rhs(y)
        y=tuple(x[i]+.5*h*(a0[i]+a1[i]) for i in range(2))
    return tuple(map(seed,y))


def reference():
    h=F(1,2048)
    n=4096
    v=Term
    H0,G0=field(v)
    totals = [ZERO]*4
    switches = []
    for k in range(n):
        z = propose(v,float(h))
        check(all(-1 <= t <= 0 for t in z))
        H1,G1=field(z)
        span=max(abs(a-b) for a,b in zip(z,v))
        drift=max(a.sub(b).mag for a,b in zip(H1,H0))
        trap=switch=ZERO
        for i in range(2):
            # Bezier control point for the exact endpoint derivatives.
            ctrl=H1[i].sub(H0[i]).scale(-h/4).shift((v[i]+z[i])/2)
            check(-1 <= ctrl.lo <= ctrl.hi <= 0)
            defect=H0[i].add(H1[i]).scale(F(1,2)).shift(-(z[i]-v[i])/h)
            trap=max(trap,defect.mag)
            loss=min(max(H0[i].hi-a.lo,H1[i].hi-b.lo)
                     for a,b in zip(G0[i],G1[i],strict=True))
            switch=max(switch,loss)
        if switch>F(1,10**20):
            switches.append(k)
        curvature=(4*P.beta*P.qbar+P.lam)*span**2/8
        deviation=C["L"]*h*drift/8
        for j,term in enumerate((trap,switch,curvature,deviation)):
            totals[j]+=up(h*term)
        v,H0,G0=z,H1,G1
    return v,sum(totals),totals,switches


if __name__=="__main__":
    v,e,totals,switches=reference()
    print("endpoint",list(map(float,v)))
    print("radius",float(e), "terms",list(map(float,totals)))
    print("reference chord changes",switches)
