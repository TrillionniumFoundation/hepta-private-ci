"""Test every unordered two-rule equal mixture on revealed public development pairs."""
from base64 import b64decode
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns
import zlib

import numpy as np
import torch

EXAMPLES = None


def evaluate(info):
    data = zlib.decompress(b64decode(info["payload"],validate=True))
    if sha256(data).hexdigest()!=info["code"] or info["code"]!="2c777a65aebfc4d70f2769a4a3096ef122a994fb05a9d43f42350135ac992ebd":
        raise ValueError("input")
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("required T4")
    raw = np.frombuffer(data,dtype=[("x","i1",6),("d","<u2"),("a","<i4"),("h","i1")])
    sizes = [v[2] for v in info["schedule"]]
    assert len(sizes)==96 and sum(sizes)==len(raw) and min(sizes)>0
    params = list(product((-4,-2,-1,0,1,2,4),repeat=6))
    # Carry out only integer-valued operations with exact binary32 intermediates.
    # Each score partial sum is bounded by 3048. Each nonzero reward contributes
    # to one site only. Every partial sum is bounded by that site's L1 norm.
    bins = np.zeros((len(raw),len(sizes),3),dtype=np.int32)
    pos = 0
    for j,size in enumerate(sizes):
        view = slice(pos,pos+size)
        bins[view,j,0] = raw["a"][view]
        bins[view,j,1] = raw["h"][view]
        bins[view,j,2] = 1
        pos += size
    assert np.abs(bins.astype(np.int64)).sum(0).max()<2**24 and np.abs(raw["x"].astype(np.int16)).max()<=127
    assert raw["d"].max()<=3048
    torch.backends.cuda.matmul.allow_tf32 = False
    def gpu(v):
        return torch.tensor(np.array(v,dtype=np.float32),device="cuda:0")
    features,prices,target,choices = gpu(raw["x"]).T.contiguous(),gpu(raw["d"]),gpu(bins.reshape(len(raw),-1)),gpu(params)
    torch.cuda.synchronize()
    t = perf_counter_ns()
    results = torch.empty((len(params),len(sizes),3),dtype=torch.int32,device="cuda")
    for start in range(0,len(params),1024):
        tile = choices[start:start+1024]
        move = tile@features>prices
        out = move.float()@target
        assert out.is_cuda and torch.equal(out,out.round())
        results[start:start+len(tile)] = out.reshape(len(tile),len(sizes),3).to(torch.int32)
    digest = sha256(results.cpu().numpy().astype("<i4",copy=False).tobytes()).hexdigest()
    assert digest=="5437c5eeb7173fd63a9321067ea1be063d52cdf52e1b80f63f5803881c4350ff"
    cols = []
    for c in (0,1):
        for b in range(5):
            pick = [i for i,row in enumerate(info["schedule"]) if row[:2]==[c,b]]
            assert len(pick)>0
            cols.append(results[:,pick,:2].sum(1,dtype=torch.int64))
    x = torch.stack(cols,dim=1)
    assert int(x.abs().max().item())<2**29
    axis = x.reshape(len(params),20).to(torch.int32).T.contiguous()
    assert axis.is_cuda
    panel = sha256(axis.cpu().numpy().astype("<i4",copy=False).tobytes()).hexdigest()
    n = len(params)
    order = torch.arange(n,dtype=torch.int32,device="cuda")
    counts = torch.zeros(n,dtype=torch.int32,device="cuda")
    first = torch.full_like(counts,n)
    torch.cuda.synchronize()
    scan = perf_counter_ns()
    tile = 3072
    for i in range(0,n,tile):
        u = order[i:i+tile]
        for j in range(i,n,tile):
            v = order[j:j+tile]
            good = u[:,None]<=v[None,:]
            for k in range(20):
                z = axis[k,i:i+tile,None]+axis[k,None,j:j+tile]
                good.logical_and_(z>0 if k%2==0 else z>=0)
            counts[i:i+len(u)] += good.sum(1,dtype=torch.int32)
            idx = torch.where(good,v[None,:],n).amin(1)
            first[i:i+len(u)] = torch.minimum(first[i:i+len(u)],idx)
    torch.cuda.synchronize()
    finish = perf_counter_ns()
    tab = torch.stack([counts,first],dim=1).cpu().numpy().astype("<i4",copy=False)
    many = int(tab[:,0].sum(dtype=np.int64))
    ok = np.where(tab[:,0]>0)[0]
    sample = [] if not len(ok) else [int(ok[0]),int(tab[ok[0],1])]
    return dict(input=info["code"],table=digest,panel=panel,rows=sha256(tab.tobytes()).hexdigest(),
                n=n,unordered=n*(n+1)//2,passing=many,positive_rows=len(ok),first=sample,
                elapsed_ns=finish-t,scan_ns=finish-scan,peak=torch.cuda.max_memory_allocated(),
                torch=str(torch.__version__),cuda=str(torch.version.cuda),device=torch.cuda.get_device_name(0))


if __name__=="__main__":
    result = evaluate(EXAMPLES)
    with Path("mix_margin_device.json").open("x") as out:
        out.write(json.dumps(result,sort_keys=True)+"\n")
