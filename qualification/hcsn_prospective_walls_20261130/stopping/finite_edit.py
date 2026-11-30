"""Finite-amplitude execution of a four-state directly written running-cost vector."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import root, brentq
from scipy.sparse import diags, eye, kron, csr_matrix
from scipy.sparse.linalg import splu


def evaluate(walls, costs, generator, nx, nt, details=False):
    n = len(walls)
    r, delta, sigma, q, m, alpha, coupon, par, tax = .08,.02,.23,.09,1.,.6,6.39,61.68,.27
    mu = r-delta-sigma*sigma/2
    ordered = np.unique(np.log(walls))
    per_interval = 6
    pieces = [np.linspace(left,right,per_interval+1)[:-1] for left,right in zip(ordered,ordered[1:])]
    top = ordered[-1]+5*np.expm1(6*np.arange(nx+1)/nx)/np.expm1(6)
    x = np.concatenate([*pieces,top])
    v = np.exp(x)
    idx = per_interval*np.searchsorted(ordered,np.log(walls))
    stop = np.arange(len(x))[:,None]<=idx[None,:]
    fixed = stop.copy()
    fixed[-1,:] = True
    interior = (~fixed).ravel()
    hs = np.diff(x)
    left,right = hs[:-1],hs[1:]
    low,high = (sigma*sigma-mu*right)/(left*(left+right)), (sigma*sigma+mu*left)/(right*(left+right))
    space = diags((np.r_[low,0],np.r_[0,-low-high,0],np.r_[0,high]),(-1,0,1))
    full_identity = eye(len(x)*n,format="csr")
    dynamics = kron(space,eye(n))+kron(eye(len(x)),csr_matrix(generator))
    active = diags(interior.astype(float))
    fixed_m = diags(fixed.ravel().astype(float))
    def solve_matrix(discount):
        return splu((active@(discount*full_identity-dynamics)+fixed_m).tocsc())
    dt = m/nt
    debt_solve = solve_matrix(q+1/dt)
    debt = np.full((len(x),n),par/m)
    recover = np.broadcast_to(alpha*v[:,None]/m,debt.shape)
    def distant_debt(t):
        return coupon/(m*q)+(par/m-coupon/(m*q))*np.exp(-q*t)
    for j in range(nt):
        rhs = debt/dt+coupon/m
        rhs[stop] = recover[stop]
        rhs[-1] = distant_debt((j+1)*dt)
        debt = debt_solve.solve(rhs.ravel()).reshape((-1,n))
    equity_solve = solve_matrix(r)
    flow = delta*v[:,None]-(1-tax)*coupon-par/m+debt-costs[None,:]
    rhs = flow.copy()
    rhs[stop]=0
    rhs[-1]=v[-1]+(distant_debt(m)-(1-tax)*coupon-par/m)/r-np.linalg.solve(r*np.eye(n)-generator,costs)
    eq = equity_solve.solve(rhs.ravel()).reshape((-1,n))
    derivatives = []
    for i,node in enumerate(idx):
        h,k = hs[node],hs[node+1]
        derivatives.append(-(2*h+k)*eq[node,i]/(h*(h+k))+(h+k)*eq[node+1,i]/(h*k)-h*eq[node+2,i]/(k*(h+k)))
    if details:
        stop_flow = flow+eq@generator.T
        return {"wall":walls.tolist(),"wallSlopes":derivatives,
                "minContinuationEquity":float(eq[~stop].min()),"maxStoppingFlow":float(stop_flow[stop].max())}
    return derivatives


def solve(costs, generator, nx, nt):
    # This fixed starting guess does not use the desired wall locations.
    x0 = 67.4+np.array([.12,.04,-.13,-.05])
    fit = root(lambda b:evaluate(b,costs,generator,nx,nt),x0,tol=1e-9)
    if not fit.success: raise RuntimeError(fit.message)
    info = evaluate(fit.x,costs,generator,nx,nt,True)
    if max(abs(np.array(info["wallSlopes"])))>0.00002: raise RuntimeError(info)
    if info["minContinuationEquity"]< -1e-8 or info["maxStoppingFlow"]>=0: raise RuntimeError(info)
    return fit.x,info


def main():
    spec = json.loads(Path(__file__).with_name("chain_result.json").read_text())
    target,edit,generator = map(np.asarray,(spec["target"],spec["costEdit"],spec["generator"]))
    rows = []
    for nx,nt,amp in ((300,400,1),(650,900,1),(650,900,.5)):
        plus,high = solve(amp*edit,generator,nx,nt)
        minus,low = solve(-amp*edit,generator,nx,nt)
        zero = np.zeros(len(generator))
        baseline = brentq(lambda b:evaluate(np.full(len(generator),b),zero,generator,nx,nt)[0],65,70)
        observed = (plus-minus)/(2*amp)
        forward = (plus-baseline)/amp
        rows.append({"space":nx,"time":nt,"amplitude":amp,"positive":high,"negative":low,
                     "baseline":float(baseline),"positiveChangePerUnit":forward.tolist(),
                     "maxPositiveTargetError":float(np.max(abs(forward-target))),
                     "secant":observed.tolist(),"maxTargetError":float(np.max(abs(observed-target)))})
    assert max(r["maxTargetError"] for r in rows[-2:])<.001
    print(json.dumps({"target":target.tolist(),"costEdit":edit.tolist(),"rows":rows},indent=2))


if __name__ == "__main__":
    main()
