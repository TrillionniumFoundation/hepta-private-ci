"""Two-generation sequential selection with exact finite population scoring."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


N, H, SEED = 512, 1024, 6122408
FEE = 4
TRAIN = 32
LIFE = 10000
BETS = (1/16, 1/8, 1/4, 1/2, 3/4)
ARMS = ("frozen", "sequential", "endpoint", "always_refit", "pooled",
        "cutoff", "raw_local", "oracle")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def mean_se(x):
    require(x.shape == (N,) and np.isfinite(x).all(), "paired estimand")
    return [float(x.mean()), float(x.std(ddof=1)/math.sqrt(N))]


def stopping(x, torch):
    """The GPU evaluates all potential prefixes. Only prefixes through stopping count as reads."""
    if torch:
        x = torch.as_tensor(x, device="cuda", dtype=torch.float64)
        total = torch.zeros_like(x)
        for bet in BETS:
            total += torch.cumprod(1+bet*x, dim=1)
        require(total.is_cuda and bool(torch.isfinite(total).all()), "device process")
        total = total.cpu().numpy()
    else:
        total = sum(np.cumprod(1+bet*x, axis=1) for bet in BETS)
    crossed = total >= 40*len(BETS)
    accepted = crossed.any(axis=1)
    return accepted, np.where(accepted, crossed.argmax(axis=1)+1, H)


def fit(data):
    # full observations for all views. axes are replica, view, confidence, sample.
    y = data.astype("int64").sum(axis=3)
    aggregate = y.sum(axis=1, keepdims=True)
    prior = aggregate-y
    shrunk = (6*y + prior) > (TRAIN+16)*FEE*6
    require(np.array_equal(shrunk, (y+16*prior/(3*TRAIN)) > (TRAIN+16)*FEE), "exact prior")
    cut = np.concatenate((np.zeros_like(y[:,:,:1]), (y-FEE*TRAIN).cumsum(2)),axis=2)
    return dict(always_refit=shrunk, raw_local=y>FEE*TRAIN,
                pooled=np.broadcast_to(aggregate > 4*TRAIN*FEE, y.shape),
                cutoff=np.arange(6)[None,None,:] < cut.argmax(2)[:,:,None])


def sample_transition(new, old, mu, location, outcome):
    difference = new.astype("int64")-old.astype("int64")
    d = difference.reshape(N,24)
    m = np.broadcast_to(mu,new.shape).reshape(N,24)
    ids = np.argsort(d==0,axis=1,kind="stable")
    n = np.count_nonzero(d,axis=1)[:,None]
    ix = np.take_along_axis(ids,location%np.maximum(n,1),axis=1)
    gain = np.where(outcome < 32+np.take_along_axis(m,ix,axis=1),32,-32)-FEE
    signs = np.take_along_axis(d,ix,axis=1)
    require(np.array_equal(np.abs(signs), np.broadcast_to(n>0, signs.shape)), "support")
    return gain*signs, n.ravel(), (d*(m-FEE)).sum(axis=1)


def select(arm, parent, proposal, mu, ix, coins, torch):
    observed, size, advantage = sample_transition(proposal,parent,mu,ix,coins)
    if arm == "sequential":
        accepted, length = stopping(observed/36,torch)
    else:
        accepted = observed.sum(axis=1)>0
        length = np.full(N,H)
    reads = np.where(size>0,length,0)
    require(not np.any(accepted & (size==0)), "cannot adopt identical policy")
    policy = np.where(accepted[:,None,None], proposal, parent)
    bad = accepted & (advantage<=0)
    return policy, reads, bad, dict(
        adopted=int(accepted.sum()), negative=int((accepted & (advantage<0)).sum()),
        null=int((accepted & (advantage==0)).sum()), different=int((size>0).sum()),
        reads=int(reads.sum()), avg_B_reads=float(reads.mean()),
        genuine_opportunities=int((advantage>0).sum()))


def trial(rng, offsets, torch, transcript):
    template = np.broadcast_to(np.arange(6)<3,(N,4,6)).copy()
    arms = {key:template for key in ARMS}
    bad = {key:np.zeros(N,dtype=bool) for key in ("sequential","endpoint")}
    value = {}
    adjusted = {key:np.zeros(N) for key in ARMS}
    log = []
    for shift in offsets:
        mu = np.array([16,12,7,3,0,-6])[None,None,:] + np.array(shift)[None,:,None]
        train = np.where(rng.integers(64,size=(N,4,6,TRAIN))<32+mu[...,None],32,-32)
        fitted = fit(train)
        # Uniform disagreement rank for every possible disagreement count.
        location = rng.integers(math.lcm(*range(1,25)),size=(N,H),dtype="int64")
        outcome = rng.integers(64,size=(N,H))
        history = {}
        reads = {key:0 for key in ARMS}
        for key in bad:
            arms[key], reads[key], worse, history[key] = select(
                key,arms[key],fitted["always_refit"],mu,location,outcome,torch)
            bad[key] |= worse
            transcript.update(reads[key].astype("<i8").tobytes())
        arms.update(fitted)
        arms["oracle"] = np.broadcast_to(mu>FEE,template.shape)
        for key,q in arms.items():
            transcript.update(q.astype("u1").tobytes())
            value[key] = (q*(mu-FEE)).mean(axis=(1,2))
            overhead = 0 if key in ("frozen","oracle") else TRAIN*24+reads[key]
            adjusted[key] += (value[key]-FEE*overhead/LIFE)/2
        require(all((v<=value["oracle"]+1e-12).all() for v in value.values()), "oracle")
        history["value"] = {key:mean_se(v) for key,v in value.items()}
        log.append(history)

    def diff(values):
        return {k:mean_se(values["sequential"]-v) for k,v in values.items() if k!="sequential"}

    return dict(history=log, adverse_lineages={k:int(v.sum()) for k,v in bad.items()},
                generation2_minus=diff(value), adjusted_minus=diff(adjusted),
                adjusted={k:mean_se(v) for k,v in adjusted.items()})


def run(device):
    start = time.monotonic()
    torch = None
    if device=="cuda":
        import torch
        name = torch.cuda.get_device_name(0)
        require("T4" in name, "T4 required")
    else:
        require(device=="cpu", "explicit reference")
        name = "numpy"
    rng = np.random.default_rng(SEED)
    equal = [0]*4
    medium = [-9,-3,3,9]
    strong = [-15,-5,5,15]
    transcript = sha256()
    results = {k:trial(rng,v,torch,transcript) for k,v in {
        "equal":[equal,equal],"medium":[medium,medium],"strong":[strong,strong],
        "reverse":[medium,medium[::-1]]}.items()}
    calibration = rng.integers(2,size=(N,H))*2-1
    flag, length = stopping(calibration,torch)
    transcript.update(length.astype("<i8").tobytes())
    return dict(seed=SEED,n=N,budget=H,fee=FEE,horizon=LIFE,device=name,
                numpy=np.__version__,pytorch=torch.__version__ if torch else None,
                policy_and_length_sha256=transcript.hexdigest(),
                null_accepts=int(flag.sum()),null_reads=int(length.sum()),
                supports={k:all(t["adjusted_minus"][k][0] > 3*t["adjusted_minus"][k][1]
                                for t in results.values()) for k in ("frozen","endpoint")},
                results=results,seconds=time.monotonic()-start)


if __name__=="__main__":
    # Cloud runner arguments are not Python application arguments.
    reference = "--numpy-reference" in sys.argv[1:]
    obj = run("cpu" if reference else "cuda")
    artifact = "evidence_cpu.json" if reference else "result.json"
    with Path(artifact).open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    print(obj["device"],obj["policy_and_length_sha256"],obj["supports"])
