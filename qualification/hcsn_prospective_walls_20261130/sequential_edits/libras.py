"""Five-stage class arrival and interference under a changing six-bit sender."""
import argparse
import hashlib
import importlib.util
import json
import random
import subprocess
import time
from pathlib import Path

import numpy as np
import torch


HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("physical_packet",HERE.parent/"direct_packet"/"gpu_squared.py")
packet=importlib.util.module_from_spec(spec)
spec.loader.exec_module(packet)
K=15
NAMES=("replace","proximal","arrival_counts","two_anchors","full_reencode")


def split_rows(path):
    raw=path.read_bytes()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="5e6d08a54c9d09da80949ae3c18489587a28428e"
    array=np.loadtxt(path,delimiter=",")
    assert array.shape==(360,91)
    labels=array[:,-1].astype(int)-1
    xy=array[:,:-1]
    fingerprints=[hashlib.sha256(b"hcsn-libras-edits/20261130/title-group/v1\0"+r.astype("<f8").tobytes()).hexdigest() for r in xy]
    owners={}
    for token,label in zip(fingerprints,labels):
        owners.setdefault(token,set()).add(int(label))
    # This source has no cross-label duplicate raw input.
    assert all(len(v)==1 for v in owners.values())
    held=set()
    for label in range(K):
        keys=sorted(token for token,v in owners.items() if label in v)
        held.update(keys[:len(keys)//3])
    mask=np.array([v in held for v in fingerprints])
    x=2*xy.reshape(-1,45,2)-1
    # Contiguous intervals [floor(t*45/6), floor((t+1)*45/6)).
    frames=[]
    for t in range(6):
        q=x[:,t*45//6:(t+1)*45//6]
        frames.append(np.concatenate((q.mean(1),(q*q).mean(1)**.5),axis=1))
    x=torch.from_numpy(np.stack(frames,axis=1))
    y=torch.nn.functional.one_hot(torch.from_numpy(labels),K).double()
    return (x[~mask],y[~mask],np.array(fingerprints)[~mask]),(x[mask],y[mask]),{
        "raw_sha256":hashlib.sha256(raw).hexdigest(),"unique_groups":len(owners),
        "cross_label_groups":0,"train_rows":int((~mask).sum()),"held_rows":int(mask.sum()),
        "train_unique":len(owners)-len(held),"held_unique":len(held),
        "train_by_class":np.bincount(labels[~mask]).tolist(),"held_by_class":np.bincount(labels[mask]).tolist()}


def constants(x,f):
    bit=((torch.arange(64)[:,None]>>torch.arange(6)[None,:])&1).bool()
    word=torch.arange(64)
    low=torch.stack([word[(word & (1<<t))==0] for t in range(6)])
    high=low+(1<<torch.arange(6))[:,None]
    rest=torch.tensor([[j for j in range(6) if j!=t] for t in range(6)])
    other=bit[low].gather(2,rest[:,None,:].expand(-1,32,-1))
    reg=torch.eye(f.shape[1],dtype=x.dtype)*.001
    reg[0,0]=0.
    return bit,(low,high,rest,other),reg


def mass(x,w,bits):
    return packet.word_mass(packet.probs(x,w[None])[0],bits)


def sender_write(x,y,w,f,bits,indices,reg):
    row=packet.design(x)
    gram=row.T @ row+1e-7*torch.eye(w.numel(),dtype=x.dtype)
    controls=(row,gram,x.new_tensor([1.,4.]).view(2,1,1),x.new_tensor([1.,.5,.25]).view(1,3,1))
    h=packet.solve_head(mass(x,w,bits),f,y,reg)
    for _ in range(5):
        w=packet.direct_step(x,y,w,h,f,bits,indices,controls)
        h=packet.solve_head(mass(x,w,bits),f,y,reg)
    return w


def fit(counts,f,reg,old=None):
    y=counts/counts.sum()
    G=f.T @ (y.sum(1,keepdim=True)*f)+reg
    R=f.T @ y
    if old is not None:
        R=R+reg @ old
    return torch.linalg.solve(G,R),G


def simplex(x,total):
    if total==0: return torch.zeros_like(x)
    v=torch.sort(x,descending=True).values
    shifts=(v.cumsum(0)-total)/torch.arange(1,len(v)+1,dtype=x.dtype)
    j=int(torch.where(v>shifts)[0][-1])
    return (x-shifts[j]).clamp_min(0)


def metrics(counts,f,h):
    n=counts.sum(0)
    logits=f @ h
    sq=logits.square().sum(1,keepdim=True)+1-2*logits
    correct=torch.nn.functional.one_hot(logits.argmax(1),counts.shape[1]).double()
    obj=(sq*counts).sum()/n.sum()+.001*h[1:].square().sum()
    nll=-logits.log_softmax(1)
    return {"n":int(round(n.sum().item())),"accuracy":float((correct*counts).sum()/n.sum()),
            "nll":float((nll*counts).sum()/n.sum()),"obj":float(obj),
            "mse":float((sq*counts).sum()/n.sum())}


def classes_only(counts,classes):
    out=torch.zeros_like(counts)
    out[:,classes]=counts[:,classes]
    return out


@torch.no_grad()
def trial(seed,moving,train,test,f,group_size=3):
    x,y,keys=train;test_x,test_y=test
    bits,indices,reg=constants(x,f)
    labels=y.argmax(1);tl=test_y.argmax(1)
    class_count=y.shape[1]
    order=list(range(class_count));random.Random(41000+seed).shuffle(order)
    groups=[order[i:i+group_size] for i in range(0,class_count,group_size)]
    w=packet.initial_sender(x.shape[-1],seed,x)
    stale=x.new_zeros(64,class_count); history={}; prev_prox=None
    seen=[]; stages=[]
    for phase,g in enumerate(groups):
        old=list(seen);seen+=g
        inc=torch.isin(labels,torch.tensor(g))
        used=torch.isin(labels,torch.tensor(seen))
        held=torch.isin(tl,torch.tensor(seen))
        w0=w.clone()
        if moving: w=sender_write(x[inc],y[inc],w,f,bits,indices,reg)
        now_mass=mass(x[inc],w,bits)
        new_counts=now_mass.T @ y[inc]
        stale+=new_counts
        all_counts=mass(x[used],w,bits).T @ y[used]
        held_counts=mass(test_x[held],w,bits).T @ test_y[held]
        corrected=stale.clone()
        for c in old:
            anchor_ids,arrival,n=history[c]
            now=mass(x[anchor_ids],w,bits)
            corrected[:,c]=simplex(stale[:,c]+n*(now-arrival).mean(0),n)
        for c in g:
            ix=np.flatnonzero((labels==c).numpy())
            unique={}
            for i in ix: unique.setdefault(keys[i],int(i))
            anchors=[unique[key] for key in sorted(unique)[:2]]
            assert len(anchors)==2
            history[c]=(anchors,mass(x[anchors],w,bits),len(ix))
        replace,_=fit(new_counts,f,reg)
        prox,_=fit(new_counts,f,reg,prev_prox)
        prev_prox=prox
        rls,_=fit(stale,f,reg); anchored,_=fit(corrected,f,reg); joint,G=fit(all_counts,f,reg)
        heads=dict(zip(NAMES,(replace,prox,rls,anchored,joint)))
        optimum=metrics(all_counts,f,joint)["obj"]
        rows={}
        for name,h in heads.items():
            step=h-joint
            extra=float((step*(G @ step)).sum())
            tr=metrics(all_counts,f,h)
            err=abs(tr["obj"]-optimum-extra)
            assert err<1e-9 and extra>=-1e-12
            rows[name]={"true_train":tr,"true_excess_risk":extra,"identity_error":err,
                        "seen":metrics(held_counts,f,h),"new":metrics(classes_only(held_counts,g),f,h),
                        "old":metrics(classes_only(held_counts,old),f,h) if old else None,
                        "per_cohort_acc":[metrics(classes_only(held_counts,cl),f,h)["accuracy"] for cl in groups[:phase+1]],
                        "head_sha256":hashlib.sha256(h.contiguous().numpy().tobytes()).hexdigest()}
        if not moving:
            assert rows["arrival_counts"]["true_excess_risk"]<1e-20
            assert rows["two_anchors"]["true_excess_risk"]<1e-20
        nseen=int(used.sum())
        stages.append({"stage":phase+1,"classes_1_based":[c+1 for c in g],"sender_move":float((w-w0).norm()),
            "sender_sha256":hashlib.sha256(w.numpy().tobytes()).hexdigest(),
            "stale_vs_current_joint_L1":float((stale-all_counts).abs().sum()/nseen),
            "anchor_vs_current_joint_L1":float((corrected-all_counts).abs().sum()/nseen),
            "hidden_write_train_sequence_evaluations":46*int(inc.sum()) if moving else 0,
            "reencode_old_rows":nseen-int(inc.sum()),"anchor_old_rows":2*len(old),"heads":rows})
    return {"seed":seed,"schedule":"moving" if moving else "fixed","stages":stages}


def main():
    parser=argparse.ArgumentParser();parser.add_argument("data",type=Path);parser.add_argument("out",type=Path)
    args=parser.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    train,test,source=split_rows(args.data)
    original=HERE.parent/"bit_channel"/"study.cjs"
    fetch="console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    rows=json.loads(subprocess.check_output(["node","-e",fetch,str(original)]))
    f=torch.tensor(rows,dtype=torch.float64)
    result={"source":source,"receiver_shape":list(f.shape),"arms":list(NAMES),
            "trials":[trial(seed,m,train,test,f) for seed in (17,41,73) for m in (False,True)]}
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
