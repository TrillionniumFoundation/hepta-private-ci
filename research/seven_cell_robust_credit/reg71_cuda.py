"""Exact finite-horizon negative control. No external data, no training or credentials."""
import hashlib
import json
import time
import torch as t

U=1<<16
W=1<<28
D=2*U**2
K=16
H=20
B=H//4
assert H<48 and H%4==0
METHODS=["share","reset","inherit","mid","kt0","half"]


def pool(w,x):
    den=w.sum(1)
    return (2*(w*x).sum(1)+den)//(2*den)


def step(w,q,x,y):
    p=q[:,None]
    return (w*(D+(p-y[:,None]*U)*(p-x))+D-1)//D


def renew(w):
    d=w.sum(1,keepdim=True)
    c=(W//2)*w
    r=c%d
    raw=W//32+c//d
    # Indices are already ordered. Stable sort implements lower index first.
    rank=t.argsort(t.argsort(r,dim=1,descending=True,stable=True),dim=1)
    return raw+(rank<W-raw.sum(1,keepdim=True))


def cases(ids):
    zero=t.zeros_like(ids)
    mid=zero+U//2
    labels=[(ids>>(H-1-j))&1 for j in range(H)]
    reset=(zero[:,None]+W//16).expand(-1,K)
    carry=share=reset
    scores=t.zeros((len(ids),len(METHODS)),device=ids.device,dtype=t.long)
    changes=zero
    boundary=zero
    for j in range(H):
        if j and j%B==0:
            reset=(zero[:,None]+W//16).expand(-1,K)
            share=renew(share)
        x=[zero,zero+U,mid,labels[j-1]*U if j else mid,mid,mid]
        for k in (0,1,2,3,4,8,16,24):
            n=ones=zero
            for i in range(k,j):
                eq=(((ids>>(H-j))^(ids>>(H-i)))&((1<<k)-1))==0
                n=n+eq
                ones=ones+eq*labels[i]
            x.append(((2*ones+1)*U+n+1)//(2*(n+1)))
        x=t.stack(x+[mid,mid],1)
        s,r,h=pool(share,x),pool(reset,x),pool(carry,x)
        v=t.stack((2*s,2*r,2*h,r+h,2*x[:,6],2*mid),1)
        y=labels[j]
        scores=scores+(v-2*y[:,None]*U)**2
        share,reset,carry=step(share,s,x,y),step(reset,r,x,y),step(carry,h,x,y)
        if j:
            changes=changes+(y!=labels[j-1])
            if j%B==0:
                boundary=boundary+(y!=labels[j-1])
    return scores,changes,boundary


def run():
    assert t.cuda.is_available()
    gpu=t.cuda.get_device_name(0)
    assert "T4" in gpu
    start=time.monotonic()
    ids=t.arange(1<<H,dtype=t.long,device="cuda")
    values,changes,boundary=(t.cat(z) for z in zip(*(cases(s) for s in ids.split(65536))))
    t.cuda.synchronize()
    assert values.is_cuda and values.shape==(1<<H,len(METHODS))
    assert (values[:,5]==H*U**2).all().item()
    def summarize(mask):
        x=values[mask]
        return [len(x),*x.sum(0).tolist()]
    delta=values[:,:1]-values
    lo,hi=t.argmin(delta,dim=0),t.argmax(delta,dim=0)
    witness_ids=t.unique(t.cat((lo,hi,ids[:1],ids[-1:],ids[1::65537])))
    witness={str(i):values[i].tolist() for i in witness_ids.tolist()}
    report=dict(h=H,unit=4*U**2,methods=METHODS,states=1<<H,
                total=values.sum(0).tolist(),wins=(delta<0).sum(0).tolist(),
                losses=(delta>0).sum(0).tolist(),argmin=lo.tolist(),argmax=hi.tolist(),
                switches=[summarize(changes==k) for k in range(H)],
                boundary=[summarize(boundary==k) for k in range(4)],witness=witness,
                score_sha256=hashlib.sha256(values.cpu().numpy().astype("<i8").tobytes()).hexdigest())
    assert max(report["total"])<(1<<63)
    out=dict(device=gpu,torch=str(t.__version__),seconds=time.monotonic()-start,
             peak=t.cuda.max_memory_allocated(),report=report)
    data=(json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode()
    with open("result.json","xb") as file:
        file.write(data)
    print(len(data),hashlib.sha256(data).hexdigest(),gpu,report["score_sha256"])


if __name__=="__main__":
    run()
