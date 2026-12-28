"""GPU conditional order diagnostic. Fill @DATA@ and @PIN@ using cross_diagnostic.py."""
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import time

import torch

RAW = "@DATA@"
PIN = "@PIN@"
SEED = 61224037
B = 128
TRIALS = 8192
Q = 1<<22


def score(n,s,m,z,q):
    gap = Q*s-n*q
    def risk(k):
        pred = q+gap.sign()*((gap.abs()+(n+k-1)//2)//(n+k))
        return ((m-z)*pred.square()+z*(Q-pred).square()).sum(-1)
    return risk(16)-risk(8)


def shuffle(a):
    n,s,m,z = [v.flatten() for v in a.unbind(1)]
    g = torch.arange(320,device="cuda")
    q = ((g//10%8*Q+3)//7).repeat(20)
    observed = int(score(n,s,m,z,q))
    # Sort slots by group once. Each block-class slot has a permanent index.
    sizes = n.view(20,320).sum(0)
    totals = s.view(20,320).sum(0)
    group = torch.repeat_interleave(g,sizes)
    slot = torch.arange(6400,device="cuda").view(20,320).T.flatten()
    bin_id = torch.repeat_interleave(slot,n[slot])
    starts = sizes.cumsum(0)-sizes
    high = (torch.arange(10240,device="cuda")-starts[group]<totals[group]).long()
    if not torch.equal(bin_id%320,group) or len(bin_id)!=10240:
        raise ValueError("partition")
    draws = []
    for _ in range(TRIALS//B):
        u = torch.randint(1<<27,(B,10240),device="cuda")*(1<<26)
        u += torch.randint(1<<26,(B,10240),device="cuda")
        keys,perm = torch.sort((group<<53)+u,dim=1)
        if (keys[:,1:]==keys[:,:-1]).any():
            raise ValueError("tied within-group random keys")
        r = torch.zeros(B,6400,dtype=torch.int64,device="cuda")
        r.scatter_add_(1,bin_id[perm],high.expand(B,-1))
        if not torch.equal(r.view(B,20,320).sum(1),totals.expand(B,-1)) or (r>n).any():
            raise ValueError("incorrect permutation")
        draws.append(score(n,r,m,z,q))
    x = torch.cat(draws)
    # Compare integers before conversion to float for reporting.
    y = x.double()/(10000*Q**2)
    return dict(observed=observed,draws=int(y.numel()),mean=float(y.mean()),
                mcse=float(y.std()/TRIALS**0.5),sd=float(y.std()),
                quantiles=torch.quantile(y,torch.tensor([.025,.5,.975],device="cuda",
                                                        dtype=torch.float64)).tolist(),
                le=int((x<=observed).sum()),ge=int((x>=observed).sum()),better=int((x>0).sum()))


if __name__=="__main__":
    raw = base64.b64decode(RAW)
    if sha256(raw).hexdigest()!=PIN or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("inputs or device")
    torch.manual_seed(SEED)
    start = time.monotonic()
    data = torch.frombuffer(bytearray(gzip.decompress(raw)),dtype=torch.int16)
    blocks = data.reshape(2,20,4,320).to(device="cuda",dtype=torch.int64)
    results = {k:shuffle(a) for k,a in zip(("pixel","block"),blocks)}
    doc = dict(data=PIN,device=torch.cuda.get_device_name(0),torch=str(torch.__version__),
               seed=SEED,results=results,elapsed_s=time.monotonic()-start)
    with Path("result.json").open("x") as fp:
        json.dump(doc,fp,sort_keys=True,indent=2,allow_nan=False)
        fp.write("\n")
    print(doc["device"],PIN,TRIALS)
