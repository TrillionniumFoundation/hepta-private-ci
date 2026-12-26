"""Paired post-drive crossing probe with the locked parameters in sequence.bank."""
import csv
import io

import numpy as np

from implicit.cell import EPS, R0, channels, step

DELTA = .45
N = 128
HORIZON = 4096


def initialize():
    # Matched impulses from rest and matched 128-step gated histories.
    rng = np.random.default_rng(41513)
    q, g = rng.normal(size=(2,128,N))
    controls = .55*np.tanh(q)*(1+np.tanh(g))
    p = np.repeat([.6,1.], 2*N)
    s = np.zeros_like(p)
    h = p*R0
    impulses = np.r_[0., np.geomspace(.000001,1.,63), -np.geomspace(.000001,1.,64)]
    for j,u in enumerate(controls):
        drive = np.tile(np.r_[impulses if j==127 else np.zeros(N),u],2)
        s,h = step(s,h,drive,DELTA,p)
    return s,h,p


def radius(method, n, p):
    _,_,c,d = channels(0.)
    j = np.array([[-DELTA*(c+p*d), DELTA], [EPS*p*d, -EPS]])
    w = np.linalg.eigvals(j)/n
    z = {"euler": 1+w, "rk2": 1+w+w*w/2,
         "implicit": (1+w/2)/(1-w/2), "rk4": 1+w+w**2/2+w**3/6+w**4/24}[method]
    return np.max(abs(z))**n


def simulate(initial, method, n):
    s,h,p = initial
    dt,eps = DELTA/n, EPS/n

    def rhs(s,h):
        c,r,_,_ = channels(s)
        loss = p*r-h
        return dt*(-c-loss),eps*loss

    def advance(s,h):
        if method == "implicit":
            return step(s,h,0.,dt,p,eps)
        x,y = rhs(s,h)
        if method == "euler":
            return s+x,h+y
        a,b = rhs(s+x/2,h+y/2)
        if method == "rk2":
            return s+a,h+b
        c,d = rhs(s+a/2,h+b/2)
        e,f = rhs(s+c,h+d)
        return s+(x+2*a+2*c+e)/6,h+(y+2*b+2*d+f)/6

    counts = np.zeros((2,len(s)), dtype=int)
    for j in range(HORIZON*n):
        old = s
        s,h = advance(s,h)
        counts[(2*j)//(HORIZON*n)] += (old>-.05)&(s<=-.05)
    assert np.isfinite(h+s).all()
    quiet = (abs(s)<.001)&(abs(h-p*R0)<.001)
    return counts, quiet


def report():
    init = initialize()
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow("rho,history,solver,substeps,radius,n,early,late,repeat,one_two,near_rest,repeat_disagree_rk4".split(","))
    ref = simulate(init,"rk4",4)
    for method,n in (("rk4",4),("euler",1),("euler",4),("rk2",1),("rk2",4),
                     ("implicit",1),("implicit",4)):
        counts,quiet = ref if method=="rk4" else simulate(init,method,n)
        for i in range(4):
            group = slice(i*N,(i+1)*N)
            p = init[2][i*N]
            name = "history" if i%2 else "pulse"
            early,late = counts[:,group]
            r = radius(method,n,p)
            repeat = late>=3
            if method=="implicit":
                assert r<1
                if p==.6:
                    assert quiet[group].all() and not repeat.any()
                else:
                    assert repeat.any()
            w.writerow([p,name,method,n,round(float(r),9),N,early.sum(),late.sum(),
                        repeat.sum(),((late>0)&(late<3)).sum(),quiet[group].sum(),
                        (repeat!=(ref[0][1,group]>=3)).sum()])
    return stream.getvalue()


if __name__=="__main__":
    print(report(),end="")
