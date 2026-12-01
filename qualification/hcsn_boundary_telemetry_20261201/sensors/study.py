import argparse
import hashlib
import json
import os
import platform
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import balanced_accuracy_score
from sklearn.svm import SVC
from torch.nn import functional as F

from models import Attention, CellEncoder, price_table, validate

ARCHIVE="16ad0ce709f3f00df18f348610d15bce0884b79e2143f57f446493673f02b8e0"


def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ARCHIVE:
        raise ValueError("Unexpected UCI MHEALTH archive")
    data=[]
    with zipfile.ZipFile(path) as f:
        for subject in range(1,11):
            a=np.loadtxt(f.open(f"MHEALTHDATASET/mHealth_subject{subject}.log"),dtype=np.float32)
            bounds=np.r_[0,np.flatnonzero(np.diff(a[:,-1]))+1,len(a)]
            for l,r in zip(bounds[:-1],bounds[1:]):
                label=int(a[l,-1])
                if label:
                    for k in range(l,r-99,100):
                        data.append((a[k:k+100,:23],label-1,subject))
    return tuple(np.array(s) for s in zip(*data))


def scores(pred,y,subjects):
    return {int(s):dict(n=int((subjects==s).sum()),correct=int(np.sum(pred[subjects==s]==y[subjects==s])),
               balanced=float(balanced_accuracy_score(y[subjects==s],pred[subjects==s])))
            for s in np.unique(subjects)}


def prep(x,train):
    mean=x[train].mean((0,1))
    scale=x[train].std((0,1))
    return torch.from_numpy(((x-mean)/np.maximum(scale,1e-6)).reshape(-1,20,115))


def modes(x):
    yield "all",x
    z=x.reshape(-1,20,5,23)
    for key,retain in (("movement",False),("ecg",True)):
        t=torch.zeros_like(z) if retain else z.clone()
        if retain:
            t[:,:,:,3:5]=z[:,:,:,3:5]
        else:
            t[:,:,:,3:5]=0.
        yield key,t.reshape(-1,20,115)


def ridge(h,y):
    h=np.array(h,dtype=np.float64)
    mean=h.mean(0)
    t=np.eye(12)[y]
    u=t.mean(0)
    a=h-mean
    w=np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@(t-u))
    return lambda x:np.argmax((np.asarray(x)-mean)@w+u,1)


def summary(seq):
    v=seq.reshape(-1,100,23)
    return torch.cat([v.mean(1),v.std(1,unbiased=False)],1).numpy()


def evaluate(predict,x,y,s):
    out={}
    for key,xm in modes(x):
        p=np.asarray(predict(xm))
        out[key]=dict(scores=scores(p,y,s),predictions=p.tolist())
    return out


def make_model(name,tables):
    return Attention() if name=="attention" else CellEncoder(name,tables.get(name))


def predict(model,x):
    with torch.no_grad():
        return torch.cat([model(b).argmax(1) for b in x.split(256)]).numpy()


def train_arm(name,xt,yt,xd,yd,xv,yv,subjects,tables,seed):
    t0=time.perf_counter()
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    model=make_model(name,tables)
    optimizer=torch.optim.Adam(model.parameters(),lr=.003)
    a=time.perf_counter()-t0
    clocks=(2.,5.)
    seen=set()
    records=[]
    states={}
    epoch=0
    while epoch<120 or len(seen)<len(clocks):
        t0=time.perf_counter()
        i=rng.integers(len(xt),size=64)
        optimizer.zero_grad(set_to_none=True)
        loss=F.cross_entropy(model(xt[i]),yt[i])
        loss.backward()
        optimizer.step()
        epoch+=1
        a+=time.perf_counter()-t0
        tags=[str(c)+"s" for c in clocks if c not in seen and a>=c]
        seen.update(c for c in clocks if a>=c)
        if epoch in (20,60,120):
            tags.append(str(epoch)+"steps")
        if tags:
            with torch.no_grad():
                acc=float(np.mean(predict(model,xd)==yd))
            records.append(dict(tags=tags,step=epoch,elapsed=a,dev=acc))
            states[epoch]={k:v.detach().clone() for k,v in model.state_dict().items()}
    best=max((r for r in records if r["step"] in (20,60,120)),key=lambda r:(r["dev"],-r["step"]))
    for r in records:
        model.load_state_dict(states[r["step"]])
        r["target"]=evaluate(lambda v:predict(model,v),xv,yv,subjects)
    return dict(name=name,parameters=sum(p.numel() for p in model.parameters()),
                selected=best["step"],checkpoints=records,fit_seconds=a)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--folds",nargs="+",type=int,default=list(range(5)))
    args=p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    t=time.perf_counter()
    data,y,ids=load(args.archive)
    parse=time.perf_counter()-t
    t=time.perf_counter()
    tables={k:price_table(k) for k in ("native","generic")}
    setup=time.perf_counter()-t
    args.dest.mkdir(exist_ok=True)
    for fold in args.folds:
        test=[1+2*fold,2+2*fold]
        dev=test[-1]%10+1
        it=np.flatnonzero(~np.isin(ids,test+[dev]))
        iv=np.flatnonzero(np.isin(ids,test))
        idev=np.flatnonzero(ids==dev)
        xx=prep(data,it)
        xt,xd,xv=xx[it],xx[idev],xx[iv]
        seed=7401+fold
        out=dict(fold=fold,test=test,dev=dev,archive_sha256=ARCHIVE,subjects=ids[iv].tolist(),
                 truth=y[iv].tolist(),counts=[len(it),len(idev),len(iv)],seed=seed,parse_seconds=parse,
                 common_table_seconds=setup,validation=validate(),torch=torch.__version__,
                 python=platform.python_version(),models=[],baselines={})
        for name in ("ridge","rbf","frozen-native","frozen-generic"):
            t=time.perf_counter()
            if name in ("ridge","rbf"):
                encode=summary
            else:
                torch.manual_seed(seed)
                net=make_model(name.split("-")[1],tables)
                def encode(a):
                    with torch.no_grad():
                        return torch.cat([net.encode(z) for z in a.split(256)]).numpy()
            x=encode(xt)
            head=ridge(x,y[it]) if name!="rbf" else SVC(C=1,gamma="scale").fit(x,y[it]).predict
            train_elapsed=time.perf_counter()-t
            out["baselines"][name]=dict(fit_seconds=train_elapsed,
                       target=evaluate(lambda v:head(encode(v)),xv,y[iv],ids[iv]))
        order=np.random.default_rng(seed+812).permutation(["native","generic","lif","attention"])
        for name in order:
            try:
                arm=train_arm(name,xt,torch.tensor(y[it]),xd,y[idev],xv,y[iv],ids[iv],tables,seed)
            except Exception as e:
                raise RuntimeError(f"fold {fold} arm {name}") from e
            out["models"].append(arm)
            temp=args.dest/(f"fold{fold}.tmp")
            temp.write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n")
            os.replace(temp,args.dest/f"fold{fold}.json")
            print(fold,name,arm["selected"],arm["fit_seconds"],flush=True)


if __name__=="__main__":
    main()
