"""Real equilibrium linearization of released matrices, no Q24 rounding."""
import json
import math
import sys
import numpy as np
from physical import PINS, load, spectrum, CUTS, check
from stem import law

QH, PH = 3, 4
# Keep six independent logical outputs per direction. PRED is assigned from MEM.
KEEP = np.r_[0:8,12:28]


def coefficients(model, layer):
    y = .825
    z = math.exp(-y)
    gap = 1-z
    A = (469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z)
    Az = (469/2474)+(2944/11133)*(2+2*z)
    call = gap*gap*A+(640/3711)*(y*math.exp(-4*y)-gap)
    check(0<call<1,"call derivative at clip")
    dc = -2*gap*z*A+gap*gap*z*Az-(640/3711)*((1-4*y)*math.exp(-4*y)-z)
    dp = 9*y*math.exp(-3*y)
    hit = (.625+.5*y)*z*z
    dh = (.75+y)*z*z
    a = .5/(.5+hit)
    d_eq = -a*dh/(.5+hit)
    steady = (3*call+9*(1+3*y)*math.exp(-3*y)+4*a*hit)/16
    ds = (3*dc+9*dp+4*(a*dh+hit*d_eq))/16
    clock = model.bias(layer,1).astype("d")
    gate = 1/(1+np.exp(-model.bias(layer,2).astype("d")))
    db,g,rb,da,ra = law(np.zeros_like(clock),clock)
    kb,ka = (1-db)*ds-g*d_eq, (1-da)*d_eq
    check(np.max(abs(db*steady+g*a+rb-steady))<2e-15 and
          np.max(abs(da*a+ra-a))<2e-15,"common equilibrium")
    def at(v):
        b,c,r,d,e = law(np.full_like(clock,v),clock)
        return b*steady+c*a+r,d*a+e
    val = 1e-5
    hi,lo = at(val),at(-val)
    delta = max(float(abs((x-y)/(2*val)-t).max()) for x,y,t in zip(hi,lo,(kb,ka),strict=True))
    check(delta<1e-8,"finite difference derivative")
    return db,g,da,kb,ka,6*gate*float(model.gain)/math.sqrt(model.layers),delta


def reach(m):
    # Impulse derivatives of the internal state at three successive times.
    # Lag 0 is the immediate response. Lags 1..6 form the block Hankel matrix.
    n = PH+QH
    d,L = m.d,m.layers
    h = np.zeros((n,32,d))
    h[0] = m.input.T
    R = np.empty((QH,32,L,2,d))
    for l in range(L):
        db,g,da,kb,ka,out,_ = coefficients(m,l)
        drive = (h.reshape(-1,d)@m.matrix(l,0).astype("d").T).reshape(h.shape)
        mix = np.empty_like(h)
        b,a = np.zeros((2,32,d))
        for j in range(n):
            b,a = db*b+g*a+kb*drive[j],da*a+ka*drive[j]
            if j<QH:
                R[j,:,l,0] = b
                R[j,:,l,1] = a
            mix[j] = out*b
        h += (mix.reshape(-1,d)@m.matrix(l,3).astype("d").T).reshape(h.shape)
    mark = h@m.head[KEEP,:-1].astype("d").T
    return R.reshape(QH*32,-1),mark


def observe(m):
    d,L = m.d,m.layers
    O = np.empty((PH,len(KEEP),L,2,d))
    u = np.zeros((PH,len(KEEP),d))
    u[0] = m.head[KEEP,:-1]
    for l in reversed(range(L)):
        db,g,da,kb,ka,out,_ = coefficients(m,l)
        read = (u.reshape(-1,d)@m.matrix(l,3).astype("d")).reshape(u.shape)*out
        drive = np.empty_like(u)
        b,a = np.zeros((2,len(KEEP),d))
        for j in range(PH):
            v = b+read[j]
            drive[j] = kb*v+ka*a
            b,a = db*v,g*v+da*a
            O[j,:,l,0] = b
            O[j,:,l,1] = a
        u += (drive.reshape(-1,d)@m.matrix(l,0).astype("d")).reshape(u.shape)
    return O.reshape(PH*len(KEEP),-1),u


def run(size):
    m = load(size)
    R,M = reach(m)
    O,u = observe(m)
    # O maps the state at the boundary to the next four outputs; no direct term.
    J = np.block([[M[i+j+1].T for j in range(QH)] for i in range(PH)])
    err = float(abs(O@R.T-J).max())
    direct = float(abs(u@m.input.astype("d")-M[:PH].transpose(0,2,1)).max())
    check(err<1e-11 and direct<1e-11,"temporal factorization")
    db,g,da,_,_,_,_ = coefficients(m,0)
    poles = np.r_[db,da]
    return dict(size=size,reachable_transpose=spectrum(R),observable=spectrum(O),
                hankel=spectrum(J),hankel_error=err,impulse_error=direct,
                largest_scalar_derivative_gap=max(coefficients(m,l)[-1] for l in range(m.layers)),
                distinct_float64_rates=len(np.unique(poles)),
                smallest_pole=float(poles.min()),largest_pole=float(poles.max()),
                smallest_pole_gap=float(np.diff(np.sort(poles)).min()),
                rows_kept=KEEP.tolist())


if __name__=="__main__":
    report = []
    for name in PINS:
        report.append(run(name))
        print(name, file=sys.stderr, flush=True)
    print(json.dumps(dict(in_steps=QH,out_steps=PH,cuts=CUTS,results=report),
                     sort_keys=True,indent=2,allow_nan=False))
