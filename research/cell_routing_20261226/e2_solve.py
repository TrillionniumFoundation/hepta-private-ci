"""Readout solvers. Shared cache and L2 penalty, no validation-based selection."""
import math
import time
import torch
from e2_cache import L2, TOL, manual, objective, check


def normal(cache,p):
    # The cost per path is the sum of hidden squared errors divided by 3D.
    coeff = cache.hidden*p[None,:,None]
    xt = (cache.x*coeff).transpose(1,2)
    lhs = xt.bmm(cache.x)
    lhs.diagonal(dim1=-2,dim2=-1).add_(1.5*L2*cache.y.shape[-1])
    return torch.linalg.solve(lhs,xt.bmm(cache.y))


def direct(cache,w,eta):
    w = normal(cache,cache.log_weights.exp())
    count = 0
    searches = 0
    grad_first = None
    reason = "budget"
    while True:
        value,grad,p = manual(cache,w,eta)
        size = float(grad.norm())
        if count==0:
            grad_first = size
        if size<=TOL:
            reason = "precision"
            break
        if count>=100 or not eta:
            break
        delta = normal(cache,p)-w
        slope = float((grad*delta).sum())
        check(slope<0., "weighted solve was not descent")
        # Backtracking evaluates the complete tilted objective on each trial.
        for i in range(40):
            searches += 1
            alpha = math.ldexp(1.,-i)
            proposed = w+alpha*delta
            if float(objective(cache,proposed,eta))<=float(value)+.0001*alpha*slope:
                w = proposed
                break
        else:
            reason = "backtracking"
            break
        count += 1
    return w, dict(updates=1+count, status=reason, line_evaluations=searches,
                   mean_solution_gradient=grad_first)


def backward(cache,w,eta,kind):
    w.requires_grad_(True)
    if kind=="adam":
        opt = torch.optim.Adam([w],lr=.01)
        budget = 1024
    elif kind=="lbfgs":
        opt = torch.optim.LBFGS([w],lr=1.,max_iter=1,history_size=20,
                                line_search_fn="strong_wolfe",
                                tolerance_change=1e-15,tolerance_grad=1e-9)
        budget = 256
    else:
        raise ValueError("optimizer")
    calls = 0
    def step():
        nonlocal calls
        opt.zero_grad(set_to_none=True)
        loss = objective(cache,w,eta)
        loss.backward()
        calls += 1
        return loss
    completed = 0
    while True:
        step()
        if float(w.grad.norm())<=TOL:
            reason = "precision"
            break
        if completed==budget:
            reason = "budget"
            break
        if kind=="adam":
            opt.step()
        else:
            opt.step(step)
        completed += 1
    return w.detach(), dict(updates=completed, backward_calls=calls, status=reason)


def solve(cache,init,eta,kind):
    start = time.perf_counter_ns()
    w = init.clone()
    if kind=="direct":
        w,info = direct(cache,w,eta)
    else:
        w,info = backward(cache,w,eta,kind)
    elapsed = time.perf_counter_ns()-start
    value,grad,_ = manual(cache,w,eta)
    size = float(grad.norm())
    check(math.isfinite(size) and math.isfinite(float(value)), "nonfinite result")
    check((size<=TOL)==(info["status"]=="precision"),"precision classification")
    return w,dict(info,ns=elapsed,objective=float(value),gradient=size,
                  suboptimality_upper=size**2/(2*L2))
