"""Check batched features and dense terminal-state cotangents against a pinned independent sweep."""
import os
from pathlib import Path
import sys
import json
from hashlib import sha256
import numpy as np
import torch
from qvi_tensor import Law

ROOT=Path(os.environ["QVI_SOURCE"])
sys.path.insert(0,str(ROOT.resolve()))
import qvi_batch as q
import initial_encoder_math as enc
from make_native_probe_inputs import requests
from verify_native_initial_adapter import check_pair


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def equal(out,key,a,b,tol=2.e-11):
    x,y=map(np.asarray,(a,b))
    assert x.shape==y.shape and np.isfinite(x).all() and np.isfinite(y).all()
    err=float(np.max(np.abs(x-y)))
    scaled=float(np.max(np.abs(x-y)/(1.+np.abs(x)+np.abs(y))))
    assert scaled<tol,(key,err,scaled)
    entry=out.setdefault(key,[0,0.,0.])
    entry[0]+=int(x.size)
    entry[1]=max(entry[1],err)
    entry[2]=max(entry[2],scaled)


def flatten(state):
    return torch.cat([x.flatten(2) for x in state],-1)


def test(batch,law,out,random,counts):
    p,x,a,drive=[torch.tensor([r[k]for r in batch],dtype=torch.float64,requires_grad=True)
                 for k in ("model_parameters","features","encoder_parameters","inputs")]
    # Separate the encoder inputs from the signal of the first processing tick.
    kernel=Law(p[:,:76])
    init=kernel.initial(x[:,None],a if law=="FullSimplex" else a[:,:48])
    u=np.array([r["initial_cotangent"] for r in batch])
    def compare_gradients(label,f,inputs,expected):
        bars=torch.autograd.grad(f,inputs,retain_graph=True)
        for gradient,reference in zip(bars,expected,strict=True):
            equal(out,label,gradient.detach(),reference)
    def bar(v):
        return q.State(v[:8][None],v[8:328].reshape(1,8,40),v[328:392].reshape(1,8,8),v[392:][None])
    f=(flatten(init)[:,0]*torch.tensor(u)).sum()
    px,xx,ax,r=[z.detach().numpy()for z in (p,x,a,drive)]
    refs=[enc.initial_vjp(y,z[None],w,bar(v),law)for y,z,w,v in zip(px,xx,ax,u)]
    compare_gradients("initial",f,(p,x,a),[np.stack(z).reshape(t.shape)for t,z in zip((p,x,a),zip(*refs))])
    # Shared first drive and encoder input as in actual fitting, plus a terminal law score.
    trace=[]
    feats=kernel.solve(drive[:,None],a if law=="FullSimplex" else a[:,:48],1,trace)
    ft=random.normal(size=tuple(feats.shape))
    term=random.normal(size=(len(batch),400))
    f=(feats*torch.tensor(ft)).sum()+(flatten(trace[-1][0])[:,0]*torch.tensor(term)).sum()
    target=[]
    for i in range(len(batch)):
        init=enc.initial_map(px[i],r[i,:1],ax[i],law)
        h=q.rollout(px[i,:76],r[i,:,None,:],16,state=init)
        for t,(state,aux) in enumerate(trace):
            equal(out,"state",flatten(state).detach()[i],h.state(t).flat())
            if t:
                equal(out,"features",feats[i,:,t-1].detach(),h.features(t))
                for name,z in zip(("observations","drive","target","velocity","events"),aux):
                    equal(out,name,z.detach()[i],getattr(h.steps[t-1],name))
        bars=q.feature_cotangents(h,{t+1:ft[i,:,t]for t in range(16)})
        bp,bx,b0=q.pullback(h,bars,bar(term[i]))
        gp,gx,ga=enc.initial_vjp(px[i],r[i,:1],ax[i],b0,law)
        gp[:76]+=bp
        bx[0]+=gx
        target.append((gp,bx[:,0],ga))
    compare_gradients("composed",f,(p,drive,a),list(map(np.stack,zip(*target))))
    for (b,l,h,e),aux in trace:
        equal(out,"mass",(l.sum(-1)+h.sum(-1)+e).detach(),np.ones(tuple(b.shape)))
        assert b.min()>=-.45 and b.max()<=-.05 and min(l.min(),h.min(),e.min())>=-1.e-13
        if aux is not None:
            counts[0]+=int((aux[-1]>0).sum())
            counts[1]+=int((h[...,0]>0).sum())


def direction(out,random):
    p,a,x=[torch.tensor(random.normal(0.,.35,s),dtype=torch.float64,requires_grad=True)
           for s in ((3,76),(3,48),(3,5,4,5))]
    v=[torch.tensor(random.normal(size=tuple(t.shape)),dtype=t.dtype) for t in (p,a,x)]
    z=torch.tensor(random.normal(size=(3,5,4,8)))
    def f(p,a,x):
        return (Law(p).solve(x,a)*z).sum((1,2,3))
    grad=torch.autograd.grad(f(p,a,x).sum(),(p,a,x))
    exact=sum((g*u).flatten(1).sum(1) for g,u in zip(grad,v))
    def approx(eps):
        return f(*(t+eps*d for t,d in zip((p,a,x),v)))
    h=1.e-5
    equal(out,"direction",exact.detach(),((approx(h)-approx(-h))/(2*h)).detach(),3.e-8)
    full=Law(p).solve(x,a)
    for j in (1,2,3):
        other=x.detach().clone()
        other[:,:,j:]+=.125
        assert torch.equal(Law(p).solve(other,a)[:,:,:j],full[:,:,:j])
        dx=torch.autograd.grad(full[:,:,:j].sum(),x,retain_graph=True)[0]
        assert dx[:,:,j:].count_nonzero()==0
    changed=p.detach().clone()
    changed[[0,2]]*=2.
    assert torch.equal(Law(changed).solve(x,a)[1],full[1])


def run(native=False):
    torch.set_num_threads(1)
    random=np.random.default_rng(71256)
    batch=list(requests())
    result={}
    hits=[0,0]
    for j,name in enumerate(("ResetDeposit","FullSimplex")):
        test(batch[4*j:4*j+4],name,result,random,hits)
    direction(result,random)
    assert min(hits)>0
    sources=[Path(__file__),Path("qvi_tensor.py"),Path("qvi_probe.py")]
    refs=[ROOT/k for k in ("qvi_batch.py","initial_encoder_math.py","make_native_probe_inputs.py",
                           "verify_native_initial_adapter.py")]
    rec=dict(sources={p.name:digest(p)for p in sources},reference={p.name:digest(p)for p in refs},
             tests=result,events=hits,torch=str(torch.__version__))
    if native:
        manifest=json.loads((ROOT/"manifest.json").read_bytes())
        assert manifest["inputs"]==digest(ROOT/"inputs.jsonl") and manifest["outputs"]==digest(ROOT/"native.jsonl")
        assert manifest["source"]==digest("qvi_probe.py")
        values=[json.loads(x) for x in (ROOT/"native.jsonl").read_text().splitlines()]
        pairs=[check_pair(a,b)for a,b in zip(batch,values,strict=True)]
        rec.update(manifest=manifest,native=[{k:v for k,v in r.items() if k!="fields"}for r in pairs])
        with Path("qvi-check.json").open("x")as f:
            json.dump(rec,f,sort_keys=True,allow_nan=False,indent=2)
            f.write("\n")
    print(hits,result,flush=True)


if __name__=="__main__":
    run("--native" in sys.argv)
