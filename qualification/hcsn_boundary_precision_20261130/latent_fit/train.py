"""Train both latent sending rates and a normalized 64-corner readout without backpropagation."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.special import expit, logsumexp
import torch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"margin_spectrum"))
from wall_bank import EditableWallBank

BIT_NP = ((np.arange(64)[:,None]>>np.arange(5,-1,-1)) & 1)
BITS = torch.from_numpy(BIT_NP).double()
ALPHA=1e-3
STAGES={0,1,2,4,8,12,16,20}


def windows(data):
    lut=np.full(256,26,np.int64)
    for i in range(26):
        lut[[65+i,97+i]]=i
    encoded=lut[np.frombuffer(data,dtype=np.uint8)]
    return np.lib.stride_tricks.sliding_window_view(encoded,7)


def get_data(path):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!="86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed":
        raise ValueError("incorrect source")
    a,b=len(raw)*3//4,len(raw)*4//5
    tr,va,te=map(windows,(raw[:a],raw[a:b],raw[b:]))
    ix=np.random.default_rng(7101).choice(len(tr),32768,replace=False)
    val_indices=np.linspace(0,len(va)-1,4096).round().astype(int)
    return tr[ix].copy(),va[val_indices].copy(),te


def mix_np(p, x):
    # Logits need no clamping because both update routes keep theta strictly in the interior.
    rates=p[x]
    return np.exp(np.log1p(-rates).sum(1)[:,None]+(np.log(rates)-np.log1p(-rates))@BIT_NP.T)


def evaluate(p,q,rows):
    total=0.
    for k in range(0,len(rows),8192):
        batch=rows[k:k+8192];x,y=batch[:,:6],batch[:,6]
        prob=(mix_np(p,x)*q[:,y].T).sum(1)
        total-=np.log(prob).sum()
    return float(total/len(rows)/np.log(2))


def initial(seed, data):
    rng=np.random.default_rng(seed)
    p=rng.uniform(.1,.9,27)
    counts=np.bincount(data[:,-1],minlength=27)+1.
    values=np.log(counts)[None]+rng.normal(0,.3,(64,27))
    q=np.exp(values-logsumexp(values,axis=1,keepdims=True))
    return p,q


def em_step(p,q,rows):
    successes=np.zeros(27)
    total=np.zeros(27)
    counts=np.zeros((27,64))
    for start in range(0,len(rows),2048):
        block=rows[start:start+2048];x=block[:,:6];y=block[:,6]
        resp=mix_np(p,x)*q[:,y].T
        resp/=resp.sum(1,keepdims=True)
        for cat in np.unique(y):
            counts[cat]+=resp[y==cat].sum(0)
        flip=resp@BIT_NP
        successes+=np.bincount(x.reshape(-1),weights=flip.reshape(-1),minlength=27)
        total+=np.bincount(x.reshape(-1),minlength=27)
    return (successes+ALPHA)/(total+2*ALPHA), (counts.T+ALPHA)/(counts.sum(0)[:,None]+27*ALPHA)


def penalty(p,q):
    return -ALPHA*(np.log(p).sum()+np.log1p(-p).sum()+np.log(q).sum())


def adam_epoch(rows,order,logit,values,opt):
    for ix in np.array_split(order,len(rows)//256):
        x=rows[ix,:6];y=rows[ix,6]
        # Stable log-domain likelihood and strong vectorized implementation, same scalar objective.
        pr=logit[x]
        log_prior=torch.nn.functional.logsigmoid(-pr).sum(1,keepdim=True)+pr@BITS.T
        log_q=values.log_softmax(1)
        loss=-torch.logsumexp(log_prior+log_q[:,y].T,dim=1).mean()
        prior=-ALPHA*(torch.nn.functional.logsigmoid(logit).sum()
            +torch.nn.functional.logsigmoid(-logit).sum()+log_q.sum())/len(rows)
        opt.zero_grad();(loss+prior).backward();opt.step()


def run(args):
    start=time.perf_counter();torch.set_num_threads(1)
    train,val,test=get_data(args.corpus)
    p,q=initial(args.seed,train);p0=p.copy();q0=q.copy()
    route=args.method
    if route=="adam":
        logit=torch.tensor(np.log(p)-np.log1p(-p),requires_grad=True)
        values=torch.tensor(np.log(q),requires_grad=True)
        opt=torch.optim.Adam([logit,values],lr=.03)
    tdata=torch.from_numpy(train)
    rng=np.random.default_rng(87000+args.seed)
    events=[];fit=0.;val_s=0.;objectives=[]
    for epoch in range(21):
        if epoch:
            begin=time.perf_counter()
            if route=="em":p,q=em_step(p,q,train)
            else:
                adam_epoch(tdata,rng.permutation(len(train)),logit,values,opt)
                p=logit.sigmoid().detach().numpy();q=values.softmax(1).detach().numpy()
            fit+=time.perf_counter()-begin
        if route=="em":
            objectives.append(evaluate(p,q,train)*len(train)*np.log(2)+penalty(p,q))
        if epoch in STAGES:
            begin=time.perf_counter();bpc=evaluate(p,q,val);val_s+=time.perf_counter()-begin
            events.append(dict(epoch=epoch,validation=bpc,fit_seconds=fit,validation_seconds=val_s,
                               selected_compute_seconds=fit+val_s,process_elapsed=time.perf_counter()-start))
    cal=time.perf_counter();network=EditableWallBank(27)
    network.set_vertex_values_(torch.from_numpy(q))
    probe=train[np.linspace(0,len(train)-1,256).astype(int),:6]
    with torch.no_grad():
        native=network(torch.from_numpy(p[probe]))[0][:,-1].numpy()
    fast=mix_np(p,probe)@q
    err=float(np.max(abs(native-fast)))
    if err>1e-8:raise RuntimeError("physical write changed the learned distribution")
    if objectives and max(np.diff(objectives))>1e-7:raise RuntimeError("EM lost observed-objective monotonicity")
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/f"{route}-{args.seed}.npz",p=p,q=q)
    record=dict(route=route,seed=args.seed,checkpoints=events,train_n=len(train),validation_n=len(val),
        test_n=len(test),test_bits=evaluate(p,q,test),train_bits=evaluate(p,q,train),fit_seconds=fit,
        probe_max_error=err,fit_p_max_move=float(np.max(abs(p-p0))),fit_q_max_move=float(np.max(abs(q-q0))),
        regularized_objectives=objectives,compile_verify_score_and_save_seconds=time.perf_counter()-cal,
        total_after_import_seconds=time.perf_counter()-start)
    (out/f"{route}-{args.seed}.json").write_text(json.dumps(record,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path);parser.add_argument("method",choices=["em","adam"])
    parser.add_argument("seed",type=int);parser.add_argument("out",type=Path)
    run(parser.parse_args())
