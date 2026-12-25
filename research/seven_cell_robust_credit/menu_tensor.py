"""Cross-check full prefix states, selected actions and both Q24 readouts."""
from hashlib import sha256
import json


def numeric(records,gpu):
    rows=[r[:3] for r in records]
    if gpu:
        import torch
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
            raise ValueError("requested T4")
        def vector(x):
            return torch.tensor(x,dtype=torch.int64,device="cuda")
        def divide(n,d):
            return torch.div(n,d,rounding_mode="trunc")
        def pack(array):
            return torch.stack(array,dim=2)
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
    mem=values[:,:,:,0]
    z1=values[:,:,:,1]
    raw=seq[:,None,:]
    preds=[]
    q=1<<24
    for h in range(2):
        weights=vector([row[3][h] for row in records])
        c=weights[:,0,None,None]
        u=weights[:,1,None,None]
        v=weights[:,2,None,None]
        total=c*q+(raw-z1)*u+(raw-mem)*v
        rounded=(abs(total)+(q>>1))>>24
        preds.append(raw+rounded*((total>0)*1-(total<0)*1))
    if gpu:
        predictions=torch.stack(preds,dim=3).cpu().numpy()
        values=values.cpu().numpy()
    else:
        predictions=np.stack(preds,axis=3)
    def pin(item):
        buf=json.dumps(item,sort_keys=True,separators=(",",":")).encode()
        return sha256(buf).hexdigest()
    keys=[]
    for k,row in enumerate(records):
        n,b=len(row[0]),row[4]
        proofs=[]
        for i in range(256):
            proofs.append([pin(values[k,i,:b].tolist()),pin(values[k,i,b:n-4,3].tolist()),
                           pin(predictions[k,i,b:n-4,:].tolist())])
        keys.append(pin(proofs))
    return keys


def batch(records,gpu):
    out=[]
    for x,r,t,weight,b in records:
        if any((1<<24)*(abs(c)+16*(abs(u)+abs(v)))+(1<<23)>=1<<63 for c,u,v in weight):
            raise ValueError("readout bound")
        if not 0<=r<=16<<24 or t not in (1,3,7,15) or max(map(abs,x))>8<<24:
            raise ValueError("state input")
    stride=6 if gpu else 1
    for i in range(0,len(records),stride):
        out.extend(numeric(records[i:i+stride],gpu))
    return dict(keys=out,steps=256*sum(len(r[0])-1 for r in records),
                predictions=512*sum(len(r[0])-r[4]-4 for r in records))


if __name__=="__main__":
    import torch
    data=batch(INPUTS,True)
    with open("transfer.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=data),f,sort_keys=True)
    print(torch.cuda.get_device_name(0),data["predictions"])
