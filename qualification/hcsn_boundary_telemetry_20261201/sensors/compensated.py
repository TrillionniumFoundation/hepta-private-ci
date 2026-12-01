"""Reset-compatible observable and participant-held-out end-to-end fits."""
import argparse
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from models import Attention, CellEncoder, interpolate, price_table, Surrogate
from study import load,scores

ARMS=("jump","w1","w3","generic-w3","drive3","h3","phase","lif","attention")


class Receiver(CellEncoder):
    def __init__(self,name,table,width=16):
        super().__init__(name,table,width)

    def encode(self,seq):
        if self.name=="lif":
            return super().encode(seq)
        x=.65*torch.sigmoid(self.project(seq))
        # By He–Xiong homogeneity, sending x is equivalent to B0*exp(-x) at fixed V=B0.
        eq,loss=interpolate(x,self.table).unbind(-1)
        drive=.15+1.7*torch.sigmoid(self.bias+F.softplus(self.recruit)*loss-F.softplus(self.restore)*eq)
        v=torch.zeros_like(x[:,0])
        tr=torch.zeros_like(v)
        total=torch.zeros_like(v)
        k=1 if self.name in ("w1","jump","phase") else 3
        for d in drive.unbind(1):
            if self.name=="drive3":
                tr=tr*np.exp(-.6)+2*d*(-np.expm1(-.6))/3
                read=tr
            else:
                v,tr=advance(v,tr,d,k)
                read=observe(v,tr,self.name)
            total=total+read
        return torch.cat([total/seq.shape[1],read],1)


def advance(v,tr,d,k):
    free=d+(v-d)*np.exp(-.2)
    hit=free>=.5
    dh=torch.where(hit,d,torch.ones_like(d))
    vh=torch.where(hit,v,torch.zeros_like(v))
    residual=.2-torch.log((dh-vh)/(dh-.5))
    v=torch.where(hit,-dh*torch.expm1(-residual),free)
    tr=tr*np.exp(-.2*k)+torch.where(hit,torch.exp(-k*residual),torch.zeros_like(v))
    return v,tr


def observe(v,tr,name):
    s=2*v
    if name=="jump": return tr
    if name=="h3": return tr+3*s-6*s.square()+4*s.pow(3)
    if name=="phase":
        shape=torch.exp(4-torch.reciprocal((s*(1-s)).clamp(min=1e-12)))
        return tr+s+.2*shape
    return tr+s


def check():
    d0=.5/(-np.expm1(-.2))
    out={}
    for name,k in [("jump",1),("w1",1),("w3",3),("h3",3),("phase",1)]:
        values=[]
        for eps in (-1e-5,-1e-7,1e-7,1e-5):
            d=torch.tensor(d0+eps,dtype=torch.float64,requires_grad=True)
            v,tr=advance(d*0,d*0,d,k)
            y=observe(v,tr,name)
            grad,=torch.autograd.grad(y,d)
            values.append([eps,y.item(),grad.item()])
        out[name]=values
    assert abs(out["jump"][2][1]-out["jump"][1][1])>.9
    for name in ("h3","phase","w1"):
        assert abs(out[name][2][1]-out[name][1][1])<1e-6
        assert abs(out[name][2][2]-out[name][1][2])<1e-6
    assert abs(out["w3"][2][2]-out["w3"][1][2])>.1
    rng=np.random.default_rng(418)
    v=tr=lin=torch.tensor(0.,dtype=torch.float64)
    dif=[]
    for d in torch.tensor(rng.uniform(.2,1.8,300),dtype=torch.float64):
        v,tr=advance(v,tr,d,1)
        lin=lin*np.exp(-.2)+2*d*(-np.expm1(-.2))
        dif.append(abs((tr+2*v-lin).item()))
    assert max(dif)<1e-12
    return dict(event_endpoint=out,linear_identity_max=max(dif))


def load_har(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!="c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031":
        raise ValueError("HAR archive digest")
    with zipfile.ZipFile(path) as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read("UCI HAR Dataset.zip"))) as f:
            xs=[];ys=[];ids=[]
            for split in ("train","test"):
                prefix=f"UCI HAR Dataset/{split}/"
                def read(name,dtype):
                    with f.open(prefix+name) as g:
                        return np.loadtxt(g,dtype=dtype)
                channels=[read(f"Inertial Signals/{a}_{b}_{split}.txt",np.float32)
                          for a in ("body_acc","body_gyro","total_acc") for b in "xyz"]
                xs.append(np.stack(channels,-1))
                ys.append(read("y_"+split+".txt",int)-1)
                ids.append(read("subject_"+split+".txt",int))
            train_ids=sorted(set(ids[0]))
            test=sorted(set(ids[1]))
            assert not set(test)&set(train_ids)
            return np.concatenate(xs),np.concatenate(ys),np.concatenate(ids),[(test,train_ids[-3:])]


