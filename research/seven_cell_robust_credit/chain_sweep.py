"""Upper certificates for three successive transfers retaining all earlier task batches."""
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



THRESHOLD=20253451


def sweep(rows,limit,cap,g):
    a,b,c=rows
    check(all(x.is_cuda and x.shape==(N,6) for x in rows))
    right=b[:,None]+c[None,:]
    border=torch.minimum(b[:,None,:3],c[None,:,:3])
    floor=right[:,:,:3].amin(2)
    total=[]
    for part in a.split(14,0):
        block=part[:,None,None,:]
        margin=torch.minimum(floor,(block[:,:,:,:3]+border).amin(3))
        # columns 3,4,5 are pooled losses on panels one, two and three
        pooled=block[:,:,:,3:]+right[:,:,3:]
        mask=(margin>=THRESHOLD)&(pooled[:,:,:,0]<=limit)
        if g>1:
            mask&=pooled[:,:,:,1]<=cap
        if g==1:
            edge=torch.where(mask,pooled[:,:,:,1],DENIED).amax()
        elif g==2:
            edge=torch.where(mask,pooled[:,:,:,2],DENIED).amax()
        else:
            edge=torch.where(mask,pooled[:,:,:,2],-DENIED).amin()
        total.append(torch.stack((mask.sum(),edge,margin.amax())))
    data=torch.stack(total).cpu().tolist()
    count=sum(row[0] for row in data)
    check(count>0)
    reduced=(min if g==3 else max)(row[1] for row in data)
    return dict(count=count,bound=reduced,static=max(row[2] for row in data))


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
    tables=[]
    for site in data["sites"]:
        results=[]
        for task in data["table"][site]:
            train,valid,c=map(loss,(task["train"],task["valid"],task["future"]))
            proposal=(d+train).argmin(1)
            deployed=torch.where(valid[proposal]<valid[parent],proposal,parent)
            f=c[deployed]
            pure=train.argmin()
            q=torch.where(valid[pure]<valid[parent],c[pure],c[parent])
            static=torch.stack((f[z]-f,q-f,f[perm]-f),1)
            results.append((f,static))
        prior=torch.stack([p[0] for p in results[:3]],1)
        tables.append([torch.cat((r[1],prior),1) for r in results])
    start=sum(int(site[0][z,3]) for site in tables)
    scans=[]
    for g in (1,2,3):
        scans.append(sweep([site[g] for site in tables],start,scans[0]["bound"] if scans else 0,g))
    check(scans[1]["bound"]<scans[2]["bound"])
    return dict(threshold=THRESHOLD,start=start,scans=scans,grid=digest(grid),inputs=digest(data))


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
              bytes=torch.cuda.max_memory_allocated(),work=3*N**3)
    check(info["bytes"]>0)
    Path("chain_device.json").write_bytes(wire(info))
    print(json.dumps(dict(gpu=name,work=info["work"],calculation=digest(result))))
