"""Uniform finite-population comparator. Compare CPU partitioning with CUDA order statistics."""
from hashlib import sha256
import json
import struct

import numpy as np

DRAWS=16384
BATCH=256


def parse(inputs):
    pos=4
    data=[]
    for _ in range(76):
        n,k=struct.unpack_from("<HH",inputs,pos)
        pos+=4
        if not 0<=k<=n or not n:
            raise ValueError("quota")
        data.append((k,np.frombuffer(inputs,offset=pos,dtype="<i4",count=n).astype(np.int64)))
        pos+=4*n
    if pos!=len(inputs) or sum(k for k,x in data)!=3004 or sum(len(x) for k,x in data)!=20965:
        raise ValueError("sample")
    return struct.unpack_from("<i",inputs)[0],data


def resample(inputs,gpu):
    observed,data=parse(inputs)
    rng=np.random.Generator(np.random.PCG64(241225))
    totals=np.zeros(DRAWS,dtype=np.int64)
    comparisons=0
    if gpu:
        import torch
        total=torch.zeros(DRAWS,dtype=torch.int64,device="cuda")
        boundary=torch.zeros((),dtype=torch.int64,device="cuda")
    for q,v in data:
        n=len(v)
        if not q:
            continue
        if q==n:
            totals+=v.sum()
            continue
        if gpu:
            y=torch.as_tensor(v,dtype=torch.int64,device="cuda")
        comparisons+=n*DRAWS
        for start in range(0,DRAWS,BATCH):
            raw=rng.integers(0,1<<62,size=(BATCH,n),dtype=np.int64)
            if gpu:
                keys=torch.as_tensor(raw,device="cuda")
                selected,index=torch.topk(keys,q+1,dim=1,largest=False,sorted=True)
                boundary+=(selected[:,q-1]==selected[:,q]).sum()
                total[start:start+BATCH]+=y[index[:,:q]].sum(1)
            else:
                order=np.argpartition(raw,(q-1,q),axis=1)
                left,right=(raw[np.arange(BATCH),order[:,j]] for j in (q-1,q))
                if (left==right).any():
                    raise ValueError("boundary tie")
                totals[start:start+BATCH]+=v[order[:,:q]].sum(1)
    if gpu:
        if boundary.item()!=0 or not total.is_cuda or not selected.is_cuda:
            raise ValueError("accelerator and strict tie contract")
        totals+=total.cpu().numpy()
        torch.cuda.synchronize()
    return dict(seed=241225,draws=DRAWS,random_keys=comparisons,observed=observed,
                first_moment=sum(map(int,totals)),second_moment=sum(int(i)**2 for i in totals),
                at_least=int((totals>=observed).sum()),low=int(totals.min()),high=int(totals.max()),
                input=sha256(inputs).hexdigest(),proof=sha256(totals.astype("<i8").tobytes()).hexdigest())


if __name__=="__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("expected T4")
    result=resample(DATA,True)
    with open("strata.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=result),f,sort_keys=True)
    print(result["random_keys"],torch.cuda.get_device_name(0))
