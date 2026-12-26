"""One public lottery at dispatch. All subsequent controls stay contingent and causal."""
import json
import sys
from conditional import conditional
import numpy as np
from scipy.optimize import linprog
from feedback import ROOT, FROZEN, RISK, plan, evaluate, exits

ERROR = 1.e-4


def portfolio(d, coeff, gain, epsilon, margin=0.):
    """Maximize gain under a robust all-truth quality floor.

    d is the change in physical prefix mass by policy and prefix. coeff is
    the fitted quality by prefix and true code. Leftover weight stays at the
    baseline. A common error table is bounded entrywise by epsilon.
    """
    q = len(d)
    change = d @ coeff - margin
    live = np.flatnonzero(np.abs(d).max(0) > 1.e-14)
    # A missing coordinate is explicitly charged at its maximum possible cost.
    tail = np.abs(np.delete(d,live,axis=1)).sum(-1)
    h = d[:,live]
    l = len(live)
    if gain.max()<=1.e-12:
        return np.zeros(q), max(gain.max(),0.)
    a = np.block([[np.ones((1,q)),np.zeros((1,l))],
                  [-change.T+epsilon*tail,np.full((coeff.shape[1],l),epsilon)],
                  [h.T,-np.eye(l)],[-h.T,-np.eye(l)]])
    b = np.zeros(len(a))
    b[0] = 1.
    solve = linprog(-np.r_[1000*gain,np.zeros(l)],A_ub=a,b_ub=b,
                    options={"primal_feasibility_tolerance":1.e-9,
                             "dual_feasibility_tolerance":1.e-9})
    if not solve.success:
        raise ArithmeticError(solve.message)
    # Reproject inequality multipliers onto a verifiable dual certificate.
    m = coeff.shape[1]
    price = np.maximum(-solve.ineqlin.marginals[1:]/1000.,0.)
    lam = price[:m]
    cap = epsilon*lam.sum()
    shadow = np.clip(price[m:m+l]-price[m+l:],-cap,cap)
    upper = max(0.,(gain+change@lam-h@shadow).max())
    x = np.maximum(solve.x[:q],0.)
    x /= max(x.sum(),1.)
    floor = (x@change).min()-epsilon*np.abs(x@d).sum()
    # Reject if the returned binary64 point has too little slack. A slightly
    # tightened problem may recover an interior solution.
    if floor < (1.e-10 if not margin else -1.e-10) and x@gain>1.e-10:
        b[1:1+coeff.shape[1]] = -1.e-8
        solve = linprog(-np.r_[1000*gain,np.zeros(l)],A_ub=a,b_ub=b,
                        options={"primal_feasibility_tolerance":1.e-10,
                                 "dual_feasibility_tolerance":1.e-10})
        if solve.status==2:
            return np.zeros(q), upper
        if not solve.success:
            raise ArithmeticError(solve.message)
        x = np.maximum(solve.x[:q],0.)
        x /= max(x.sum(),1.)
        floor = (x@change).min()-epsilon*np.abs(x@d).sum()
    if floor < (1.e-10 if not margin else -1.e-10) or x@gain<=1.e-10:
        return np.zeros(q), upper
    return x, upper


def price(x,z,gamma):
    if gamma==0:
        return float(x@z)
    p = np.r_[max(1.-x.sum(),0.),x]
    return float(conditional(np.r_[0.,z],p,gamma).value)


def optimize(d, coeff, z, epsilon, gamma, intervals=4):
    """Evaluate the public lottery itself under the current recursive preference."""
    margin = 1.e-8 if gamma else 0.
    x,u = portfolio(d,coeff,z,epsilon,margin)
    if not gamma:
        return x, float(x@z), u
    best = price(x,z,gamma)
    if best < 1.e-10:
        best,x = 0.,np.zeros_like(z)
    if u <= 1.e-10:
        return x,best,u
    grid_upper = 0.
    for c in np.linspace(0.,u,intervals+1):
        base = -.5*gamma*c*c
        phi = np.where(z<=c+1/gamma, z-.5*gamma*(c-z)**2, c+.5/gamma)
        mix, bound = portfolio(d,coeff,phi-base,epsilon,margin)
        grid_upper = max(grid_upper,base+bound)
        gain = price(mix,z,gamma)
        if gain>max(best,1.e-10):
            x,best = mix,gain
    return x,best,min(u,grid_upper+gamma*(u/intervals)**2/8)


