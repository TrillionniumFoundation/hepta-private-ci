"""Train on six prior bytes to predict the next letter category; no cross-split windows."""
import os
import time
START=float(os.environ.get("HCSN_PROCESS_START",time.perf_counter()))
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[name]="1"
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"margin_spectrum"))
from wall_bank import EditableWallBank

DTYPE=torch.float64
SHA="86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
STEPS=[0,32,64,128,256,512,1024]
GOALS=[4.25,4.,3.8,3.6,3.4]


def corpus(path):
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==SHA
    data=np.frombuffer(raw,dtype=np.uint8)
    a,b=(int(f*len(data)) for f in (.75,.8))
    vocab=np.unique(data[:a])
    look=np.full(256,len(vocab),np.int64);look[vocab]=np.arange(len(vocab))
    lower=np.arange(256);lower[65:91]+=32
    cat=np.where((lower>=97)&(lower<=122),lower-97,26)
    tokens=torch.from_numpy(look[data].copy())
    windows=tokens.unfold(0,6,1)
    labels=torch.tensor(cat[data[6:]],dtype=torch.long)
    return windows[:len(labels)],labels,len(vocab)+1,dict(train=(0,a-6),dev=(a,b-6),test=(b,len(data)-6))


def characters(p):
    z=1-2*p
    out=torch.ones(len(z),1,dtype=z.dtype,device=z.device)
    for col in reversed(z.unbind(1)):
        out=torch.cat((out,out*col[:,None]),1)
    return out[:,1:]


class ScalarModel(nn.Module):
    def __init__(self,vocab,kind,seed):
        super().__init__()
        self.kind=kind
        self.logit=nn.Parameter(torch.empty(vocab,dtype=DTYPE))
        if kind=="physical":
            self.bank=EditableWallBank(27)
        else:
            self.linear=nn.Linear(6 if kind=="additive" else 63,27,dtype=DTYPE)
        rng=torch.Generator().manual_seed(1731+seed)
        with torch.no_grad():
            self.logit.copy_(torch.randn(vocab,generator=rng,dtype=DTYPE)*.7)
            h=self.head
            h.weight.uniform_(-h.in_features**-.5,h.in_features**-.5,generator=rng)
            h.bias.uniform_(-h.in_features**-.5,h.in_features**-.5,generator=rng)

    @property
    def head(self):
        return self.bank.readout if self.kind=="physical" else self.linear

    def forward(self,tokens):
        u=self.logit[tokens].sigmoid()
        if self.kind=="physical":
            walls=self.bank.terminal_walls(u)
            feat=(walls@self.bank.sign[:,1:])/self.bank.gain
        elif self.kind=="compiled":
            feat=characters(u)
        else:
            feat=1-2*u
        return self.head(feat)


class Attention(nn.Module):
    def __init__(self,vocab):
        super().__init__()
        self.emb=nn.Embedding(vocab,10,dtype=DTYPE)
        self.pos=nn.Parameter(torch.randn(6,10,dtype=DTYPE)*.02)
        self.block=nn.TransformerEncoderLayer(10,2,14,dropout=0.,batch_first=True,
                    activation="gelu",norm_first=True,dtype=DTYPE)
        self.head=nn.Linear(10,27,dtype=DTYPE)
        self.register_buffer("causal",torch.triu(torch.ones(6,6,dtype=torch.bool),diagonal=1))

    def forward(self,tokens):
        return self.head(self.block(self.emb(tokens)+self.pos,src_mask=self.causal)[:,-1])


def indexes(seed,start,end):
    rng=np.random.default_rng(8735+seed)
    return torch.tensor(rng.integers(start,end,size=(1024,128)),dtype=torch.long)


@torch.no_grad()
def score(model,x,y,query):
    loss=0.;correct=0
    for ix in query.split(256):
        logits=model(x[ix])
        loss+=F.cross_entropy(logits,y[ix],reduction="sum").item()
        correct+=(logits.argmax(1)==y[ix]).sum().item()
    return dict(bits=loss/(len(query)*math.log(2)),correct=correct,n=len(query))


def state_arrays(model):
    if isinstance(model,ScalarModel):
        return dict(sender=model.logit.detach().numpy().copy(),weight=model.head.weight.detach().numpy().copy(),
                    bias=model.head.bias.detach().numpy().copy())
    return {k:v.detach().numpy().copy() for k,v in model.named_parameters()}


