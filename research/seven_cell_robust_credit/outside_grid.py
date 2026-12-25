"""Exact post-rounding line search on A only. CUDA and NumPy have the same interface."""
from collections import Counter
from hashlib import sha256
import json

Q=1<<24
M=1<<32


def signed_div(x,n):
    return (abs(x)//n)*((x>0)*1-(x<0)*1)


def all_losses(rows,gpu):
    if gpu:
        import torch
        def vector(x):
            return torch.tensor(x,dtype=torch.int64,device="cuda")
        def host(x):
            return x.cpu().numpy()
    else:
        import numpy as np
        def vector(x):
            return np.array(x,dtype=np.int64)
        def host(x):
            return x
    arr=vector(rows)
    current=arr[:,0]*0+4*Q
    vals=[]
    for j in range(31):
        vals.append(signed_div(arr[:,j],8)*arr[:,32]+signed_div(current,8)*arr[:,33])
        current=signed_div(current+arr[:,j],2)
    if gpu:
        g=torch.stack(vals,1)
    else:
        g=np.stack(vals,1)
    residual=arr[:,1:32]-arr[:,:31]
    weight=vector(list(range(4097)))
    value=signed_div(g[:,None,:]*weight[None,:,None],M)
    square=(value-residual[:,None,:])**2
    # A single square fits a signed word. The sum of 31 may not.
    low=(square&(M-1)).sum(2)
    high=(square>>32).sum(2)+(low>>32)
    return [host(v).astype("<i8",copy=False) for v in (value,high,low&(M-1))]


def run(rows,gpu):
    digest=sha256()
    out=Counter()
    result=[]
    deviations=[]
    for start in range(0,len(rows),16):
        batch=rows[start:start+16]
        for r in batch:
            if len(r)!=35 or max(map(abs,r[:32]))>8*Q or max(map(abs,r[32:34]))>Q or not 0<=r[34]<=4096:
                raise ValueError("input")
        forecasts,high,low=all_losses(batch,gpu)
        for j,r in enumerate(batch):
            digest.update(forecasts[j].tobytes())
            digest.update(high[j].tobytes()+low[j].tobytes())
            best_hi=high[j].min()
            indexes=(high[j]==best_hi).nonzero()[0]
            best_lo=low[j,indexes].min()
            indexes=indexes[low[j,indexes]==best_lo]
            optimum=int(indexes[0])
            def loss(k):
                return (int(high[j,k])<<32)+int(low[j,k])
            u=r[34]
            out["multiple_minima"]+=int(len(indexes)>1)
            out["exact"]+=int(loss(u)==loss(optimum))
            out["relative_to_last_worse"]+=int(loss(u)>loss(0))
            out["full_worse"]+=int(loss(4096)>loss(0))
            out["strict_improvement_possible"]+=int(loss(optimum)<loss(0))
            if loss(u)>loss(optimum):
                deviations.append([start+j,u,optimum,loss(u)-loss(optimum)])
            result.append([optimum,len(indexes)])
    return dict(stream=digest.hexdigest(),argmins=sha256(json.dumps(result).encode()).hexdigest(),
                outcomes=dict(out),deviations=deviations,series=len(rows),rates=4097*len(rows),
                predictions=4097*31*len(rows))


if __name__=="__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 requested")
    info=dict(device=torch.cuda.get_device_name(0),result=run(DATA,True))
    with open("actual.json","w") as handle:
        json.dump(info,handle,sort_keys=True)
    print(info["device"],info["result"]["predictions"])
