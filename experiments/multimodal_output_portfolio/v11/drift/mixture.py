"""Convex calibration at V10's moment budget. Quantize for an 18-bit sampler."""
from review import (np, json, c, m, Path, sys, weights, scale, fit, predict,
                    residual_bank, PARAM, LIMIT, prior, observed, profile, aggregate, V10)
from scipy.optimize import minimize, linprog
from scipy.special import expit

# Each generator carries sixteen equiprobable innovations per label.
LEVELS = 1 << 12
EXPERTS = (
    ((.50, 0.), .70, .00, .00),
    ((.50, 0.), .70, .60, .00),
    ((.50, 0.), .70, .90, .25),
    ((.50, 0.), .70, 1.0, .65),
    ((.00, 0.), .35, .00, .00),
    ((.00, 0.), .35, .90, .25),
    ((1.0, 0.), .70, .00, .00),
    ((1.0, 0.), .70, .90, .25),
    ((1.0, .5), .70, .65, .20),
)
D = len(EXPERTS)
TEMP = .01
PENALTY = 3.


def generate(tr, original, seen):
    bank = residual_bank(tr,PARAM)
    values = []
    for spec in EXPERTS:
        centers = fit(tr,original,spec)
        values.append(predict(centers,seen,bank,spec))
    return [np.stack([t.reshape(len(t),4,16,-1) for t in parts],axis=2)
            for parts in zip(*values,strict=True)]


def sample_one(draw, law, counts):
    """One 18-bit number selects a label, policy, and its coupled innovation."""
    if type(draw) != int or not 0 <= draw < 1 << 18:
        raise ValueError("18-bit unsigned draw required")
    if counts.shape != (4,D) or counts.dtype.kind not in "iu" or counts.min() < 0:
        raise ValueError("invalid integer law")
    if not np.all(counts.sum(1)==LEVELS):
        raise ValueError("invalid normalization")
    label, rest = divmod(draw, 16*LEVELS)
    p, innovation = divmod(rest,16)
    policy = int(np.searchsorted(counts[label].cumsum(),p,side="right"))
    return [g[label,policy,innovation] for g in law]


