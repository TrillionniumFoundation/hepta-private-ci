"""Marked uniformization EM for the fixed, truncated finite-grid model.

All event maps, the uniformization rate and Poisson truncations are fixed.
Self events at reflection/reset remain distinct up/down/stay latent marks.
"""
import math
import numpy as np
from scipy.optimize import minimize


def expected_event_counts(model, weights):
    """Return posterior N x K x (up, down, stay) counts by a forward moment semiring."""
    w = np.asarray(weights, dtype=np.float64)
    if w.shape != (model.dim,) or not np.isfinite(w).all():
        raise ValueError("finite matching drift weights required")
    if model.n*2*model.grid.cells*(3*model.steps) > 8_000_000:
        raise ValueError("marked first-moment tensor exceeds 8 million element contract")
    with np.errstate(over="ignore", invalid="ignore"):
        drift = model.X@w
    model.grid.rates(drift)
    value = np.zeros((model.n,2,model.grid.cells))
    value[np.arange(model.n),model.match[:,0],model.grid.reset_index] = 1.
    moment = np.zeros(value.shape+(3*model.steps,))
    zero = np.zeros(model.n)
    rate = model.grid.uniform_rate
    event_cap = 0
    for j,(chunks,poisson) in enumerate(model.plans):
        if model.memory == "restart" and j:
            mass, first = value.sum(axis=2), moment.sum(axis=2)
            value.fill(0)
            moment.fill(0)
            value[:,:,model.grid.reset_index] = mass
            moment[:,:,model.grid.reset_index,:] = first
        up,down,_,_ = (r/rate for r in model.grid.rates(drift[:,j]))
        stay, mark = 1-up-down, model.match[:,j+1]
        if np.any(stay <= 0):
            raise ArithmeticError("strictly positive marked stay probability required")
        event_cap += chunks*(poisson.shape[1]-1)
        for _ in range(chunks):
            power, first = value, moment
            value = poisson[:,0,None,None]*power
            moment = poisson[:,0,None,None,None]*first
            for k in range(1,poisson.shape[1]):
                next_first = model._operator(first,up,down,mark,stay)
                next_first[:,:,:,3*j] += model._operator(power,up,zero,mark,zero)
                next_first[:,:,:,3*j+1] += model._operator(power,zero,down,mark,zero)
                next_first[:,:,:,3*j+2] += power*stay[:,None,None]
                power = model._operator(power,up,down,mark,stay)
                first = next_first
                value += poisson[:,k,None,None]*power
                moment += poisson[:,k,None,None,None]*first
    mass_error = abs(value.sum(axis=(1,2))-1)
    evidence = value[:,1,:].sum(axis=1)
    if (not np.isfinite(value).all() or np.any(value < 0)
            or np.any(mass_error > model.tail_bound+2e-11) or np.any(evidence < 1e-180)):
        raise ArithmeticError("marked filter probability invariant failed")
    counts = (moment[:,1,:,:].sum(axis=1)/evidence[:,None]).reshape(model.n,model.steps,3)
    if (not np.isfinite(moment).all() or np.any(moment < 0)
            or not np.isfinite(counts).all() or np.any(counts < 0)
            or np.any(counts.sum(axis=(1,2)) > event_cap*(1+1e-10))):
        raise ArithmeticError("posterior event counts outside finite-path contract")
    return dict(counts=counts,evidence=evidence,event_cap=int(event_cap),
                max_mass_error=float(mass_error.max()))


def surrogate_value_gradient(model, weights, counts):
    """Negative complete-data expected log likelihood plus the observed ridge."""
    w, counts = np.asarray(weights,dtype=float), np.asarray(counts,dtype=float)
    if (w.shape != (model.dim,) or not np.isfinite(w).all()
            or counts.shape != (model.n,model.steps,3)
            or not np.isfinite(counts).all() or np.any(counts < 0)):
        raise ValueError("finite matching weights and nonnegative expected counts required")
    with np.errstate(over="ignore",invalid="ignore"):
        drift = model.X@w
    up,down,dup,ddown = model.grid.rates(drift)
    stay = model.grid.uniform_rate-up-down
    if np.any(stay <= 0):
        raise ArithmeticError("marked rate outside strict uniformization margin")
    rates = np.stack((up,down,stay),axis=-1)
    with np.errstate(over="ignore",invalid="ignore"):
        value = -(counts*(np.log(rates)-math.log(model.grid.uniform_rate))).sum()+.5*model.lam*(w@w)
        local = -(counts[:,:,0]*dup/up+counts[:,:,1]*ddown/down
                  -counts[:,:,2]*(dup+ddown)/stay)
        gradient = np.einsum("nkd,nk->d",model.X,local)+model.lam*w
    if not np.isfinite(value) or not np.isfinite(gradient).all():
        raise ArithmeticError("non-finite marked surrogate")
    return float(value),gradient


