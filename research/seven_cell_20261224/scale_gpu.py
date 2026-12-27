"""Synthetic lag and timescale study. The default entry requires a real CUDA T4."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

U,M = 1<<22,1<<52
N,T = 1024,128
PERIODS = (8,32,128)
DELAYS = (0,4,16)
SEED = 325744


def populations(n=N):
    rng = np.random.Generator(np.random.PCG64(SEED))
    for noise in (1,3):
        for period in PERIODS:
            x = rng.integers(0,2,(T,n,8),dtype=np.int64)
            z = rng.integers(0,8,(T//period,n),dtype=np.int64)
            b = np.take_along_axis(x,z.repeat(period,axis=0)[:,:,None],axis=2)[:,:,0]
            y = b^(rng.integers(0,8,(T,n),dtype=np.int64)<noise)
            yield noise,period,x,b,y


def integer_vote(state,prob,minimum,total):
    gap = state-minimum(state)
    def mul(a,b):
        mask = (1<<26)-1
        hi,lo = a>>26,a&mask
        h,l = b>>26,b&mask
        return hi*h+((hi*l+lo*h+((lo*l)>>26)+(1<<25))>>26)
    q = M+0*gap
    for k in range(8,0,-1):
        q = M-(mul(gap,q)+k//2)//k
    for _ in range(7):
        q = mul(q,q)
    w = (q+(1<<14))>>15
    d = total(w)
    return (total(w*prob)+d//2)//d


def simulate(data,use_cuda):
    noise,period,raw,latent,realized = data
    if use_cuda:
        import torch as xp
        tensor = lambda x:xp.as_tensor(x,device="cuda")
        host = lambda x:x.detach().cpu().numpy()
        double = lambda x:x.to(xp.float64)
        join = lambda seq:xp.cat(seq,dim=0)
        stack = lambda seq:xp.stack(seq,dim=-1)
        total = lambda a:a.sum(dim=-1)
        prefix = lambda x:x.cumsum(dim=0)
        minimum = lambda x:x.amin(dim=-1,keepdim=True)
    else:
        xp = np
        tensor = host = lambda x:x
        double = lambda x:x.astype(np.float64)
        join = lambda seq:np.concatenate(seq,axis=0)
        stack = lambda seq:np.stack(seq,axis=-1)
        total = lambda a:a.sum(axis=-1)
        prefix = lambda x:x.cumsum(axis=0)
        minimum = lambda x:x.min(axis=-1,keepdims=True)

    def scan(x):
        return join([xp.zeros_like(x[:1]),prefix(x)])
    def blend(weights,p):
        return total(weights*p)/total(weights)
    def sha(x):
        return sha256(np.asarray(x,dtype="<i8").tobytes()).hexdigest()

    n = raw.shape[1]
    x,y = tensor(raw),tensor(realized)
    r = noise/8
    ix = np.arange(T,dtype=np.int64)
    times = tensor(ix)
    truth = r+(1-2*r)*latent
    p8 = (noise+(8-2*noise)*x)*(U//8)
    q = stack([p8[:,:,k] for k in range(8)]+[y*0+U//2])
    p = double(q)/U
    losses = (q-y[:,:,None]*U)**2
    counts = scan(losses)
    discounted = [xp.zeros_like(q[:1])]
    for t in range(T):
        discounted.append(((15*discounted[-1]+8)>>4)+losses[t:t+1])
    discounted = join(discounted)
    errors = scan(x^y[:,:,None])
    ratio = math.log((1-r)/r)
    def evidence(misses):
        return xp.log(total(xp.exp(-ratio*double(misses)))/8)
    models = []
    for h in PERIODS:
        completed = errors[h::h]-errors[:-h:h]
        prior = scan(evidence(completed))
        index = times//h
        start = index*h
        ll = prior[index]+evidence(errors[:-1]-errors[start])
        models.append((start,ll))

    summary = []
    for lag in DELAYS:
        m = tensor(np.maximum(0,ix-lag))
        short = integer_vote(discounted[m],q,minimum,total)
        a = counts[m]
        w = xp.exp(-double(a-minimum(a))/(2*U**2))
        long = xp.floor(blend(w,double(q))+.5)
        post,belief = [],[]
        for start,ll in models:
            before = xp.minimum(start,m)
            misses = errors[m]-errors[before]
            post.append(blend(xp.exp(-ratio*double(misses)),p[:,:,:8]))
            belief.append(ll[m])
        scores = stack(belief)
        w = xp.exp(scores+minimum(-scores))
        probabilities = w/total(w)[:,:,None]
        estimates = dict(half=p[:,:,8],equal=total(p)/9,discount=double(short)/U,
                         cumulative=long/U,fixed=post[-1],known=post[PERIODS.index(period)],
                         inferred=blend(w,stack(post)))
        samples = {k:host(v) for k,v in estimates.items()}
        samples["oracle"] = truth
        expected,actual = {},{}
        for k,z in samples.items():
            if z.shape!=(T,n) or not np.all((0<=z)&(z<=1)):
                raise ValueError("predictor range or shape")
            expected[k] = ((z-truth)**2).mean(axis=0)+r*(1-r)
            actual[k] = float(((z-realized)**2).mean())
        pairs = {}
        for alt in ("cumulative","discount","fixed","known"):
            delta = expected["inferred"]-expected[alt]
            pairs[alt] = [float(delta.mean()),float(delta.std(ddof=1)/math.sqrt(n))]
        summary.append(dict(noise=noise,period=period,lag=lag,
                       true_mass=float(host(probabilities)[:,:,PERIODS.index(period)].mean()),
                       expected={k:float(v.mean()) for k,v in expected.items()},
                       realized=actual,pairs=pairs,discount_digest=sha(host(short)),
                       cumulative_digest=sha(host(long)),first=sha(host(short)[:,0])))
    return summary


def study(use_cuda):
    started = time.monotonic()
    if use_cuda:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
            raise RuntimeError("T4 required")
        device,version = torch.cuda.get_device_name(0),str(torch.__version__)
    else:
        device,version = "CPU",None
    rows = [record for data in populations() for record in simulate(data,use_cuda)]
    keys = list(rows[0]["expected"])
    means = {k:sum(x["expected"][k] for x in rows)/len(rows) for k in keys}
    return dict(seconds=time.monotonic()-started,device=device,torch=version,numpy=np.__version__,
                n=N,horizon=T,seed=SEED,rows=rows,means=means,
                passed=all(means["inferred"]<means[k] for k in ("cumulative","discount")))


if __name__=="__main__":
    gpu = "--numpy-reference" not in sys.argv[1:]
    result = study(gpu)
    with Path("result.json" if gpu else "scale_cpu.json").open("x") as f:
        f.write(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
