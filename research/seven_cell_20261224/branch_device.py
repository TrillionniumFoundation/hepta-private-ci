"""Relearn the sparse KT tree for every order using only public grouped counts."""
import base64
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

RAW = "@INPUT@"
PIN = "@SHA@"
SEED = 61224107
S = 1024
T = 114
Q = 1<<22
NAMES = [f"kt{i}" for i in range(9)]+["shrink","mixture"]


def orders():
    rng = np.random.Generator(np.random.PCG64(SEED))
    return np.stack([np.arange(T)]+[rng.permutation(T) for _ in range(S)])


def arrays(table):
    leaves = list(map(tuple,table["paths"]))
    roster = table["tasks"]
    n = len(leaves)
    routes, children, levels = [], [], []
    for d in range(9):
        ids = {p:j for j,p in enumerate(sorted({k[:d] for k in leaves}))}
        routes.append(np.array([ids[k[:d]] for k in leaves],dtype=np.int64))
        c = np.zeros((T,len(ids),2),dtype=np.int64)
        for t,row in enumerate(roster):
            for j,a,b in row:
                i = routes[d][j]
                c[t,i] += (a,b)
        levels.append(c)
        if d:
            groups = [[] for _ in parents]
            for path,m in ids.items():
                groups[parents[path[:-1]]].append(m)
            size = max(map(len,groups))
            children.append(np.array([g+[len(ids)]*(size-len(g)) for g in groups],dtype=np.int64))
        parents = ids
    assert len(roster)==T and leaves==sorted(set(leaves)) and n==levels[8].shape[1]
    return levels,routes,children


def batched(table, order, gpu):
    if gpu:
        import torch
        def x(v):
            return torch.as_tensor(v,device="cuda")
        exp, log, floor = torch.exp, torch.log, torch.floor
        maximum = torch.maximum
        def concat(inputs):
            return torch.cat(inputs,dim=1)
        def sum_last(v):
            return v.sum(dim=-1)
        def host(v):
            return v.cpu().numpy()
    else:
        x, exp, log, floor, maximum = np.asarray, np.exp, np.log, np.floor, np.maximum
        def concat(inputs):
            return np.concatenate(inputs,axis=1)
        def sum_last(v):
            return v.sum(axis=-1)
        def host(v):
            return v
    levels,routes,children = arrays(table)
    cap = int(levels[0][:,:,0].sum())
    assert cap*Q**2<2**63 and cap<65536
    a = x(np.array([math.lgamma(.5+j)-math.lgamma(.5) for j in range(cap+1)],np.float64))
    b = x(np.array([math.lgamma(j+1) for j in range(cap+1)],np.float64))
    levels = [x(v) for v in levels]
    routes = [x(v) for v in routes]
    children = [x(v) for v in children]
    output = []
    batch = 32 if gpu else 8
    for start in range(0,len(order),batch):
        ix = x(order[start:start+batch])
        codes, fixed = [], []
        for d,data in enumerate(levels):
            rows = data[ix]
            old = (rows.cumsum(1)-rows).reshape(-1,rows.shape[-2],2)
            n,s = old[...,0],old[...,1]
            codes.append(a[s]+a[n-s]-b[n])
            kt = (s*Q+Q//2+(n+1)//2)//(n+1)
            fixed.append(kt[:,routes[d]])
            if d:
                r = routes[d]
                smooth = (s[:,r]*Q+4*smooth+(n[:,r]+4)//2)//(n[:,r]+4)
            else:
                smooth = fixed[0]
        code = codes[-1]
        mixture = fixed[-1]
        for d in range(7,-1,-1):
            padded = concat((code,code[:,:1]*0))
            split = sum_last(padded[:,children[d]])
            single = codes[d]
            top = maximum(single,split)
            v, w = exp(single-top),exp(split-top)
            weight = floor(Q*v/(v+w)+.5)
            weight = weight.long() if gpu else weight.astype(np.int64)
            weight = weight[:,routes[d]]
            code = top+log(v+w)-math.log(2.)
            mixture = (fixed[d]*weight+mixture*(Q-weight)+Q//2)//Q
        tasks = rows.reshape(-1,rows.shape[-2],2)
        n,s = tasks[...,0],tasks[...,1]
        # Return the entire integer task-loss ledger for 11 arms to host memory.
        losses = [sum_last(s*(Q-p)**2+(n-s)*p**2) for p in fixed+[smooth,mixture]]
        output.append(host(concat([y.reshape(-1,1) for y in losses])).reshape(-1,T,len(losses)))
    return np.concatenate(output,axis=0)


def summarize(table, p, x):
    counts = np.array([sum(a for _,a,_ in row) for row in table["tasks"]],np.int64)
    assert x.shape==(S+1,T,len(NAMES)) and x.dtype==np.int64 and x.min()>=0
    assert np.all(x<=counts[p][:,:,None]*Q**2)
    mean = (x/(counts[p][:,:,None]*Q**2)).mean(axis=1)
    trials = mean[1:]
    stats = {}
    for i,k in enumerate(NAMES):
        delta = trials[:,i]-trials[:,-1]
        z = trials[:,i]
        stats[k] = dict(mean=float(z.mean()), mean_gap=float(delta.mean()),
                        gap_quantiles=np.quantile(delta,[.05,.5,.95]).tolist(),
                        mixture_wins=int((delta>0).sum()),ties=int((delta==0).sum()),
                        mean_rank=float((1+(trials<z[:,None]).sum(1)).mean()),
                        original_task=float(mean[0,i]), original_step_q44=int(x[0,:,i].sum()))
    best = trials[:,:9].min(axis=1)
    return dict(arms=stats,beat_every_depth=int((trials[:,-1]<best).sum()),
                beat_all=int((trials[:,-1]<trials[:,:-1].min(axis=1)).sum()),
                costs_sha256=sha256(x.astype("<i8").tobytes()).hexdigest(),
                score_gaps_to_best_depth=np.quantile(best-trials[:,-1],[0,.05,.5,.95,1]).tolist())


def evaluate(data, gpu):
    if gpu:
        import torch
        assert torch.cuda.is_available()
        device = torch.cuda.get_device_name(0)
    else:
        device = "numpy"
    p = orders()
    result = dict(device=device, numpy=np.__version__,seed=SEED,permutations=S,
                  input_sha256=sha256(data).hexdigest(),shuffles_sha256=sha256(p.astype("<i8").tobytes()).hexdigest(),
                  teachers={})
    started = time.monotonic_ns()
    for name,table in json.loads(data).items():
        x = batched(table,p,gpu)
        result["teachers"][name] = summarize(table,p,x)
    result["elapsed_ns"] = time.monotonic_ns()-started
    return result


if __name__=="__main__":
    gpu = RAW.startswith("H4sI")
    if gpu:
        data = gzip.decompress(base64.b64decode(RAW))
        if sha256(data).hexdigest()!=PIN:
            raise RuntimeError("table digest mismatch")
    else:
        if len(sys.argv)!=3 or sys.argv[1]!='--cpu':
            raise ValueError('unbundled entry expects --cpu followed by archive')
        data = gzip.decompress(Path(sys.argv[2]).read_bytes())
    Path("result.json").write_text(json.dumps(evaluate(data,gpu),indent=2,sort_keys=True)+"\n")
