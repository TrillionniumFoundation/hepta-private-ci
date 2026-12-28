"""Enumerate three-site integer center replacements on a CUDA accelerator."""
from hashlib import sha256
from itertools import combinations,combinations_with_replacement
import json
from pathlib import Path
from time import monotonic_ns

import torch

N=462
DENIED=-(1<<56)
POWER=1024**2


def check(p):
    if not p:
        raise ValueError("oracle")


def wire(s):
    return (json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(data):
    return sha256(wire(data)).hexdigest()


def combine(a,b,c):
    # Index order is (site 0, site 1, site 2). Test every deletion.
    check(all(t.shape==(N,5) and t.is_cuda for t in (a,b,c)))
    right=b[:,None,:]+c[None,:,:]
    held=right[:,:,4]
    other=right[:,:,:4]
    pairlimit=other.amin(2)
    low=torch.minimum(b[:,None,:4],c[None,:,:4])
    chunks=[]
    for start in range(0,N,14):
        first=a[start:start+14,None,None,:]
        eligible=(first[:,:,:,4]+held)>=0
        margin=torch.minimum(pairlimit,(first[:,:,:,:4]+low).amin(3))
        # A valid center combination may have a negative best margin.
        possible=margin>0
        quality=torch.where(eligible,margin,DENIED).flatten()
        peak,ix=torch.max(quality,0)
        chunks.append(torch.stack((eligible.sum(),possible.sum(),(possible&eligible).sum(),
                                   peak,ix+start*N*N,margin.amax())))
    parts=torch.stack(chunks).cpu().tolist()
    code=max(x[3] for x in parts)
    check(code>DENIED)
    flat=min(x[4] for x in parts if x[3]==code)
    keep,success,valid=[sum(x[j] for x in parts) for j in range(3)]
    return dict(pairs=N**3,held=keep,no_replay_pass=success,passed=valid,
                best=code,no_replay_best=max(x[5] for x in parts),
                first=[flat//(N*N),flat//N%N,flat%N])


def panel(data,device):
    grid=sorted(tuple(x.count(j) for j in range(6))
                for x in combinations_with_replacement(range(6),6))
    check(len(grid)==len(set(grid))==N)
    def tensor(rows):
        return torch.tensor(rows,dtype=torch.int64,device=device)
    w=tensor(grid)
    d=((w[:,None,:]-w[None,:,:])**2).sum(2)*POWER
    z=grid.index((1,)*6)
    parent=grid.index((6,0,0,0,0,0))
    perm=tensor([grid.index(x[1:]+x[:1]) for x in grid])
    coeff=torch.cat((6*w,torch.stack([-w[:,i]*w[:,j] for i,j in combinations(range(6),2)],1)),1)
    def loss(t):
        return (coeff*tensor(t)).sum(1)
    cases={}
    for policy in ("paid","full"):
        sets=[]
        controls=[]
        for site in data["sites"]:
            total=torch.zeros(N,device=device,dtype=torch.int64)
            winners=[z,z]
            groups=[]
            detail=[]
            for task in data["table"][site]:
                t,v,c=map(loss,(task["train"],task["valid"],task["future"]))
                allowed=task["account"]["accepted"] if policy=="paid" else list(range(6))
                mask=w[:,allowed].sum(1)!=6
                cost=t.masked_fill(mask,-DENIED)
                proposed=(cost+d).argmin(1)
                used=torch.where(v[proposed]<v[parent],proposed,parent)
                unpenalized=cost.argmin()
                bare=torch.where(v[unpenalized]<v[parent],unpenalized,parent)
                value=c[used]
                previous,live=winners[-2:]
                if not groups:
                    replay=value
                gains=torch.stack((value[previous]-value,value[z]-value,c[bare]-value,
                                   value[perm]-value,replay[previous]-replay),1)
                total+=t
                winners.append(int((total+d[z]).argmin()))
                groups.append(gains)
                detail.append(dict(previous=previous,current=live,next=winners[-1],
                                   alternatives=int(used.unique().numel()),chosen=int(used[live]),
                                   score=int(value[live]),gain=gains[live].tolist(),
                                   digest=digest(gains.tolist())))
            sets.append(groups)
            controls.append(detail)
        bounds=[combine(*(series[g] for series in sets)) for g in (1,2,3)]
        cases[policy]=dict(controls=controls,bounds=bounds)
    return dict(cases=cases,grid=digest(grid),inputs=digest(data))


def run(raw):
    check(torch.cuda.is_available())
    name=torch.cuda.get_device_name(0)
    check("T4" in name)
    data=json.loads(raw)
    check(wire(data)==raw)
    torch.cuda.reset_peak_memory_stats()
    start=monotonic_ns()
    with torch.inference_mode():
        result=panel(data,"cuda:0")
    torch.cuda.synchronize()
    ns=monotonic_ns()-start
    info=dict(result=result,device=name,capability=list(torch.cuda.get_device_capability(0)),
              torch=torch.__version__,cuda=torch.version.cuda,elapsed_ns=ns,
              bytes=torch.cuda.max_memory_allocated(),work=6*N**3)
    check(info["bytes"]>0)
    Path("lineage_device.json").write_bytes(wire(info))
    print(json.dumps(dict(gpu=name,work=info["work"],calculation=digest(result))))
