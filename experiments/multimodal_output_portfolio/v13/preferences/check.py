"""Independent convex optimization, finite differences, falsification and policy enumeration."""
from itertools import product
import json
import math
import numpy as np
import scipy
from scipy.optimize import brentq, minimize
from conditional import conditional, derivatives, moment_check
from feedback import ROOT, IDX, RISK, law, lattice, plan


def reference(v,p,g):
    """Root-finding reference with no sorting or active-set code."""
    if g == 0 or np.ptp(v)==0:
        return p @ v
    c = brentq(lambda h: p @ np.maximum(0., 1+g*(h-v))-1.,
               min(v)-.01,max(v)+.01, xtol=1.e-14)
    r = np.maximum(0.,1+g*(c-v))
    return p @ (r*v + (r-1)**2/(2*g))


def check_inner(seed=47501311, n=160):
    rng = np.random.default_rng(seed)
    eps = 1.e-6
    numbers = []
    for j in range(n):
        k = rng.integers(2,10)
        v = rng.uniform(-1,1,k)
        p = rng.uniform(.1,1,k)
        p /= p.sum()
        g = 10.**rng.uniform(-1,2.1)
        a = conditional(v,p,g)
        # Independent optimization directly in distorted probabilities.
        solve = minimize(lambda q: q @ v + ((q-p)**2/p).sum()/(2*g), p,
                         jac=lambda q: v+(q-p)/(g*p), method="SLSQP",
                         bounds=[(0.,1.)]*k,
                         constraints={"type":"eq","fun":lambda q:q.sum()-1.,
                                      "jac":lambda q:np.ones_like(p)},
                         options={"ftol":1.e-13, "maxiter":200})
        assert solve.success, solve.message
        vp, pp, gp = derivatives(v,p,g)
        dv,dp,dg = rng.normal(size=k), rng.normal(size=k), rng.normal()
        dp -= dp.mean()
        perturb = lambda e: reference(v+e*dv,p+e*dp,g+e*dg)
        numeric = (perturb(eps)-perturb(-eps))/(2*eps)
        analytic = vp @ dv + pp @ dp + gp*dg
        data = moment_check(v,p,g,dt=.0021)
        p2 = rng.dirichlet(np.ones(k))
        law_error = abs(a.value-conditional(v,p2,g).value)
        tv = np.abs(p-p2).sum()/2
        d = np.ptp(v)
        assert law_error <= tv*(d+.5*g*d*d) + 1.e-12
        g2 = rng.uniform(0,200)
        assert abs(conditional(v,p,g2).value-a.value) <= abs(g2-g)*d*d/8 + 1.e-12
        w = v + rng.random(k)
        gain = conditional(w,p,g).value-a.value
        assert gain >= -1.e-12 and gain <= max(w-v)+1.e-12
        size = abs(np.ptp(v))
        no_clip = conditional(v,p,.5/size).value
        assert abs(no_clip-p@v+.25/size*(p @ ((v-p@v)**2))) < 1.e-12
        assert abs(conditional(v,p,0).value - p@v) < 1.e-12
        numbers.append([abs(solve.fun-a.value),abs(a.value-a.dual),
                        abs(analytic-numeric),data["moment_error"],
                        data["reconstruction"],data["backward_error"],data["condition"]])
    maxima = np.max(numbers,axis=0)
    assert (maxima[:6] < [1.e-10,1.e-12,1.e-7,1.e-12,1.e-11,1.e-11]).all(), maxima
    return dict(seed=seed, cases=n, maxima=dict(zip(
        ("slsqp","dual","directional","moments","projection","backward","condition"),maxima)))


def enumerate_policies(seed=47501312):
    """Enumerate all deterministic contingent plans for two full time steps."""
    graph = {node:edges if sum(map(sum,node)) < 2 else [] for node,edges in lattice().items()
             if sum(map(sum,node)) <= 2}
    rng = np.random.default_rng(seed)
    stop = rng.uniform(.4,.6,(len(IDX),2))
    stop[IDX[ROOT[0]]] = .3
    result = plan(graph,stop)
    gap = 0.
    for state, i in product(range(2), repeat=2):
        get = lambda n: stop[IDX[n[0]],i]
        candidates = [get(ROOT)]
        for _,p,y,n in graph[ROOT]:
            row = []
            for node,t in ((y,0),(y,1),(n,0),(n,1)):
                choices = [get(node)]
                for _,u,hit,miss in graph[node]:
                    choices.append(reference(np.array([get(hit),get(miss)]),
                                             np.array([u, 1-u]),RISK[t]))
                row.append(choices)
            probs = law(p)[state]
            candidates.extend(reference(np.array(options),probs,RISK[state])
                              for options in product(*row))
        assert len(candidates)==2501
        gap = max(gap,abs(max(candidates)-result.value[state,i]))
    assert gap < 1.e-11, gap
    return dict(seed=seed, roots=4, policies_per_root=len(candidates), max_gap=gap)


def counterexample():
    # A child can deliver 0 or 1. The sibling always delivers 0.
    p = np.array([.5,.5])
    g = 6.
    bad = lambda v: p@v - .5*g*(p@((v-p@v)**2))
    lo, hi = np.array([0.,0.]), np.array([0.,1.])
    assert bad(hi)<bad(lo)==0
    safe = conditional(hi,p,g)
    assert abs(safe.value-1/12)<1.e-12
    assert np.allclose(safe.weight,[1,0],atol=1.e-12)
    # Persistent hidden state H. Both child utilities must be evaluated under
    # the same H if the first observation is independent of H.
    outcomes = np.eye(2)
    coupled = np.min(outcomes.mean(0))
    rectangular = np.mean(outcomes.min(1))
    assert coupled==.5 and rectangular==0
    return dict(unconstrained=float(bad(hi)), inferior_child=float(bad(lo)),
                corrected=float(safe.value), coupled=float(coupled), rectangular=float(rectangular))


def reject():
    tests = [lambda: conditional([1,0],[.2,.7],2),
             lambda: conditional([1,0],[-.1,1.1],2),
             lambda: conditional([1,0],[.1,.9],-2),
             lambda: conditional([math.nan,0],[.5,.5],2),
             lambda: moment_check([1,0],[0.,1.],2),
             lambda: moment_check([1,0],[1.e-12,1.-1.e-12],2),
             lambda: moment_check([1,0],[.5,.5],2,dt=.0001)]
    for thunk in tests:
        try:
            thunk()
        except ValueError:
            continue
        raise AssertionError("invalid profile accepted")
    # Lattice edges with an unsupported label are handled by excluding it.
    z = conditional([-1.e5, .4, .7], [0.,.25,.75], 0.)
    assert abs(z.value-.625)<1.e-12
    return len(tests)


if __name__=="__main__":
    print(json.dumps(dict(numpy=np.__version__,scipy=scipy.__version__,inner=check_inner(),
                          enumeration=enumerate_policies(),failures=counterexample(), rejected=reject()),
                     indent=2,allow_nan=False))
