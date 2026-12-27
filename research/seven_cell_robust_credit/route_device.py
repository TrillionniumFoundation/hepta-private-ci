"""Independent conditional-pair census on the two public, already evaluated data sets."""
import base64
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns
import zlib

import numpy as np
import torch

EXAMPLES = None


def digest(blob):
    return sha256(blob).hexdigest()


def count(left,right,cost):
    # Test all combinations after GPU aggregate pruning, independently
    # retaining a histogram of the smallest wins over four comparators.
    hist = torch.zeros(14,dtype=torch.int64,device="cuda")
    tile = 1536
    bound = torch.zeros(22,device="cuda",dtype=torch.int32)
    bound[::2] = 1
    bound[20:] += cost.sum(1,dtype=torch.int32).amax(0)
    keep = [left,right]
    while min(len(u) for u in keep):
        old = sum(len(u) for u in keep)
        maxima = [u[:,:22].amax(0) for u in keep]
        keep = [u[(u[:,:22]+maxima[1-i]>=bound).all(1)] for i,u in enumerate(keep)]
        if old==sum(len(u) for u in keep):
            break
    if not min(map(len,keep)):
        return [0,0],[0]*14
    a,b = [z.T.contiguous() for z in keep]
    for i in range(0,a.shape[1],tile):
        for j in range(0,b.shape[1],tile):
            u,v = a[:,i:i+tile],b[:,j:j+tile]
            good = torch.ones((u.shape[1],v.shape[1]),dtype=torch.bool,device="cuda")
            for k in range(22):
                good.logical_and_(u[k,:,None]+v[k,None,:]>=bound[k])
            r,s = torch.where(good)
            if not r.numel():
                continue
            x = u[22:,r]+v[22:,s]
            wins = (x[None,:,:]>cost[:,:,0,None]).sum(1).amin(0)
            assert wins.is_cuda
            hist += torch.bincount(wins,minlength=14)
    return [len(keep[0]),len(keep[1])],hist.cpu().tolist()


def execute(args):
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("T4 required")
    data = zlib.decompress(base64.b64decode(args["payload"],validate=True))
    assert digest(data)==args["input"] and len(data)==11088*13
    raw = np.frombuffer(data,dtype=[("x","i1",6),("d","<u2"),("a","<i4"),("h","i1")])
    x = np.c_[raw["x"].astype(np.int32),raw["d"]]
    assert np.max(np.abs(x[:,:6]))<=127 and np.max(x[:,6])<=3048
    labels = np.repeat(np.arange(23),args["sizes"])
    assert len(labels)==len(raw) and min(args["sizes"])>0
    target = np.zeros((len(x),35),dtype=np.int32)
    for i,(group,loss,hit) in enumerate(zip(labels,raw["a"],raw["h"],strict=True)):
        k = min(10,group)*2
        target[i,k:k+2] = loss,hit
        if group>=10:
            target[i,group+12] = loss
    # Binary32 is exact for all partial sums, irrespective of reduction order.
    assert np.abs(target.astype(np.int64)).sum(0).max()<2**24
    params = list(product((-4,-2,-1,0,1,2,4),repeat=6))
    n = len(params)
    def gpu(x,dtype=torch.float32):
        return torch.tensor(x,dtype=dtype,device="cuda")
    torch.backends.cuda.matmul.allow_tf32 = False
    features,prices,values,menu = gpu(x[:,:6]).T.contiguous(),gpu(x[:,6]),gpu(target),gpu(params)
    cost = gpu(args["controls"],torch.int32)
    assert cost.shape==(4,13,2) and cost.abs().amax().item()<10**6
    gates = [(i,0) for i in range(6)]+[(6,16)]
    test = gpu(np.stack([x[:,i]>v for i,v in gates]),torch.bool)
    out = torch.empty((len(gates)+1,n,35),dtype=torch.int32,device="cuda")
    torch.cuda.synchronize()
    start = perf_counter_ns()
    for i in range(0,n,512):
        w = menu[i:i+512]
        move = w@features>prices
        assert move.is_cuda
        out[-1,i:i+len(w)] = move.float()@values
        for j,mask in enumerate(test):
            out[j,i:i+len(w)] = (move&mask).float()@values
    torch.cuda.synchronize()
    mid = perf_counter_ns()
    results = []
    for i,g in enumerate(gates):
        hi = out[i]
        lo = out[-1]-hi
        retained,hist = count(lo,hi,cost)
        hashes = [digest(m.cpu().numpy().astype("<i4",copy=False).tobytes()) for m in (lo,hi)]
        results.append(dict(split=list(g),matrices=hashes,kept=retained,hist=hist,pass_count=sum(hist[9:])))
    torch.cuda.synchronize()
    return dict(device=torch.cuda.get_device_name(0),torch=str(torch.__version__),cuda=str(torch.version.cuda),
                input=args["input"],positions=len(data)//13,ordered=n*n,results=results,prep_ns=mid-start,
                total_ns=perf_counter_ns()-start,peak=torch.cuda.max_memory_allocated())


if __name__=="__main__":
    report = execute(EXAMPLES)
    with Path("route_device.json").open("x") as out:
        out.write(json.dumps(report,sort_keys=True)+"\n")
