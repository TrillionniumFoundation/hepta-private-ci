"""Compressed counts and signed net gains, without text, IDs or per-turn data."""
import hashlib
import json
import struct

N=31
GROUPS=384
STEPS=65536


def stats(data):
    rows=list(struct.iter_unpack("<ii",data))
    if len(rows)!=N*GROUPS or any(n<0 or v< -33*n or v>31*n or (n+v)%32 for n,v in rows):
        raise ValueError("invalid counts")
    terms=[]
    for i in range(N):
        hold=rows[i*GROUPS:(i+1)*GROUPS]
        others=[(sum(a for a,b in rows[g::GROUPS])-hold[g][0],sum(b for a,b in rows[g::GROUPS])-hold[g][1])
                for g in range(GROUPS)]
        for g,(q,d) in enumerate(hold):
            if not q:
                continue
            parent=others[g//8*8:g//8*8+8]
            if not any(a for a,b in parent):
                parent=others
            n=sum(a for a,b in parent)
            u=sum(b for a,b in parent)
            if n<=0 or q<=0 or n>=65536:
                raise ValueError("support")
            terms.append((i,n*others[g][1],u,q,d))
    return terms


def summary(data,terms,grid,volumes):
    k=max(range(STEPS),key=lambda j:grid[j])
    by_file=[sum(d for i,a,b,q,d in terms if i==s and a+32*b>0) for s in range(N)]
    full=[sum(d for i,a,b,q,d in terms if i==s) for s in range(N)]
    if grid[32]!=sum(by_file):
        raise ValueError("aggregation")
    return dict(data=hashlib.sha256(data).hexdigest(),cells=len(terms),rules=STEPS,
                totals=hashlib.sha256(struct.pack("<65536q",*grid)).hexdigest(),
                orders=hashlib.sha256(struct.pack("<65536q",*volumes)).hexdigest(),
                full=sum(full),full_count=sum(q for i,a,b,q,d in terms),leaf=grid[0],partial=grid[32],
                partial_count=volumes[32],coarse=sum(d for i,a,b,q,d in terms if b>0),
                first_best=k,best=grid[k],best_orders=volumes[k],wins=sum(x>y for x,y in zip(by_file,full)),
                differences=[x-y for x,y in zip(by_file,full)])


def tensors(data):
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 required")
    terms=stats(data)
    _,a,b,q,d=torch.tensor(terms,dtype=torch.int64,device="cuda").T
    gains=[]
    sizes=[]
    for start in range(0,STEPS,512):
        weight=torch.arange(start,start+512,dtype=torch.int64,device="cuda")[:,None]
        chosen=(a[None,:]+weight*b[None,:])>0
        values=(chosen*d[None,:]).sum(1)
        paid=(chosen*q[None,:]).sum(1)
        if not (values.is_cuda and paid.is_cuda and chosen.is_cuda):
            raise ValueError("accelerator")
        gains.append(values)
        sizes.append(paid)
    grid=torch.cat(gains).cpu().tolist()
    volumes=torch.cat(sizes).cpu().tolist()
    torch.cuda.synchronize()
    return dict(device=torch.cuda.get_device_name(0),result=summary(data,terms,grid,volumes))


if __name__=="__main__":
    with open("folds.json","x") as f:
        json.dump(tensors(DATA),f,sort_keys=True)
