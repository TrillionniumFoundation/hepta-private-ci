"""Enumerate every alternative mass vector on a small common support. Synthetic data only."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns

import torch


def run(k,n):
    labels = [v for v in product(range(n+1),repeat=k) if sum(v)==n]
    payoffs = list(product(range(3),repeat=k*2))
    def integer(rows):
        return torch.tensor(rows,dtype=torch.int32,device="cuda")
    p = integer(labels)
    b,c = integer(payoffs).split(k,dim=1)
    distance = (p[:,None,:]-p[None,:,:]).abs().sum(-1)//2
    def sums(x):
        return (x[:,None,:]*p[None,:,:]).sum(-1,dtype=torch.int32)
    net = sums(c-b)
    ordered = torch.ones_like(net,dtype=torch.bool)
    for t in range(3):
        ordered &= sums((b<=t).int()-(c<=t).int())>=0
    tests = []
    for r in range(n+1):
        admitted = distance<=r
        worst,cdf = [],[]
        for j in range(0,len(payoffs),384):
            worst.append(torch.where(admitted,net[j:j+384,None,:],127).amin(-1))
            cdf.append((ordered[j:j+384,None,:]|~admitted).all(-1))
        v = torch.cat(worst)
        g = torch.cat(cdf)
        tests.append(torch.stack([v+32,g.int()],-1).to(torch.uint8))
    out = torch.stack(tests)
    assert out.is_cuda and out.device.index==0
    counts = ((out[...,0]>32)&(out[...,1]>0)).sum((1,2)).tolist()
    return dict(k=k,n=n,atoms=len(labels),payouts=len(payoffs),shape=list(out.shape),
                tensor=str(out.device),cases=out.numel()//2,passed=counts,
                digest=sha256(out.cpu().contiguous().numpy().tobytes()).hexdigest())


if __name__=="__main__":
    assert torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0)
    torch.cuda.synchronize()
    t = perf_counter_ns()
    batches = [run(*args) for args in ((3,5),(4,8),(5,5))]
    torch.cuda.synchronize()
    report = dict(results=batches,elapsed_ns=perf_counter_ns()-t,allocated=torch.cuda.max_memory_allocated(),
                  device=torch.cuda.get_device_name(0),cuda=torch.version.cuda,torch=torch.__version__)
    Path("tvstop_device.json").write_text(json.dumps(report,sort_keys=True)+"\n")
