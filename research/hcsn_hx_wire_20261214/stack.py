"""Two streams, two layers. Recover the lower layer's adjoint from its wire."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.special import softmax
from sklearn.metrics import roc_auc_score, average_precision_score

import flow
from experiment import adam, load_data, metrics

PAIRS = {"dual": ("hx","hx"), "tangent": ("linear","linear"),
         "mixed": ("excitable","hx"), "leak": ("leak","leak")}


def init(mode, seed, h=16):
    rng = np.random.default_rng(seed)
    k1, k2 = PAIRS[mode]
    weights = {}
    for prefix, d in (("audio",16), ("digits",8)):
        p = flow.init(k1, d, h, 10, rng)
        for name in ("win", "b", "w"):
            weights[prefix+"_"+name] = p[name]
    weights.update(flow.init(k2,h,h,10,rng))
    return weights


def reverse_wire(kind, p, x, m, upstream):
    """Recover each pre-update margin. Backward needs no adaptation tape."""
    n,t,d = x.shape
    h = m.shape[2]
    prev = np.zeros_like(m)
    prev[:,1:] = m[:,:-1]
    v = np.tanh(x@p["win"]+prev@p["w"]+p["b"])
    g = {"hx":.65, "linear":.65, "excitable":1.8, "leak":0.}[kind]
    margin = np.full_like(m,.32)
    margin[:,1:] += (.25/.65)*(m[:,:-1]-.35*prev[:,:-1])
    if kind in ("linear","leak"):
        jac = 1-.38*(1+(.8*flow.DC0 if g else 0)+g*flow.DP0)
        feedback = .152*g*flow.DP0
    else:
        _, _, dc, dp = flow.forces(margin)
        jac = 1-.38*(1+.8*dc+g*dp)
        feedback = .152*g*dp
    u = np.empty_like(m)
    dm = dx = da = 0.
    for j in reversed(range(t)):
        dm = dm + upstream[:,j]
        dx = dx + 2.6*dm
        u[:,j] = dx*(.38*.45)*(1-v[:,j]**2)
        dm = .35*dm + u[:,j]@p["w"].T
        if kind in ("linear", "leak"):
            dx, da = dx*jac+da*feedback, .38*dx+.848*da
        else:
            dx, da = dx*jac[:,j]+da*feedback[:,j], .38*dx+.848*da
    return dict(win=x.reshape(n*t,d).T@u.reshape(n*t,h),
                w=prev.reshape(n*t,h).T@u.reshape(n*t,h), b=u.sum((0,1)))


def run(mode, params, domain, x, y=None, *, mute=False):
    k1, k2 = PAIRS[mode]
    lower = {k:params[domain+"_"+k] for k in ("win","b","w")}
    # Dummy empty readout, with zero parameters and zero output width.
    lower.update(out=np.empty((2*len(lower["b"]),0)),bias=np.empty(0))
    s = flow.run(k1,lower,x)[3]
    wire = s["wire"]
    if mute:
        wire = np.zeros_like(wire)
    out, f, _, ss = flow.run(k2,params,wire)
    if y is None:
        return out, f, [s["down_per_cell_step"],ss["down_per_cell_step"]]
    if mute:
        raise ValueError("muted runs are diagnostic only")
    dy = softmax(out, axis=1)
    dy[np.arange(len(y)),y] -= 1
    _,_,grad,tape = flow.run(k2,params,wire,dy/len(x),input_grad=True)
    g = reverse_wire(k1,lower,x,wire,tape["dX"])
    grad.update({domain+"_"+k:v for k,v in g.items()})
    return grad


def gradcheck():
    rng = np.random.default_rng(1010)
    x = rng.normal(size=(2,7,8))
    y = np.array([5, 9])
    maxima = {}
    for mode in PAIRS:
        p = init(mode,13,4)
        grad = run(mode,p,"digits",x,y)
        gaps = []
        for key, g in grad.items():
            for ix in np.ndindex(g.shape):
                saved = p[key][ix]
                vals = []
                for sign in (1,-1):
                    p[key][ix] = saved+sign*1e-6
                    pred = run(mode,p,"digits",x)[0]
                    vals.append(-np.log(softmax(pred,axis=1)[np.arange(2),y]).mean())
                p[key][ix] = saved
                gaps.append(abs((vals[0]-vals[1])/2e-6-g[ix]))
        maxima[mode] = float(max(gaps))
    if max(maxima.values()) > 1e-7:
        raise AssertionError(maxima)
    return maxima


def fit(mode, seed, datasets):
    rng = np.random.default_rng(seed+900)
    start = perf_counter()
    p = init(mode,seed)
    mom, vel = [{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    step = 0
    for _ in range(30):
        orders = {k:rng.permutation(len(d[0][1])) for k,d in datasets.items()}
        for i in range(10):
            total = {k:np.zeros_like(v) for k,v in p.items()}
            for k, data in datasets.items():
                x,y,_ = data[0]
                ix = np.array_split(orders[k],10)[i]
                grad = run(mode,p,k,x[ix],y[ix])
                for name,g in grad.items():
                    total[name] += .5*g
            step += 1
            adam(p,total,mom,vel,step)
    elapsed = perf_counter()-start
    r = dict(kind=mode,seed=seed,train_s=elapsed,params=sum(v.size for v in p.values()))
    probs, reps, labels = [], [], []
    for domain,data in datasets.items():
        x,y,group = data[2]
        logits, h, spike = run(mode,p,domain,x)
        z = run(mode,p,domain,x,mute=True)[0]
        if np.max(np.ptp(z,axis=0)) > 1e-12:
            raise ValueError("input leakage")
        r[domain] = {**metrics(logits,y,group), "crossings":spike,
                    "muted_acc":float((z.argmax(1)==y).mean())}
        probs.append(softmax(logits,axis=1))
        reps.append(h/np.maximum(1e-10,np.linalg.norm(h,axis=1,keepdims=True)))
        labels.append(y)
    same = (labels[0][:,None] == labels[1][None,:]).ravel()
    for name,z in (("cosine",reps),("posterior",probs)):
        score = (z[0]@z[1].T).ravel()
        r[name] = dict(auc=float(roc_auc_score(same,score)),
                       ap=float(average_precision_score(same,score)),
                       prevalence=float(same.mean()))
    return r


if __name__ == "__main__":
    report = {"grad":gradcheck(), "results":[]}
    data = {k:load_data(k) for k in ("audio","digits")}
    for seed in (13,41,97):
        for mode in PAIRS:
            row = fit(mode,seed,data)
            print(seed,mode,row["audio"]["acc"],row["digits"]["acc"],row["cosine"]["auc"],flush=True)
            report["results"].append(row)
    Path("stack.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
