"""Offline fixed-budget GPU editing of real handwritten digits."""
from pathlib import Path
import hashlib, json, time
import numpy as np
import torch
from sklearn.datasets import load_digits

assert torch.cuda.is_available()
torch.backends.cuda.matmul.allow_tf32=False
torch.set_float32_matmul_precision("highest")
dev="cuda"
width=64
def tick():
    torch.cuda.synchronize()
    return time.perf_counter_ns()
def arr(x):
    return torch.as_tensor(x,device=dev,dtype=torch.float32)
def biased(x):
    return torch.cat((x,torch.ones((len(x),1),device=dev)),1)
def feats(x,b):
    a=(1.3*torch.tanh(x@b)).clamp_min(0)
    return biased(torch.cat((torch.expm1(a)+torch.expm1(-a),torch.exp(-a)),1))
def ridge(h,y):
    c=h.T@h
    c.diagonal().add_(.5)
    return torch.linalg.solve(c,h.T@y)
def pulse(s):
    a=torch.asinh(s).clamp_min(0)
    return .5*(torch.expm1(a)+torch.expm1(-a))-torch.expm1(-a)
def trial(raw,yl,y,tr,te,seed,rev,k):
    old=np.arange(5)+(5 if rev else 0)
    new=np.setdiff1d(np.arange(10),old)
    rng=np.random.default_rng(seed)
    base=tr[np.isin(y[tr],old)]
    inc=np.concatenate([rng.choice(tr[y[tr]==c],k,False) for c in new])
    anc=np.concatenate([rng.choice(base[y[base]==c],8,False) for c in old])
    base,inc,anc,te=[torch.as_tensor(i,device=dev) for i in (base,inc,anc,te)]
    mu=raw[base].mean(0)
    sig=(raw[base]-mu).square().mean().sqrt()
    norm=lambda a: biased((a-mu)/sig)
    bank=arr(rng.normal(size=(65,width))/8)
    eye=torch.eye(10,device=dev)
    w0=ridge(feats(norm(raw[base]),bank),eye[yl[base]])
    xt=norm(raw[te])
    mask=torch.isin(yl[te],torch.as_tensor(old,device=dev))
    def accuracy(logits):
        hit=logits.argmax(1)==yl[te]
        return [float(hit[mask].float().mean()),float(hit[~mask].float().mean())]
    out={}
    for method in rng.permutation(["direct","discriminant","joint"]):
        start=tick()
        xa=norm(raw[anc])
        inp=torch.cat((norm(raw[inc]),xa),0)
        tgt=torch.cat((eye[yl[inc]],feats(xa,bank)@w0),0)
        if method=="direct":
            h=feats(inp,bank)
            w=w0+ridge(h,tgt-h@w0)
            ms=(tick()-start)/1e6
            out[method]=dict(accuracy=accuracy(feats(xt,bank)@w),fit_ms=ms)
        elif method=="discriminant":
            labels=tgt.argmax(1)
            hot=eye[labels]
            centers=(hot.T@inp[:,:-1])/hot.sum(0)[:,None]
            errs=inp[:,:-1]-centers[labels]
            cov=errs.T@errs/len(errs)
            cov.diagonal().add_(.25)
            slope=torch.linalg.solve(cov,centers.T)
            mat=torch.cat((slope,-.5*(slope*centers.T).sum(0,keepdim=True)),0)
            ms=(tick()-start)/1e6
            linear=xt@mat
            decoded=pulse(linear)-pulse(-linear)
            out[method]=dict(accuracy=accuracy(decoded),fit_ms=ms,
              max_error=float((decoded-linear).abs().max()),
              flips=int((decoded.argmax(1)!=linear.argmax(1)).sum()))
        else:
            b=bank.clone().requires_grad_()
            w=w0.clone().requires_grad_()
            m=[torch.zeros_like(p) for p in (b,w)]
            v=[torch.zeros_like(p) for p in (b,w)]
            elapsed=0
            for i in range(1,81):
                err=feats(inp,b)@w-tgt
                loss=.5*(err.square().sum()+.5*((b-bank).square().sum()+(w-w0).square().sum()))
                g=torch.autograd.grad(loss,(b,w))
                with torch.no_grad():
                    for p,grad,mt,vt in zip((b,w),g,m,v):
                        mt.lerp_(grad,.1)
                        vt.mul_(.999).addcmul_(grad,grad,value=.001)
                        p.addcdiv_(mt/(1-.9**i),(vt/(1-.999**i)).sqrt()+1e-8,value=-.01)
                if i in (1,5,20,80):
                    elapsed+=tick()-start
                    with torch.no_grad():
                        out["joint_"+str(i)]=dict(accuracy=accuracy(feats(xt,b)@w),fit_ms=elapsed/1e6)
                    start=tick()
    return dict(seed=seed,reverse=rev,budget=k,methods=out)
x,y=load_digits(return_X_y=True)
raw=arr(x)
yl=torch.as_tensor(y,device=dev)
train,test=[],[]
for c in range(10):
    ids=np.flatnonzero(y==c)
    cut=int(.7*len(ids))
    train.extend(ids[:cut])
    test.extend(ids[cut:])
train,test=np.array(train),np.array(test)
trial(raw,yl,y,train,train[::8],991,False,8)
rows=[trial(raw,yl,y,train,test,s,r,k) for s in (11,23,37,53,71,89) for r in (False,True) for k in (8,16,32)]
out=dict(device=torch.cuda.get_device_name(),torch=torch.__version__,cuda=torch.version.cuda,
         accuracy_order=["old","new"],n_test=len(test),
         data_sha256=hashlib.sha256(x.astype("uint8").tobytes()+y.astype("uint8").tobytes()).hexdigest(),
         trials=rows)
assert all(np.isfinite(row["methods"]["discriminant"]["max_error"]) for row in rows)
Path("result.json").write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n")
print(out["device"],out["data_sha256"],len(rows),flush=True)
