"""Device-independent integer recurrence for every A/B write mask."""
from hashlib import sha256
import json


def batch(rows,gpu):
    if gpu:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
            raise ValueError("requested T4")
        def vector(x):
            return torch.tensor(x,dtype=torch.int64,device="cuda")
        def divide(n,d):
            return torch.div(n,d,rounding_mode="trunc")
        def pack(array):
            return torch.stack(array,dim=2).cpu().numpy()
        def mark(m,z,w,u):
            return torch.stack([m,z,w,u],dim=2)
    else:
        import numpy as np
        def vector(x):
            return np.asarray(x,dtype=np.int64)
        def divide(n,d):
            return np.sign(n)*(abs(n)//d)
        def pack(array):
            return np.stack(array,axis=2)
        def mark(m,z,w,u):
            return np.stack([m,z,w,u],axis=2)
    width=max(len(x) for x,r,t in rows)
    mask=vector(list(range(256)))[None,:]
    seq=vector([x+[x[-1]]*(width-len(x)) for x,r,t in rows])
    radius=vector([r for x,r,t in rows])[:,None]
    tau=vector([t for x,r,t in rows])[:,None]
    m=z=seq[:,0:1]+mask*0
    w=m*0
    out=[mark(m,z,w,w+1)]
    for i in range(1,width):
        v=seq[:,i:i+1]
        diff=v-m
        gap=abs(diff)
        state=(gap>radius*2)*1+2*(diff*(v-seq[:,i-1:i])<=0)+4*(diff*(z-m)>0)
        buy=((gap>radius)&(((mask>>state)&1)==0))*1
        m=m+buy*diff
        z,w=divide(tau*z+m,tau+1),divide(tau*w+z,tau+1)
        out.append(mark(m,z,w,buy))
    values=pack(out)
    def pin(item):
        buf=json.dumps(item,sort_keys=True,separators=(",",":")).encode()
        return sha256(buf).hexdigest()
    checks=[]
    for j,row in enumerate(rows):
        size=len(row[0])
        checks.append(pin([pin(values[j,k,:size].tolist()) for k in range(256)]))
    return dict(keys=checks,steps=256*sum(len(row[0])-1 for row in rows),masks=256*len(rows))


if __name__=="__main__":
    import torch
    result=batch(INPUTS,True)
    with open("grid.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=result),f,sort_keys=True)
    print(torch.cuda.get_device_name(0),result["steps"])
