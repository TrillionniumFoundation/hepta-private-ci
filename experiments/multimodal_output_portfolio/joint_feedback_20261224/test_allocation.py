"""Analytic and mesh references for the low-dimensional simultaneous exposure solver."""
from itertools import product
import json
import numpy as np
from allocation import MASKS, optimize
from saved import check


def run_checks():
    # Text is always the minimum. The remaining problem is separable and quadratic.
    q0 = np.array([[.05,.60,.65,.75]])
    g = np.array([[.16,.11,.022]])
    h = np.array([[.15,.12,.11]])
    target = (g/(2*h))[0]
    u,w,gap = optimize(q0,g,h,np.ones(1),(1,1,1))
    # Joint budget binds in this example.
    mu = (target.sum()-1)/np.sum(1/(2*h[0]))
    expected = target-mu/(2*h[0])
    check(mu>0 and np.min(expected)>0 and np.max(abs(w-expected))<1e-6, "multiplier")
    # A kink in the weakest modality determines the answer exactly.
    q0 = np.array([[.95,.50,.50,.94]])
    g = np.array([[.24,.24,0.]])
    h = np.array([[.04,.04,0.]])
    u,w,gap = optimize(q0,g,h,np.ones(1),(1,1,0))
    check(np.max(abs(w-[.5,.5,0.]))<1e-7,"kink")
    # Compare to independently enumerated values on a feasible simplex mesh.
    grid = np.array([r for r in product(range(21),repeat=3) if sum(r)<=20],float)/20
    rng = np.random.default_rng(20261224)
    max_gap = 0.
    count = 0
    for _ in range(10):
        q0 = rng.uniform(.54,.82,(5,4))
        g = rng.uniform(-.035,.13,(5,3))
        h = rng.uniform(.002,.08,(5,3))
        p = rng.dirichlet(np.ones(5))
        for mask in MASKS:
            v = grid[(grid<=mask).all(axis=1)]
            q = np.broadcast_to(q0,(len(v),5,4)).copy()
            q[:,:,1:] += g*v[:,None,:]-h*v[:,None,:]**2
            score = q.sum(axis=-1)/8+q.min(axis=-1)/2
            for eta in (0,1):
                ref = (-np.log(np.exp(-score)@p) if eta else score@p).max()
                u,w,gap = optimize(q0,g,h,p,mask,eta)
                check(ref<=u+gap+1e-12 and u>=ref-1e-7, "grid")
                max_gap = max(max_gap,gap)
                count += 1
    return dict(analytic=2,mesh_points=len(grid),problems=count,max_support_gap=max_gap)


def test():
    run_checks()


if __name__=="__main__":
    print(json.dumps(run_checks()))