def project(law, truth, w, cols):
    """Integrate the uniform innovations. Head associations are never shuffled."""
    groups = len(cols)
    q = 16*groups
    labels = np.repeat(cols // D,16)
    kernel = np.ones((q+4,q+4))
    gain = []
    for j,(x,t,z) in enumerate(zip(law,truth,w,strict=True)):
        a = x.reshape(4*D,16,-1)[cols].reshape(q,-1)
        dist = c.distance(np.concatenate([a,t])[None],z,j)[0]
        kernel *= np.exp(-dist/4)
        gain.append(np.exp(-dist[np.arange(q),q+labels]))
    same = kernel[:q,:q].reshape(groups,16,groups,16).mean((1,3))
    cross = kernel[:q,q:].reshape(groups,16,4).mean((1,2))
    shift = kernel[q:,q:].mean()
    h = same-cross[:,None]-cross[None,:]+shift
    risk = np.exp(m.ETA*(1.-.15*sum(gain)-.4*np.prod(gain,axis=0)))
    return h,risk.reshape(groups,16).mean(1)


def data(tr,train_seen,context,y,cols):
    w = scale(tr)
    used, risks = [], []
    for k in range(0,len(context),8):
        s = slice(k,k+8)
        laws = generate(tr,train_seen,context[s])
        for i,law in enumerate(zip(*laws,strict=True)):
            gram, cost = project(law,[t[k+i] for t in y],w,cols)
            used.append(gram)
            risks.append(cost)
    return np.stack(used),np.stack(risks)


def cost(u, gram, rows):
    d = gram@u
    h = d@u
    z = (h-LIMIT)/TEMP
    val = rows@(h+PENALTY*TEMP*np.logaddexp(0,z))
    grad = 2*(rows*(1+PENALTY*expit(z)))@d
    return val,grad


def round_policy(u,r,cap):
    """Largest remainders, then cheap adjacent switches until under the cap."""
    raw = (u*4*LEVELS).reshape(4,D)
    x = np.floor(raw).astype(np.int64)
    for i in range(4):
        x[i,np.argsort(x[i]-raw[i])[:LEVELS-int(x[i].sum())]] += 1
    while r@x.ravel() > cap*4*LEVELS:
        by = r.reshape(4,D)
        best = by.argmin(1)
        gains = by-by.min(1,keepdims=True)
        i,j = np.unravel_index(np.where(x>0,gains,-1).argmax(),x.shape)
        if gains[i,j] <= 0.:
            raise ValueError("no rounded feasible policy")
        x[i,j] -= 1
        x[i,best[i]] += 1
    assert np.all(x.sum(1)==LEVELS) and x.min()>=0
    return x


def calibrate(gram, risks, actor, cap):
    row = weights(actor)
    risk = row@risks
    eq = np.repeat(np.eye(4),D,axis=1)
    mass = np.full(4,.25)
    x = np.zeros((4,D))
    x[np.arange(4),risk.reshape(4,D).argmin(1)] = .25
    if risk@x.ravel() > cap:
        return dict(feasible=False, cheapest=float(risk@x.ravel()))
    ans = minimize(cost,x.ravel(),args=(gram,row),jac=True,method="SLSQP",
                   bounds=[(0.,.25)]*(4*D),options=dict(ftol=1.e-13,maxiter=2000),
                   constraints=[dict(type="eq",fun=lambda u:eq@u-mass,jac=lambda u:eq),
                                dict(type="ineq",fun=lambda u:cap-1.e-8-risk@u,
                                     jac=lambda u:-risk)])
    u = np.maximum(ans.x,0.).reshape(4,D)
    u = (u/u.sum(1,keepdims=True)/4).ravel()
    assert risk@u <= cap
    val,dy = cost(u,gram,row)
    # Any nonnegative price supplies a tangent lower bound.
    lp = linprog(np.r_[-mass,cap],A_ub=np.c_[eq.T,-risk],b_ub=dy,
                 bounds=[(None,None)]*4+[(0,None)])
    assert lp.success
    price = max(0.,float(lp.x[-1]))
    lower = val-dy@u-price*cap+.25*(dy+price*risk).reshape(4,D).min(1).sum()
    if not -1.e-9 <= val-lower < 1.e-5:
        raise ArithmeticError("loose calibration bound",val-lower,ans.message)
    count = round_policy(u,risk,cap)
    uq = count.ravel()/(4*LEVELS)
    rows = np.column_stack([gram@uq@uq,risks@uq])
    return dict(feasible=True, counts=count.tolist(), price=price, value=float(val),
                lower=float(lower),gap=float(val-lower),moment=float(risk@uq),
                rounded_value=float(cost(uq,gram,row)[0]),development=profile(rows,actor))


def run(bags, both, digest, saved):
    tr, dev = bags[:2]
    actor = np.concatenate([b[0] for b in bags[2:]])
    report = {}
    cap = json.loads((V10/"cap_lock.json").read_text())["cap"]
    if saved is not None:
        assert digest == saved["history"]
        base = prior(bags)
        y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    for mode,seen in both.items():
        if saved is None:
            spec = data(tr,seen[0],seen[1],dev[2],np.arange(4*D))
            report[mode] = calibrate(*spec,dev[0],cap)
        else:
            lock = saved["rules"][mode]
            if not lock["feasible"]:
                continue
            counts = np.array(lock["counts"])
            assert counts.dtype.kind in "iu" and counts.min()>=0 and np.all(counts.sum(1)==LEVELS)
            u = counts.ravel()/(4*LEVELS)
            kept = np.flatnonzero(u)
            h, r = data(tr,seen[0],seen[2]+seen[3],y,kept)
            q = u[kept]
            report[mode] = aggregate(np.column_stack([h@q@q,r@q]),actor,base)
    if saved is not None:
        return report
    return dict(cap=cap,history=digest,rules=report)


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("cache",type=Path)
    cli.add_argument("extra",type=Path)
    cli.add_argument("--history",type=Path)
    cli.add_argument("--lock",type=Path)
    args = cli.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    bags,both,_,digest = observed(args.cache,args.extra,args.history,lock and lock["history"])
    print(json.dumps(run(bags,both,digest,lock),allow_nan=False))
