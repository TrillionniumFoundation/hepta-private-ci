"""Paired Kaggle GPU test of timing-only direct edits and pooled likelihood BP."""
import json
import platform
import time
from pathlib import Path

import numpy as np
import torch


KEY = "hcsn-wald-terminal-edit-20261201-v2"
SEEDS = [98311, 121403, 203177, 300043]
TOL_NLL = 0.001
DTYPE = torch.float64
CENSOR_RATE = 0.6
TRUTH = np.array([
    [-.10,-.30], [.34,-.20], [-.25,.29], [.17,-.11],
    [.05,.13], [-.12,.22], [.14,-.09], [.11,.06]
])
METHODS = ["direct", "bp_wald", "bp_weibull", "direct_plus_bp"]
DEVICE = "cuda"


def clock():
    if DEVICE == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def data(rng, contexts, repeats):
    z = rng.uniform(-1,1,(contexts,5))
    x = np.column_stack([np.ones(contexts), z, z[:,1]*z[:,2], z[:,0]*z[:,4]])
    distance,speed = np.exp(x @ TRUTH).T
    event_time = rng.wald(distance[:,None]/speed[:,None],distance[:,None]**2,(contexts,repeats))
    censor = rng.exponential(1/CENSOR_RATE,size=event_time.shape)
    return x,np.minimum(event_time,censor),event_time<=censor


def upload(raw):
    return tuple(torch.as_tensor(a,device=DEVICE,dtype=DTYPE) for a in raw)


def direct_fit(dataset):
    x,t,e = dataset
    n = e.sum(dim=1)
    if n.min().item() < 3:
        raise ValueError("Too few uncensored times at one or more training keys")
    mean = (t*e).sum(dim=1)/n
    reciprocal = (e/t).sum(dim=1)/n
    distance = (reciprocal-mean.reciprocal()).rsqrt()
    tilted_speed = distance/mean
    probability = (n+0.5)/(t.shape[1]+1)
    speed_raw = tilted_speed + probability.log()/distance
    targets = torch.stack([distance.log(),speed_raw.clamp_min(0.03).log()],dim=1)
    # Weighted least squares with a tiny fixed diagonal ridge for numerical safety.
    gram = x.T @ (n[:,None]*x) + 1e-8*torch.eye(x.shape[1],dtype=DTYPE,device=DEVICE)
    w = torch.linalg.solve(gram,x.T @ (n[:,None]*targets))
    return w,dict(speed_floor_groups=int((speed_raw<0.03).sum().item()))


def nll(w,dataset,kind):
    x,t,observed = dataset
    if kind == "weibull":
        rate = (x @ w[:-1]).exp()[:,None]
        shape = w[-1].exp()
        log_survival = -rate*t**shape
        log_pdf = rate.log()+shape.log()+(shape-1)*t.log()+log_survival
    else:
        u,v = (x @ w).exp().T
        u,v = u[:,None],v[:,None]
        sqrt_t = t.sqrt()
        log_a = torch.special.log_ndtr((u-v*t)/sqrt_t)
        log_b = 2*u*v+torch.special.log_ndtr((-u-v*t)/sqrt_t)
        log_survival = log_a+(-(log_b-log_a).clamp_max(-1e-15).expm1()).log()
        log_pdf = u.log()-0.5*np.log(2*np.pi)-1.5*t.log()-(u-v*t).square()/(2*t)
    return -torch.where(observed.bool(),log_pdf,log_survival).mean()


def fit(method,raw):
    started = clock()
    dataset = upload(raw)
    transferred = clock()
    w,details = None,{}
    if method in ["direct","direct_plus_bp"]:
        w,details = direct_fit(dataset)
    calls = 0
    kind = "weibull" if method=="bp_weibull" else "wald"
    if method != "direct":
        if w is None:
            size = (raw[0].shape[1]+1,) if kind=="weibull" else (raw[0].shape[1],2)
            w = torch.zeros(size,dtype=DTYPE,device=DEVICE)
        w = w.detach().contiguous().requires_grad_(True)
        opt = torch.optim.LBFGS([w],lr=1.,max_iter=55,tolerance_grad=1e-7,
                                tolerance_change=1e-11,line_search_fn="strong_wolfe")
        def closure():
            nonlocal calls
            opt.zero_grad()
            value = nll(w,dataset,kind)
            value.backward()
            w.grad = w.grad.contiguous()
            calls += 1
            return value
        opt.step(closure)
    done = clock()
    return w.detach(),kind,dict(**details,closure_calls=calls,transfer_s=transferred-started,
                                fit_s=done-transferred,total_fit_s=done-started)


def main():
    origin = time.perf_counter()
    assert torch.cuda.is_available(), "Require a real allocated CUDA accelerator"
    torch.cuda.init()
    device = torch.cuda.get_device_name(0)
    assert "T4" in device, device
    # A synchronized matrix multiplication is recorded in addition to the device name.
    q = torch.arange(128,device=DEVICE,dtype=DTYPE).reshape(8,16)
    sentinel = (q @ q.T).sum().item()
    assert sentinel == 4150784.0
    initialized = clock()
    warm = data(np.random.default_rng(5125),48,64)
    for method in METHODS:
        fit(method,warm)
    warm_done = clock()
    rows = []
    for seed in SEEDS:
        for repeats in (64,256):
            train_source,test_source,order_source = np.random.SeedSequence([seed,repeats]).spawn(3)
            train = data(np.random.default_rng(train_source),256,repeats)
            test = data(np.random.default_rng(test_source),512,96)
            for method in np.random.default_rng(order_source).permutation(METHODS):
                w,kind,detail = fit(method,train)
                assessment = clock()
                test_gpu = upload(test)
                value = float(nll(w,test_gpu,kind).item())
                evaluation_s = clock()-assessment
                assert np.isfinite(value)
                rows.append(dict(seed=seed,repeats=repeats,method=str(method),heldout_nll=value,
                                 n_train_keys=256,n_test_keys=512,n_test_per_key=96,eval_s=evaluation_s,
                                 weights=w.cpu().tolist(),**detail))
    summary = {}
    for repeats in (64,256):
        pack = [row for row in rows if row["repeats"]==repeats]
        summary[repeats] = {}
        for method in METHODS:
            matched = [(next(r for r in pack if r["seed"]==k and r["method"]==method),
                        next(r for r in pack if r["seed"]==k and r["method"]=="bp_wald")) for k in SEEDS]
            summary[repeats][method] = dict(
                mean_nll=float(np.mean([a["heldout_nll"] for a,b in matched])),
                mean_fit_s=float(np.mean([a["total_fit_s"] for a,b in matched])),
                n_within_registered_nll_margin=sum(a["heldout_nll"]<=b["heldout_nll"]+TOL_NLL for a,b in matched),
                paired_nll_deltas=[a["heldout_nll"]-b["heldout_nll"] for a,b in matched])
    result = dict(key=KEY,torch=torch.__version__,cuda=torch.version.cuda,device=device,device_math=sentinel,
                  setup_s=initialized-origin,warmup_all_methods_s=warm_done-initialized,
                  wall_s=clock()-origin,python=platform.python_version(),dtype=str(DTYPE),censor_rate=CENSOR_RATE,
                  quality_tolerance=TOL_NLL,semantics="terminal first-passage time with exponential censoring",
                  summary=summary,rows=rows)
    Path("result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows",)}))


if __name__ == "__main__":
    main()