def probes(model,x,y):
    model.zero_grad(set_to_none=True)
    out=model(x);loss=F.cross_entropy(out,y);loss.backward()
    data={"logits":out.detach().numpy().copy(),"loss":np.array(loss.item())}
    if isinstance(model,ScalarModel):
        data.update(gsender=model.logit.grad.numpy().copy(),gweight=model.head.weight.grad.numpy().copy(),gbias=model.head.bias.grad.numpy().copy())
    model.zero_grad(set_to_none=True)
    return data


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,required=True);parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--kind",choices=["physical","compiled","additive","attention"],required=True)
    parser.add_argument("--out",type=Path,required=True);a=parser.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(a.seed)
    # Disable the torch 2.6 eval-only fused Transformer layer path; use the
    # same masked implementation in scoring and training for nondivergent precision.
    torch.backends.mha.set_fastpath_enabled(False)
    x,y,k,split=corpus(a.data)
    model=Attention(k) if a.kind=="attention" else ScalarModel(k,a.kind,a.seed)
    opt=torch.optim.AdamW(model.parameters(),lr=.01,weight_decay=.01,foreach=False)
    ids=indexes(a.seed,*split["train"])
    pick=np.random.default_rng(733).choice(np.arange(*split['dev']),size=4096,replace=False)
    dev=torch.tensor(pick,dtype=torch.long)
    matched=x[dev[:16]];target=y[dev[:16]]
    pre=probes(model,matched,target)
    native_check={}
    if a.kind=="physical":
        x0=matched[:3];y0=target[:3]
        short=probes(model,x0,y0)
        u=model.logit[x0].sigmoid()
        official=model.bank(u)[0][:,-1]
        F.cross_entropy(official,y0).backward()
        native_check=dict(logits=float(np.max(abs(official.detach().numpy()-short['logits']))),
            sender=float(np.max(abs(model.logit.grad.numpy()-short['gsender']))),
            weight=float(np.max(abs(model.head.weight.grad.numpy()-short['gweight']))))
        if max(native_check.values())>1.e-9:raise RuntimeError(native_check)
        model.zero_grad(set_to_none=True)
    t0=time.perf_counter();train_s=0;cpu_s=0;timeline=[];reached={str(g):None for g in GOALS}
    runtime_start=t0
    for step in range(1025):
        if step:
            t=time.perf_counter();cpu=time.process_time()
            batch=ids[step-1]
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(model(x[batch]),y[batch]).backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
            train_s+=time.perf_counter()-t;cpu_s+=time.process_time()-cpu
        if step in STEPS:
            model.eval();tick=time.perf_counter()
            val=score(model,x,y,dev)
            end=time.perf_counter()
            elapsed=end-START
            timeline.append(dict(step=step,dev=val,optimization_s=train_s,optimization_cpu_s=cpu_s,
                dev_s=end-tick,process_to_eval_s=elapsed,first_training_loop_to_eval_s=end-runtime_start))
            for goal in GOALS:
                g=str(goal)
                if val["bits"]<=goal and reached[g] is None:
                    reached[g]=dict(step=step,dev_bits=val["bits"],process_s=elapsed,optimization_s=train_s)
            model.train()
    model.eval();tick=time.perf_counter()
    test=score(model,x,y,torch.arange(*split['test']))
    test_s=time.perf_counter()-tick
    post=probes(model,matched,target)
    weights=state_arrays(model)
    wfile=a.out/(f"{a.kind}_{a.seed}_weights.npz")
    np.savez_compressed(wfile,**weights)
    probe_file=a.out/(f"{a.kind}_{a.seed}_probes.npz")
    np.savez_compressed(probe_file,**{"initial_"+k:v for k,v in pre.items()},**{"final_"+k:v for k,v in post.items()})
    row=dict(seed=a.seed,kind=a.kind,torch=str(torch.__version__),params=sum(p.numel() for p in model.parameters()),
          available_windows={s:hi-lo for s,(lo,hi) in split.items()},split_ranges=split,vocab=k,
          train_index_sha256=hashlib.sha256(ids.numpy().tobytes()).hexdigest(),
          dev_index_sha256=hashlib.sha256(dev.numpy().tobytes()).hexdigest(),raw_sha256=SHA,
          setup_s=t0-START,timeline=timeline,reached=reached,test=test,test_s=test_s,
          weights_sha256=hashlib.sha256(wfile.read_bytes()).hexdigest(),native_stream_equivalence=native_check,
          optimization_s=train_s,optimization_cpu_s=cpu_s,through_save_s=time.perf_counter()-START,
          through_save_cpu_s=time.process_time())
    (a.out/(f"{a.kind}_{a.seed}.json")).write_text(json.dumps(row,indent=1,allow_nan=False)+"\n")
    print(a.kind,a.seed,test,round(train_s,3),flush=True)

if __name__=="__main__":main()
