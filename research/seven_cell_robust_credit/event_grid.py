"""Device cross-check of variation and trace bounds on training prefixes only."""
import hashlib
import json


def batch(rows,gpu):
    if gpu:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
            raise RuntimeError("requested T4 required")
        def vector(v):
            return torch.tensor(v,dtype=torch.int64,device="cuda")
        def divide(n,d):
            return torch.div(n,d,rounding_mode="trunc")
        steps=torch.arange(4097,dtype=torch.int64,device="cuda")[None,:,None]
        def array(x):
            return x.cpu().numpy()
        where=torch.where
        maximum=torch.maximum
    else:
        import numpy as np
        def vector(v):
            return np.asarray(v,dtype=np.int64)
        def divide(n,d):
            return np.sign(n)*(abs(n)//d)
        steps=np.arange(4097,dtype=np.int64)[None,:,None]
        def array(x):
            return x
        where=np.where
        maximum=np.maximum
    tau=vector([1,3,7,15])[None,None,:]
    radii=steps*(1<<24)//4096
    lengths=vector([len(x) for x in rows])[:,None,None]
    data=vector([x+[x[-1]]*(max(map(len,rows))-len(x)) for x in rows])
    last=data[:,0,None,None]+radii*0
    z=last+tau*0
    peak=z*0
    writes=last*0
    for i in range(1,data.shape[1]):
        x=data[:,i,None,None]
        change=(abs(x-last)>radii)&(i<lengths)
        last=where(change,x,last)
        writes=writes+change
        z=where(i<lengths,divide(tau*z+last,tau+1),z)
        peak=maximum(peak,abs(z-z[:,0:1,:]))
    if gpu:
        if not all(x.is_cuda for x in (z,peak,writes)):
            raise RuntimeError("not on GPU")
        torch.cuda.synchronize()
    tv=vector([sum(abs(a-b) for a,b in zip(x,x[1:])) for x in rows])[:,None,None]
    if bool((peak>radii).any()) or bool(((radii+1)*writes>tv).any()):
        raise ValueError("training bound")
    def digest(x):
        return hashlib.sha256(array(x).astype("<i8").tobytes()).hexdigest()
    return dict(states=int(sum(len(x)-1 for x in rows)*4097*4),
                increases=array((writes[:,1:,:]>writes[:,:-1,:])).sum(axis=(1,2)).tolist(),
                peak=digest(peak),terminal=digest(z),counts=digest(writes))


if __name__=="__main__":
    import torch
    report=batch(INPUTS,True)
    print("device",torch.cuda.get_device_name(0),report["states"])
    with open("bounds.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=report),f,sort_keys=True)
