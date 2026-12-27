"""Offline information bounds only. No policy imports, weights or evaluation."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def inputs():
    data = []
    paths = []
    digest = hashlib.sha256()
    for seed in range(84270001,84270065):
        r = np.random.Generator(np.random.PCG64(seed))
        x = float(r.uniform(-.25,.25))
        v = float(r.uniform(-.08,.08))
        a = float(r.uniform(.35,.55))
        if not r.integers(0,2):
            a = -a
        r.standard_normal(64)
        f = r.uniform(-.02,.02,64)
        f += r.uniform(-.03,.03)
        j = int(r.integers(18,46))
        f[j:j+4] += .2 if r.integers(0,2) else -.2
        target = np.array([np.full(64,a), np.repeat([a,-a],32),
                           np.repeat([0.,a,-a,0.],16),
                           np.r_[np.linspace(0,a,32),np.linspace(-a,0,32)]])
        for q in ([x,v],f,target):
            digest.update(np.asarray(q,dtype="<f8").tobytes())
        data.append(np.r_[x,v,f])
        paths.append(target)
    return np.array(data),np.array(paths),digest.hexdigest()


def optimize(torch,device,steps):
    data,target,checksum = inputs()
    raw = torch.as_tensor(data,dtype=torch.float64,device=device)
    x,v = raw[:,0],raw[:,1]
    baseline = []
    for f in raw[:,2:].T:
        v = v + .1*(f-.7*v-.15*x)
        x = x + .1*v
        baseline.append(x)
    baseline = torch.stack(baseline,dim=1).repeat_interleave(2,0)[:,None,:].repeat(2,1,1)
    y = torch.as_tensor(target,device=device).reshape(128,2,64).repeat(2,1,1)
    response = torch.eye(64,device=device,dtype=torch.float64)
    mat = []
    x = torch.zeros_like(response[0])
    v = x
    for cmd in response:
        v = v + .1*(cmd-.7*v-.15*x)
        x = x + .1*v
        mat.append(x)
    g = torch.stack(mat)
    prefix = torch.tensor([0,0]*64+[32,1]*64,device=device)[:,None,None]
    before = torch.arange(64,device=device)[None,None,:]<prefix
    price = .05*.1/.9
    k = torch.arange(9,device=device)[None,None,:]
    best_low = torch.full((256,),-1e6,device=device,dtype=torch.float64)
    best_high = -best_low
    lo = torch.zeros_like(y)
    hi = torch.zeros_like(y)
    u = torch.zeros_like(y)
    for _ in range(steps):
        x = baseline + u @ g.T
        e = x-y
        r = x-torch.clamp(x,-1,1)
        value = ((e.square()+.2*r.square())/64+price*u.abs()).sum((1,2))
        derivative = (e+.2*r) @ g / 32
        combined = derivative.sum(1,keepdim=True)
        score = torch.cat((torch.where(before,combined.abs()-2*price,0.),
                           torch.where(before,0.,derivative.abs()-price)),1).clamp_min(0.)
        profit,ix = torch.topk(score,9,dim=-1,largest=True,sorted=True)
        slope = profit[:,0]-(profit[:,1]+profit[:,2]).flip(1)
        shared = (slope>0).sum(1)
        count = torch.stack((shared,9-shared,9-shared),dim=1)
        used = ((k<count[:,:,None]) & (profit>0)).to(score.dtype)
        pos = torch.zeros_like(score).scatter_(2,ix,used)
        vertex = -pos[:,:1]*combined.sign()-pos[:,1:]*derivative.sign()
        change = vertex-u
        gap = (-derivative*change+price*(u.abs()-vertex.abs())).sum((1,2))
        low = value-gap
        lo = torch.where((low>best_low)[:,None,None],u,lo)
        hi = torch.where((value<best_high)[:,None,None],u,hi)
        best_low = torch.maximum(best_low,low)
        best_high = torch.minimum(best_high,value)
        den = (change @ g.T).square().sum((1,2))*(2.4/64)
        step = (gap/den.clamp_min(1e-30)).clamp(0.,1.)
        u = u+step[:,None,None]*change
    # Truncation preserves the common prefix and cannot increase L1 cost.
    witnesses = torch.trunc(torch.stack((lo,hi))*(1<<28)).to(torch.int32)
    arr = witnesses.cpu().numpy().astype("<i4")
    if (arr.shape != (2,256,2,64) or np.any(np.abs(arr.astype(np.int64)).sum(3)>9*(1<<28))
            or np.any(np.abs(arr)>(1<<28)) or not torch.all(best_low<=best_high+1e-10)):
        raise ArithmeticError("invalid candidates")
    lower = (best_low.reshape(2,128).mean(1)/2).tolist()
    upper = (best_high.reshape(2,128).mean(1)/2).tolist()
    return arr.tobytes(),dict(steps=steps,source_inputs=checksum,lower=lower,upper=upper)


if __name__ == "__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
        raise RuntimeError("expected T4")
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic_ns()
    raw,info = optimize(torch,"cuda",4096)
    torch.cuda.synchronize()
    info.update(wall_ns=time.monotonic_ns()-start,
                peak_gpu_bytes=torch.cuda.max_memory_allocated(),
                torch=str(torch.__version__),cuda=str(torch.version.cuda),
                gpu=torch.cuda.get_device_name(),bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())
    with Path("plant_witness.bin").open("xb") as stream:
        stream.write(raw)
    with Path("plant_device.json").open("x",encoding="utf-8") as stream:
        stream.write(json.dumps(info,sort_keys=True,allow_nan=False)+"\n")
