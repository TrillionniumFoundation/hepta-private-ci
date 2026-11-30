"""Two-price inversion, independent BVP, anchored edits and a task-label control."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.integrate import solve_bvp
from scipy.linalg import null_space
from scipy.optimize import brentq, least_squares
from scipy.special import log_ndtr, ndtr
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits


def load_source(path, digest):
    import sys
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"unexpected pricing source {path}")
    spec = importlib.util.spec_from_file_location("hcsn_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Chart:
    def __init__(self, law, prices, put):
        self.base = prices(law)
        self.put = put
        p = self.base
        recovery = law.recovery*p.boundary/law.maturity
        if not 0 < p.boundary or recovery > min(p.par, p.c/p.q):
            raise ValueError("requires verified sufficient obstacle region")

    def quote(self, x, scale=1.):
        p = self.base
        return scale*np.array([p.equity(x), float(self.put(x, p.boundary, p.gamma))])

    def inverse(self, equity, put):
        if not np.isfinite([equity, put]).all() or min(equity, put) <= 0:
            raise ValueError("two strictly positive individual continuation quotes required")
        target = np.log(equity)-np.log(put)
        p = self.base
        def objective(x):
            e = p.equity(x)
            if e <= 0:
                return -np.inf
            return np.log(e) + np.log(p.gamma/p.boundary) + p.gamma*x - target
        hi = .5
        while objective(hi) < 0:
            hi *= 2
        x = brentq(objective, 0., hi, xtol=2e-14, rtol=2e-14)
        return x, np.log(put*p.gamma/p.boundary)+p.gamma*x

    def jacobian(self, x, log_scale):
        # With J=integral from x to infinity of e^(-eta*y)*cash(y)dy,
        # the ODE factorization gives E'+gamma*E=exp(eta*x)*J/(sigma^2/2).
        p = self.base
        e, q = self.quote(x, np.exp(log_scale))
        derivative = (2*np.exp(log_scale+p.eta*x)*p.cash_integral(p.eta,x,np.inf)
                      /p.var-p.gamma*e)
        return np.array([[derivative, e],[-p.gamma*q, q]])


def independent_bvp(law):
    # Solve the free-boundary ODE with b as an unknown along with the equity.
    # The large-x Robin condition is exact up to the Gaussian default tail there.
    p = law
    a = p.r-p.payout-p.sigma**2/2
    var = p.sigma**2
    disc = p.r+p.premium
    speed = np.sqrt(a*a+2*p.r*var)
    gamma = (a+speed)/var
    tilt = np.sqrt(a*a+2*disc*var)
    w = p.sigma*np.sqrt(p.maturity)
    face = p.principal/p.maturity
    coupon = p.coupon/p.maturity
    issue = np.exp(-disc*p.maturity)*(face-coupon/disc)
    cost = (1-p.tax)*p.coupon + (-np.expm1(-disc*p.maturity))*(face-coupon/disc)
    cap = 4+8*w + 2*(abs(a)+abs(tilt))*p.maturity
    def equations(x, y, unknown):
        b = unknown[0]
        def transform(z):
            return (np.exp((z-a)*x/var+log_ndtr((-x-z*p.maturity)/w))
                    + np.exp((-z-a)*x/var+log_ndtr((-x+z*p.maturity)/w)))
        flow = p.payout*b*np.exp(x)-cost-issue*transform(a)+(p.recovery*b/p.maturity-coupon/disc)*transform(tilt)
        return np.stack([y[1],2*(p.r*y[0]-a*y[1]-flow)/var])
    def boundary(left,right,unknown):
        b = unknown[0]
        return np.array([left[0], left[1],
                         (right[1]+gamma*right[0])/np.exp(cap) -(1+gamma)*b +gamma*cost/p.r/np.exp(cap)])
    x = np.linspace(0,cap,300)
    cur = np.exp(x)-1-x
    out = solve_bvp(equations,boundary,x,np.stack((cur,np.expm1(x))),p=[p.principal],tol=2e-8,max_nodes=25000)
    if not out.success:
        raise RuntimeError(out.message)
    return out


def compare_contracts(prices, put):
    rows=[]
    for sigma in (.18,.31):
        for maturity in (.4,1.8,3.2):
            for premium in (0.,.021):
                for recovery in (.04,.22):
                    p=prices.Contract(r=.065,payout=.035,sigma=sigma,maturity=maturity,premium=premium,
                                      recovery=recovery,coupon=5.6,principal=57.,tax=.19)
                    chart = Chart(p,prices.Prices,put)
                    ref = independent_bvp(p)
                    b = chart.base.boundary
                    coordinates=[]; value_errors=[]; jac_errors=[]; scale_errors=[]
                    for x in (.017,.13,.5,1.2):
                        value_errors.append((chart.base.equity(x)-ref.sol(x)[0])/(1+abs(ref.sol(x)[0])))
                        for s in (.73,1.,1.47):
                            actual=Chart(replace(p,coupon=p.coupon*s,principal=p.principal*s),prices.Prices,put)
                            quotes=actual.quote(x)
                            scale_errors.append(max(abs(quotes-chart.quote(x,s))/(1+abs(quotes))))
                            xr, lr=chart.inverse(*quotes)
                            coordinates.append(max(abs(xr-x),abs(lr-np.log(s))))
                        j=chart.jacobian(x,0)
                        h=1e-5
                        fd=(chart.quote(x+h)-chart.quote(x-h))/(2*h)
                        jac_errors.append(max(abs(fd-j[:,0])/(1+abs(j[:,0]))))
                    rows.append(dict(sigma=sigma,maturity=maturity,premium=premium,recovery=recovery,
                                     b=b,bvp_boundary_relative=abs(b-ref.p[0])/b,
                                     equity_bvp_scaled=max(abs(np.array(value_errors))),
                                     structured_jacobian_fd_scaled=max(jac_errors),
                                     raw_pair_inverse_absolute=max(coordinates),
                                     direct_repricing_scaled=max(scale_errors)))
    return rows


def chart_timing(chart, repeats=7):
    # Timings include all inversions and solves. No teacher parameters enter estimating.
    rng=np.random.default_rng(401)
    n,d,k=26,19,7
    h=rng.normal(0,.16,(n,d))
    h[:,0]=1.
    anchors=h[:k]
    edit=h[k:k+7]
    probe=h[k+7:]
    w=rng.normal(0,.06,(d,2)); w[0]=(-1.3,.04)
    null=null_space(anchors)
    delta=null @ rng.normal(0,.1,(null.shape[1],2))
    def forward(keys,W):
        coords=keys@W
        return np.stack([chart.quote(np.exp(a),np.exp(l)) for a,l in coords])
    targets=forward(edit,w+delta)
    def solve():
        z=np.array([chart.inverse(*pair) for pair in targets])
        z[:,0]=np.log(z[:,0])
        return w+null@np.linalg.lstsq(edit@null,z-edit@w,rcond=None)[0]
    def fit_raw_quotes():
        # Minimize both raw price errors using their full chain-rule Jacobian.
        # Restrict the parameter update to the reachable row space, which also
        # picks the minimum-norm lift and makes this a square LM problem.
        basis = null_space(anchors)
        _, _, vh = np.linalg.svd(edit @ basis, full_matrices=False)
        lift = basis @ vh.T
        reduced_keys = edit @ lift
        parent_logits = edit @ w
        def residual(v):
            z = parent_logits + reduced_keys @ v.reshape((-1,2))
            return (np.stack([chart.quote(np.exp(a), np.exp(l)) for a,l in z])-targets).ravel()
        def jacobian(v):
            z = parent_logits + reduced_keys @ v.reshape((-1,2))
            local = np.stack([chart.jacobian(np.exp(a),l) @ np.diag([np.exp(a),1.]) for a,l in z])
            return np.einsum("nij,nk->nikj", local, reduced_keys).reshape((2*len(edit),-1))
        answer = least_squares(residual, np.zeros(2*reduced_keys.shape[1]), jac=jacobian, method="lm",
                               ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=200)
        if not answer.success:
            raise RuntimeError(answer.message)
        return w+lift @ answer.x.reshape((-1,2)), answer.nfev, answer.njev
    clocks=[]; lm_clocks=[]
    for replay in range(repeats):
        for arm in (("direct","lm") if replay % 2 else ("lm","direct")):
            start=perf_counter()
            if arm=="direct":
                # Direct timing includes constructing the anchor null space.
                null=null_space(anchors)
                fitted=solve()
                clocks.append(perf_counter()-start)
            else:
                lm, nfev, njev=fit_raw_quotes()
                lm_clocks.append(perf_counter()-start)
    # Full-rank incompatible example: contradictory log-margin targets at a repeated key.
    dup=np.vstack((edit[0],edit[0]))
    conflict=np.array([[1.,0.],[-1.,0.]])
    best=np.linalg.lstsq(dup@null,conflict,rcond=None)[0]
    return dict(anchor_count=k,edit_count=len(edit),free_feature_dimension=int(null.shape[1]),
                target_max_abs=float(abs(forward(edit,fitted)-targets).max()),
                anchor_max_abs=float(abs(forward(anchors,fitted)-forward(anchors,w)).max()),
                unseen_max_abs_change=float(abs(forward(probe,fitted)-forward(probe,w)).max()),
                incompatible_duplicated_key_frobenius=float(np.linalg.norm(dup@null@best-conflict)),
                exact_linear_algebra_minimum=float(np.sqrt(2.)),
                median_direct_update_s=float(np.median(clocks)),direct_timings_s=clocks,
                median_full_jacobian_lm_s=float(np.median(lm_clocks)),lm_timings_s=lm_clocks,
                lm_nfev=nfev,lm_njev=njev,lm_target_max_abs=float(abs(forward(edit,lm)-targets).max()),
                lm_anchor_max_abs=float(abs(forward(anchors,lm)-forward(anchors,w)).max()),
                weights_difference_between_methods=float(abs(lm-fitted).max()))


def digits_control(chart):
    data=load_digits()
    keys=np.column_stack([np.ones(len(data.target)), data.data/16])
    rows=[]
    low=chart.quote(.15,1.20); high=chart.quote(.55,.80)
    encoded=np.array([chart.inverse(*q) for q in (low,high)])
    encoded[:,0]=np.log(encoded[:,0])
    for split in (173,199,353,727,433):
        tr,te=train_test_split(np.arange(len(keys)),test_size=.3,stratify=data.target,random_state=split)
        labels=np.eye(10)[data.target[tr]]; x=keys[tr]
        penalty=np.eye(x.shape[1])*0.1; penalty[0,0]=0
        kernel=np.linalg.solve(x.T@x+penalty,x.T)
        linear=keys[te]@(kernel@labels)
        u=encoded[0]+labels[:,:,None]*(encoded[1]-encoded[0])
        out=(keys[te]@(kernel@u.reshape((len(tr),-1)))).reshape(len(te),10,2)
        raw=out[:,:,0]
        predicted=raw.argmax(axis=1)
        # Check actual two-quote scores through the native pricing path for every held prediction.
        score=np.array([[np.log(q[0]/q[1]) for q in (chart.quote(np.exp(a),np.exp(l)) for a,l in sample)]
                        for sample in out])
        rows.append(dict(split=split,train=len(tr),test=len(te),correct=int((predicted==data.target[te]).sum()),
                         disagreements_vs_linear=int((predicted!=linear.argmax(axis=1)).sum()),
                         quote_forward_disagreements=int((score.argmax(axis=1)!=predicted).sum()),
                         max_coordinate_residual=float(abs(raw-(encoded[0,0]+(encoded[1,0]-encoded[0,0])*linear)).max())))
    return dict(rows=rows,description="sklearn digits stratified repeated splits; 64 raw pixels plus intercept; 0.1 ridge")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("native",type=Path,help="audited runtime/src/hepta_continuous_spiking")
    parser.add_argument("--out",type=Path,default=Path("results.json"))
    args=parser.parse_args()
    prices=load_source(args.native/"pricing.py","fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35")
    put=load_source(args.native/"put_pricing.py","f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac").common_wall_put
    with threadpool_limits(limits=1):
        chart=Chart(prices.Contract(),prices.Prices,put)
        grid=compare_contracts(prices,put)
        result=dict(source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    off_baseline=grid, conditioning=[dict(x=x,cond=float(np.linalg.cond(chart.jacobian(x,0))))
                      for x in (1e-1,1e-2,1e-3,1e-4)],
                    edit=chart_timing(chart),digits=digits_control(chart))
    args.out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