def em_step(model, weights, lower, upper, *, maxiter=100, max_backtracks=30):
    """Convex conditional M solve, then verify Q and observed-loss descent."""
    w = np.array(weights,dtype=float,copy=True)
    lower,upper = np.asarray(lower,dtype=float),np.asarray(upper,dtype=float)
    if (w.shape != (model.dim,) or lower.shape != w.shape or upper.shape != w.shape
            or not all(np.isfinite(v).all() for v in (w,lower,upper))
            or np.any(lower > upper) or np.any(w < lower) or np.any(w > upper)):
        raise ValueError("finite parameter box containing the iterate required")
    if any(isinstance(v,bool) or not isinstance(v,int) or v < 1 for v in (maxiter,max_backtracks)):
        raise ValueError("positive integer M-solve and line-search budgets required")
    with np.errstate(over="ignore",invalid="ignore"):
        corners = np.maximum(abs(np.minimum(model.X*lower,model.X*upper).sum(axis=-1)),
                             abs(np.maximum(model.X*lower,model.X*upper).sum(axis=-1)))
    if not np.isfinite(corners).all() or np.any(corners > model.grid.drift_limit*(1+2e-14)):
        raise ValueError("entire parameter box must satisfy the fixed drift contract")
    posterior = expected_event_counts(model,w)
    counts = posterior["counts"]
    before = model.objective(w)
    q_before,_ = surrogate_value_gradient(model,w,counts)
    calls = 0
    def objective(candidate):
        nonlocal calls
        calls += 1
        return surrogate_value_gradient(model,candidate,counts)
    solved = minimize(objective,w,jac=True,method="L-BFGS-B",bounds=list(zip(lower,upper)),
        options={"maxiter":maxiter,"ftol":1e-13,"gtol":1e-9,"maxls":30})
    proposed = np.asarray(solved.x)
    if not np.isfinite(proposed).all() or np.any(proposed < lower) or np.any(proposed > upper):
        raise ArithmeticError("conditional optimizer returned an invalid parameter vector")
    q_proposed,grad_proposed = surrogate_value_gradient(model,proposed,counts)
    stationarity = float(np.max(abs(proposed-np.clip(proposed-grad_proposed,lower,upper))))
    after, q_after, alpha, accepted, trials = before,q_before,0.,False,0
    updated = w.copy()
    for bt in range(max_backtracks):
        trial_alpha = .5**bt
        candidate = w+trial_alpha*(proposed-w)
        q_trial,_ = surrogate_value_gradient(model,candidate,counts)
        loss_trial = model.objective(candidate)
        trials += 1
        if q_trial <= q_before and loss_trial <= before:
            updated,after,q_after,alpha,accepted = candidate,loss_trial,q_trial,trial_alpha,True
            break
    if after > before or q_after > q_before:
        raise ArithmeticError("marked EM accepted an increasing objective")
    converged = bool(solved.success and stationarity <= 1e-7 and accepted and alpha == 1.)
    audit = dict(before=before,after=after,q_before=q_before,q_after=q_after,
        q_proposed=q_proposed,accepted=accepted,step_alpha=alpha,step_norm=float(np.linalg.norm(updated-w)),
        m_step_solver_success=bool(solved.success),m_step_converged=converged,
        m_step_message=str(solved.message),m_step_iterations=int(getattr(solved,"nit",0)),
        m_step_projected_gradient=stationarity,surrogate_optimizer_calls=calls,
        observed_objective_calls=1+trials,backtracking_trials=trials,
        posterior_event_total=float(counts.sum()),finite_event_cap=posterior["event_cap"],
        update_kind="conditional_M_step" if converged else "GEM_or_no_progress")
    return updated,audit
