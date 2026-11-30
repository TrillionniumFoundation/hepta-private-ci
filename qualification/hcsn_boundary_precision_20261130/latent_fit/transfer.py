"""Cross-corpus, native-serialization and same-objective test for full and online EM."""
import time
START=time.perf_counter()
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import torch

from train import ALPHA, BIT_NP, EditableWallBank, adam_epoch, em_step, evaluate, get_data, initial, mix_np, windows


def data_for(path):
    if path.is_file():
        return get_data(path)
    hashes=["fcea919f6cf83f35d4d00c6cbf08040d13d4155226340912e2fef9c9c4102cbf",
        "c9fe6985fe0d4ccb578183407d7668fc6066c20700cb4cf87d8ff1cc34df1bf2",
        "dd65dff31e70846b2a6030a87482edcd5d199130cdcfa1f3dccbb033728deee0"]
    data=[]
    for part,sha in zip(("train","valid","test"),hashes):
        blob=(path/f"ptb.{part}.txt").read_bytes()
        if hashlib.sha256(blob).hexdigest()!=sha:raise ValueError(part)
        data.append(windows(blob))
    train,valid,test=data
    ix=np.random.default_rng(7101).choice(len(train),32768,replace=False)
    return train[ix].copy(),valid[np.linspace(0,len(valid)-1,4096).round().astype(int)].copy(),test


def sufficient(p,q,x,y):
    resp=mix_np(p,x)*q[:,y].T
    resp/=resp.sum(1,keepdims=True)
    expbit=resp @ BIT_NP
    total=np.bincount(x.ravel(),minlength=27)
    yes=np.bincount(x.ravel(),weights=expbit.ravel(),minlength=27)
    cats=np.eye(27)[y].T@resp
    return yes/len(x),total/len(x),cats.T/len(x)


class Online:
    def __init__(self,p,q,rows):
        self.total=np.bincount(rows[:,:6].ravel(),minlength=27)/len(rows)
        self.yes=self.total*p
        self.counts=q/64
        self.t=0

    def step(self,p,q,rows,ix):
        block=rows[ix]
        # Estimate sufficient statistics per example; priors have the same full-data scale.
        y,t,c=sufficient(p,q,block[:,:6],block[:,6])
        self.t+=1;rho=(8+self.t)**(-.6)
        self.yes+=rho*(y-self.yes);self.total+=rho*(t-self.total);self.counts+=rho*(c-self.counts)
        a=ALPHA/len(rows)
        return (self.yes+a)/(self.total+2*a),(self.counts+a)/(self.counts.sum(1,keepdims=True)+27*a)


def store_native(p,q,probe,name):
    net=EditableWallBank(27).set_vertex_values_(torch.from_numpy(q))
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/name
        torch.save(dict(sender=torch.from_numpy(p),receiver=net.state_dict()),path)
        d=torch.load(path,weights_only=True);restored=EditableWallBank(27)
        restored.load_state_dict(d["receiver"])
        with torch.no_grad():
            physical=restored(d["sender"][torch.from_numpy(probe.copy())])[0][:,-1].numpy()
    delta=float(abs(physical-mix_np(p,probe)@q).max())
    if delta>1e-8:raise RuntimeError(delta)
    return delta


def main(args):
    torch.set_num_threads(1)
    train,val,test=data_for(args.data);p,q=initial(args.seed,train)
    rng=np.random.default_rng(87000+args.seed);tdata=torch.from_numpy(train)
    if args.method=="adam":
        logit=torch.tensor(np.log(p)-np.log1p(-p),requires_grad=True)
        values=torch.tensor(np.log(q),requires_grad=True)
        opt=torch.optim.Adam([logit,values],lr=.03)
    if args.method=="online":
        online=Online(p,q,train)
    fit=check=export=0.;stages=[];gates={}
    for epoch in range(21):
        if epoch:
            t=time.perf_counter()
            if args.method=="em":
                p,q=em_step(p,q,train)
            elif args.method=="adam":
                adam_epoch(tdata,rng.permutation(len(train)),logit,values,opt)
                p=logit.sigmoid().detach().numpy();q=values.softmax(1).detach().numpy()
            else:
                for ix in np.array_split(rng.permutation(len(train)),128):
                    p,q=online.step(p,q,train,ix)
            fit+=time.perf_counter()-t
        t=time.perf_counter();score=evaluate(p,q,val);check+=time.perf_counter()-t
        if epoch==0:base=score
        passed=[str(d) for d in (.1,.2) if str(d) not in gates and score<=base-d]
        if epoch==20:passed.append("final")
        t=time.perf_counter()
        if passed:
            delta=store_native(p,q,val[:96,:6],f"{args.method}-{epoch}.pt")
            export+=time.perf_counter()-t
            for key in passed:
                gates[key]=dict(epoch=epoch,validation=score,elapsed_from_preimports=time.perf_counter()-START,
                    fit_seconds=fit,validation_seconds=check,all_exports_seconds=export,
                    native_max_error=delta,seen=epoch*len(train),physical_probes=96)
        stages.append(dict(epoch=epoch,validation=score,fit_s=fit))
    output=Path(args.out);output.mkdir(exist_ok=True,parents=True)
    result=dict(seed=args.seed,method=args.method,corpus="ptb" if args.data.is_dir() else "shakespeare",
        train_n=len(train),val_n=len(val),test_n=len(test),gates=gates,trajectory=stages,
        test_bits=evaluate(p,q,test),final_train_bits=evaluate(p,q,train))
    np.savez_compressed(output/f"{args.method}-{args.seed}.npz",p=p,q=q)
    result["preimport_to_final_test_and_write_s"]=time.perf_counter()-START
    (output/f"{args.method}-{args.seed}.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path);parser.add_argument("method",choices=["em","online","adam"])
    parser.add_argument("seed",type=int);parser.add_argument("out",type=Path)
    main(parser.parse_args())
