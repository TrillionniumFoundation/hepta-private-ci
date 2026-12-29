"""Matched mean start and untransformed residual for all three optimizers."""
import math
import time
import torch
from e2_cache import TOL, L2, check
from e2_compact import system,normal,hvp,evaluate,objective


def dot(x,y):
    return float((x*y).sum())


def cg(tab,err,p,g):
    b,chol,_ = system(tab,p)
    r = -g
    z = torch.cholesky_solve(r,chol)
    d = z.clone()
    x = torch.zeros_like(g)
    h = dot(r,z)
    limit = float(g.norm())
    limit *= min(.5,math.sqrt(limit))
    for k in range(1,13):
        a = hvp(tab,err,p,b,d)
        ratio = dot(d,a)
        check(ratio>0 and h>0,"positive definite")
        step = h/ratio
        x.add_(d,alpha=step)
        r = r-step*a
        if float(r.norm())<=limit:
            break
        z = torch.cholesky_solve(r,chol)
        h1 = dot(r,z)
        d = z+(h1/h)*d
        h = h1
    return x,k


def weighted(tab,w,method):
    steps = searches = products = 0
    budget = {"tilt":100,"newton":50}[method]
    while True:
        val,g,p,err = evaluate(tab,w)
        if float(g.norm())<=TOL:
            status = "precision"
            break
        if steps>=budget:
            status = "budget"
            break
        if method=="newton":
            d,k = cg(tab,err,p,g)
            products += k
        else:
            d = normal(tab,p)[0]-w
        deriv = dot(g,d)
        check(deriv<0.,"descent")
        for i in range(40):
            searches += 1
            a = math.ldexp(1.,-i)
            test = w+a*d
            if float(objective(tab,test))<=float(val)+.0001*a*deriv:
                w = test
                break
        else:
            status = "backtracking"
            break
        steps += 1
    return w,dict(status=status,steps=steps,products=products,searches=searches)


def whitened(tab,mean,chol):
    z = torch.zeros_like(mean,requires_grad=True,memory_format=torch.contiguous_format)
    opt = torch.optim.LBFGS([z],lr=1.,max_iter=1,history_size=20,
                            line_search_fn="strong_wolfe",
                            tolerance_change=1e-16,tolerance_grad=1e-10)
    state = {}
    calls = hits = steps = closures = 0
    def closure():
        nonlocal calls,hits,closures
        closures += 1
        if state and torch.equal(z,state["z"]):
            z.grad = state["grad"].clone()
            hits += 1
            return state["loss"]
        opt.zero_grad(set_to_none=True)
        w = mean+torch.linalg.solve_triangular(chol.transpose(-1,-2),z,upper=True)
        w.retain_grad()
        cost = objective(tab,w)
        cost.backward()
        calls += 1
        state.update(z=z.detach().clone(),grad=z.grad.detach().clone(),loss=cost.detach(),
                     size=float(w.grad.norm()),w=w.detach())
        return state["loss"]
    while True:
        closure()
        if state["size"]<=TOL:
            status = "precision"
            break
        if steps==256:
            status = "budget"
            break
        opt.step(closure)
        steps += 1
    return state["w"],dict(status=status,steps=steps,backward_calls=calls,
                           closures=closures,reused=hits)


def solve(tab,initial,method):
    begin = time.perf_counter_ns()
    w = initial.clone()
    w,chol = normal(tab,tab.logp.exp())
    if method=="mean":
        eta = 0
        size = float(evaluate(tab,w,eta)[1].norm())
        info = dict(status="precision" if size<=TOL else "residual",steps=1)
    else:
        eta = 1
        if method=="white":
            w,info = whitened(tab,w,chol)
        else:
            w,info = weighted(tab,w,method)
    dt = time.perf_counter_ns()-begin
    v,g,_,_ = evaluate(tab,w,eta)
    size = float(g.norm())
    check(math.isfinite(size) and math.isfinite(float(v)),"finite solution")
    check((size<=TOL)==(info["status"]=="precision"),"precision label")
    return w,dict(info,ns=dt,gradient=size,objective=float(v),bound=size**2/(2*L2))