def test(graph, fitted, truth, stop, code, labels, charge=False):
    base = plan(graph,stop,update=FROZEN).policy
    best = plan(graph,stop).policy
    candidates = {"dynamic":best,
                  "low":{s:a[[0,0]] for s,a in base.items()},
                  "high":{s:a[[1,1]] for s,a in base.items()},
                  "mid":plan(graph,stop,risk=np.full_like(RISK,RISK.mean())).policy,
                  "neutral":plan(graph,stop,risk=None).policy}
    for label,pol in (("dynamic",best),("replan",base)):
        for k in range(1,5):
            candidates[f"{label}_{k}"] = {**pol, ROOT:np.full_like(pol[ROOT],k)}
    y0 = exits(graph,base)
    v0 = evaluate(graph,stop,base)
    d = np.stack([exits(graph,c)-y0 for c in candidates.values()],axis=2)
    gains = np.stack([evaluate(graph,stop,c)-v0 for c in candidates.values()],axis=2)
    realized = truth[:,code,labels]
    r0 = evaluate(graph,realized,base)
    external = np.stack([evaluate(graph,realized,c)-r0 for c in candidates.values()],axis=2)
    rows = []
    example = None
    for h,i in np.ndindex(v0.shape):
        dw = d[h,i]
        z = gains[h,i]
        g = fitted[:,code[i]]
        gamma = RISK[h] if charge else 0.
        x,value,upper = optimize(dw,g,z,ERROR,gamma)
        mixed = x@dw
        cert = (mixed@g).min()-ERROR*np.abs(mixed).sum()
        observed = (mixed@truth[:,code[i]]).min()
        any_single = ((dw@g).min(1)-ERROR*np.abs(dw).sum(1)>(1.e-8 if charge else 1.e-10)) & (z>1.e-10)
        direct = float(max(z[any_single],default=0.))
        if cert < -1.e-13 or observed < cert-1.e-12 or upper < max(value,direct)-1.e-10:
            raise ArithmeticError("floor or bound check")
        if value>0 and example is None:
            example = dict(request=i,code=int(code[i]),preference=h,
                           weights={name:float(v) for name,v in zip(candidates,x) if v>0.},
                           baseline=max(0.,1.-float(x.sum())),gain=value,
                           floor=float(cert),observed_min=float(observed))
        rows.append((value,float(cert),float(observed),int((x>1.e-9).sum()),direct,
                     float(upper-value),float(mixed@realized[:,i]),price(x,external[h,i],gamma)))
    raw = np.array(rows)
    return dict(candidates=list(candidates),roots=len(raw),applied=int((raw[:,0]>0).sum()),
                single_available=int((raw[:,4]>0).sum()),max_support=int(raw[:,3].max()),
                mean_best_single=float(raw[:,4].mean()),mean_gain=float(raw[:,0].mean()),
                max_gain=float(raw[:,0].max()),min_observed=float(raw[:,2].min()),
                mean_worst_truth=float(raw[:,2].mean()), max_certified_gap=float(raw[:,5].max()),
                mean_certified_gap=float(raw[:,5].mean()),
                realized_mean_gain=float(raw[:,6].mean()),external_nested_gain=float(raw[:,7].mean()),
                example=example)


def main():
    from portable import load
    from experiment import qualities
    from serve import train
    import torch
    torch.set_num_threads(1)
    gen = load(None)
    fitted = -.5*np.log(gen.cost)
    targets = [q.double().numpy() for q in train.dictionary("cpu")[1]]
    truth = qualities(list(gen.decoder.tiers()),targets)[0]
    assert abs(fitted-truth).max() < ERROR
    code = np.arange(64)
    stop = fitted[:,code,code]
    charge = "--charge" in sys.argv
    out = dict(epsilon=ERROR,code=test(gen.graph,fitted,truth,stop,code,code,charge))
    if charge:
        out.update(lottery="current risk",intercept_margin=1.e-8,grid_intervals=4)
    with torch.no_grad():
        for j,name in enumerate(("seen","heldout")):
            seed = 47501450+j
            x,y = train.dataset(512,seed,bool(j),"cpu")
            prob = gen.network.net(x,gen.network.tables).double().softmax(1).numpy()
            code = prob.argmax(1)
            labels = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
            stop = -.5*np.log(gen.moments(code,prob))
            out[name] = test(gen.graph,fitted,truth,stop.clip(0.,1.),code,labels,charge)
            out[name].update(seed=seed,correct=int((code==labels).sum()))
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