def make(name,tables,features,tokens,nclass,seed):
    torch.manual_seed(seed)
    net=Attention() if name=="attention" else Receiver(name,None if name=="lif" else tables["generic" if name=="generic-w3" else "native"])
    if features!=115:
        width=net.project.out_features
        net.project=nn.Linear(features,width)
        net.readout=nn.Linear(2*width,nclass)
        if name=="attention":
            net.pos=nn.Parameter(torch.zeros(tokens,width))
    return net


def predict(net,x):
    with torch.no_grad():
        return torch.cat([net(z).argmax(1) for z in x.split(256)]).numpy()


def set_ridge(net,x,y):
    with torch.no_grad():
        h=torch.cat([net.encode(z) for z in x.split(256)]).double()
        m=h.mean(0)
        sd=h.std(0,unbiased=False).clamp(min=1e-5)
        a=(h-m)/sd
        t=F.one_hot(y,num_classes=net.readout.out_features).double()
        w=torch.linalg.solve(a.T@a+torch.eye(a.shape[1],dtype=a.dtype),a.T@(t-t.mean(0)))
        w=w/sd[:,None]
        net.readout.weight.copy_(5*w.T)
        net.readout.bias.copy_(5*(t.mean(0)-m@w))


def fit(name,init,xt,yt,xd,yd,xv,yv,ids,tables,seed):
    start=time.perf_counter()
    shape=(xt.shape[-1],xt.shape[1],int(yt.max()+1))
    net=make(name,tables,*shape,seed)
    if init=="ridge":
        set_ridge(net,xt,yt)
    opt=torch.optim.Adam(net.parameters(),lr=.003)
    fit_time=time.perf_counter()-start
    rng=np.random.default_rng(seed)
    records=[];states={}
    for k in range(121):
        if k:
            start=time.perf_counter()
            i=rng.integers(len(xt),size=64)
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(net(xt[i]),yt[i]).backward()
            opt.step()
            fit_time+=time.perf_counter()-start
        if k in (0,20,60,120):
            records.append(dict(step=k,fit_seconds=fit_time,dev=float(np.mean(predict(net,xd)==yd))))
            states[k]={p:v.detach().clone() for p,v in net.state_dict().items()}
    best=max(records,key=lambda r:(r["dev"],-r["step"]))["step"]
    for r in records:
        net.load_state_dict(states[r["step"]])
        pred=predict(net,xv)
        r["test_correct"]=int((pred==yv).sum())
        r["test_scores"]=scores(pred,yv,ids)
        r["predictions"]=pred.tolist()
    return dict(name=name,initialization=init,selected=best,states=records)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("dataset",choices=["mhealth","har"])
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    q=p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    tables={k:price_table(k) for k in ("native","generic")}
    if q.dataset=="har":
        data,y,ids,folds=load_har(q.archive)
        tokens=16
    else:
        data,y,ids=load(q.archive)
        folds=[([2*f+1,2*f+2],[(2*f+2)%10+1]) for f in range(5)]
        tokens=20
    q.output.mkdir(exist_ok=True)
    for f,(test,dev) in enumerate(folds):
        iv=np.where(np.isin(ids,test))[0]
        idv=np.where(np.isin(ids,dev))[0]
        it=np.where(~np.isin(ids,list(test)+list(dev)))[0]
        a=data[it]
        x=torch.from_numpy(((data-a.mean((0,1)))/np.maximum(a.std((0,1)),1e-6)).reshape(len(y),tokens,-1))
        out=dict(dataset=q.dataset,seed=7401+f,ids=ids[iv].tolist(),truth=y[iv].tolist(),counts=[len(it),len(idv),len(iv)],
                 dev_ids=[int(d) for d in dev],test_ids=[int(d) for d in test],sanity=check(),fits=[])
        arms=[(n,k) for n in ARMS for k in ("random","ridge")]
        for idx in np.random.default_rng(256+f).permutation(len(arms)):
            name,k=arms[idx]
            out["fits"].append(fit(name,k,x[it],torch.tensor(y[it]),x[idv],y[idv],x[iv],y[iv],ids[iv],tables,7401+f))
            dest=q.output/f"{q.dataset}-{f}.json"
            dest.with_suffix(".tmp").write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n")
            dest.with_suffix(".tmp").replace(dest)
            print(q.dataset,f,name,k,flush=True)


if __name__=="__main__":
    main()
