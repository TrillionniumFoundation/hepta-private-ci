"""Auditable equal-token and equal-wall character modeling with physical wires."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import time
from collections import Counter

import torch
from torch import nn
from torch.nn import functional as F


GAIN = .2935240822179327
LO = math.log1p(-GAIN)
SPAN = math.log1p(GAIN)-LO
T = 32
CORPUS_HASH = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"


def split(raw):
    assert hashlib.sha256(raw).hexdigest() == CORPUS_HASH
    cuts = [0, len(raw)*9//10, len(raw)*95//100, len(raw)]
    vocab = sorted(set(raw[:cuts[1]]))
    ids = {c:i for i,c in enumerate(vocab)}
    stream = torch.tensor([ids[c] for c in raw], dtype=torch.uint8)
    parts = []
    covered = []
    for lo,hi in zip(cuts,cuts[1:]):
        rows = stream[lo:hi].unfold(0,T+1,T)
        parts.append(rows)
        targets = (lo+1, lo+(len(rows)*T))
        assert targets[1] < hi and (not covered or covered[-1][1] < targets[0])
        covered.append(targets)
    return parts, {"target_ranges_inclusive":covered,"chars":len(raw),"cuts":cuts,
                   "vocab":vocab,"blocks":[len(p) for p in parts],"sha256":CORPUS_HASH}


def bern(q):
    p = torch.ones_like(q[...,:1])
    for i in range(3):
        v = q[...,i:i+1]
        p = torch.cat((p*(1-v),p*v),-1)
    return p


class Sender(nn.Module):
    def __init__(self, width, hidden, outputs):
        super().__init__()
        self.norm = nn.LayerNorm(width)
        self.temporal = nn.Conv1d(width,width,T,groups=width)
        self.ff = nn.Sequential(nn.Linear(width,hidden),nn.GELU(),nn.Linear(hidden,width))
        self.drive = nn.Linear(width,outputs)

    def forward(self,x):
        x = self.norm(x)
        temporal = self.temporal(F.pad(x.transpose(1,2),(T-1,0))).transpose(1,2)
        return self.drive(x + temporal + self.ff(x))


class Hepta(nn.Module):
    def __init__(self, table):
        super().__init__()
        self.sender = Sender(32,64,8)
        self.mix = nn.Linear(32,32)
        # Word index t=0 is least significant. Use four terminal physical quotes.
        self.register_buffer("table",table.reshape(8,8,4).permute(1,0,2).reshape(8,32))

    def forward(self,x):
        q = (torch.log1p(GAIN * self.sender(x).tanh())-LO)/SPAN
        windows = F.pad(q.transpose(1,2),(5,0),value=-LO/SPAN).unfold(-1,6,1)
        first = bern(windows[...,:3])
        last = bern(windows[...,3:])
        physical = ((first @ self.table).unflatten(-1,(8,4))*last.unsqueeze(-1)).sum(-2)
        return self.mix(physical.transpose(1,2).flatten(2))


class LIF(nn.Module):
    def __init__(self):
        super().__init__()
        self.sender = Sender(32,52,32)
        self.mix = nn.Linear(32,32)
        self.leak = nn.Parameter(torch.full((32,),math.log(4.)))

    def forward(self,x):
        drive = self.sender(x)
        v = torch.zeros_like(drive[:,0])
        leak = self.leak.sigmoid()
        out = []
        for inp in drive.unbind(1):
            v = leak*v+inp
            smooth = (4*(v-.5)).sigmoid()
            z = smooth+((v>=.5).to(v.dtype)-smooth).detach()
            v = v - .5*z
            out.append(z)
        return self.mix(torch.stack(out,1))


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.ln1 = nn.LayerNorm(24)
        self.ln2 = nn.LayerNorm(24)
        self.qkv = nn.Linear(24,72)
        self.out = nn.Linear(24,24)
        self.ff = nn.Sequential(nn.Linear(24,96),nn.GELU(),nn.Linear(96,24))

    def forward(self,x):
        b,t,d = x.shape
        q,k,v = self.qkv(self.ln1(x)).view(b,t,3,4,6).permute(2,0,3,1,4).unbind(0)
        y = F.scaled_dot_product_attention(q,k,v,is_causal=True)
        h = x + self.out(y.transpose(1,2).contiguous().view(b,t,d))
        return h + self.ff(self.ln2(h))


class Model(nn.Module):
    def __init__(self,arm,table,vocab):
        super().__init__()
        d = 24 if arm=="transformer" else 32
        self.embed = nn.Embedding(vocab,d)
        self.pos = nn.Parameter(torch.zeros(T,d))
        make = (lambda: Hepta(table)) if arm in ("hepta","direct") else (Attention if arm=="transformer" else LIF)
        self.blocks = nn.Sequential(make(),make())
        self.norm = nn.LayerNorm(d)
        self.head = nn.Linear(d,vocab)

    def features(self,x):
        return self.norm(self.blocks(self.embed(x)+self.pos[:x.shape[1]]))

    def forward(self,x):
        return self.head(self.features(x))


def sync(device):
    if device.type=="cuda": torch.cuda.synchronize(device)


def stream_ids(total, b, seed):
    gen = torch.Generator().manual_seed(93871+seed)
    while True:
        perm = torch.randperm(total,generator=gen)
        yield from perm[:len(perm)//b*b].reshape(-1,b)


def torch_copy(model):
    return {key:value.detach().clone() for key,value in model.state_dict().items()}


def metrics(losses, correct):
    n = losses.numel()
    nll = losses.double().mean().item()
    return {"n":n,"nll":nll,"bpc":nll/math.log(2),"ppl":math.exp(nll),"acc":correct.double().mean().item(),
            "chunk_nll":losses.double().mean(1).tolist()}


def head_ridge(G,R):
    penalty = torch.eye(len(G),device=G.device,dtype=G.dtype)*(.001*G[-1,-1])
    penalty[-1,-1] = 0.
    return torch.linalg.solve(G+penalty,R)


def direct_logits(h,H):
    feat = torch.cat((h,torch.ones_like(h[...,:1])),-1).double()
    return (feat@H).clamp_min(1e-4).log()


@torch.no_grad()
def evaluate(model,rows,device,head=None):
    losses,correct = [],[]
    for r in rows.split(64):
        r=r.to(device=device,dtype=torch.long)
        logits=model(r[:,:-1]) if head is None else direct_logits(model.features(r[:,:-1]),head)
        loss=F.cross_entropy(logits.flatten(0,1),r[:,1:].reshape(-1),reduction="none").reshape(-1,T)
        losses.append(loss.cpu())
        correct.append((logits.argmax(-1)==r[:,1:]).cpu())
    return metrics(torch.cat(losses),torch.cat(correct))


@torch.no_grad()
def causal(model,rows,device,V,head=None):
    x=rows[:3,:-1].to(device=device,dtype=torch.long)
    dist=lambda x: ((model(x) if head is None else direct_logits(model.features(x),head)).log_softmax(-1))
    a=dist(x)
    errors=[]
    for cut in (1,7,16,31):
        z=x.clone()
        z[:,cut:] = (z[:,cut:]+17)%V
        errors.append(float((a[:,:cut]-dist(z)[:,:cut]).abs().max()))
    assert max(errors)<1e-4
    return errors


def run_arm(raw,table,arm,seed,device,panel):
    boot=time.perf_counter()
    parts,source=split(raw)
    V=len(source["vocab"])
    rows,validation,test=parts
    if panel:
        def sample(data):
            return data[torch.linspace(0,len(data)-1,128).round().long()]
        validation,test=sample(validation),sample(test)
    b,seconds=(16,8.) if panel else (32,30.)
    fixes=48 if panel else len(rows)//b
    torch.manual_seed(seed)
    if device.type=="cuda":torch.cuda.manual_seed_all(seed)
    model=Model(arm,table,V).to(device)
    initial={n:p.detach().clone() for n,p in model.named_parameters()}
    count=sum(p.numel() for p in model.parameters())
    direct=arm=="direct"
    if direct:
        model.requires_grad_(False)
        G=torch.zeros(33,33,dtype=torch.float64,device=device)
        R=torch.zeros(33,V,dtype=torch.float64,device=device)
    else:
        opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    if device.type=="cuda": torch.cuda.reset_peak_memory_stats(device)
    sync(device)
    init_seconds=time.perf_counter()-boot
    t0=time.perf_counter()
    marks={}
    step=0
    previous_elapsed=0.
    previous_state=None
    def save():
        return (G.clone(),R.clone()) if direct else torch_copy(model)
    for idx in stream_ids(len(rows),b,seed):
        block=rows[idx].to(device=device,dtype=torch.long)
        X,Y=block[:,:-1],block[:,1:]
        if direct:
            with torch.no_grad():
                h=model.features(X).flatten(0,1).double()
                h=torch.cat((h,torch.ones_like(h[:,:1])),-1)
                G.addmm_(h.T,h)
                R.T.index_add_(0,Y.reshape(-1),h)
                # Every finished direct update deploys a solved head; count it in fit time.
                direct_head=head_ridge(G,R)
        else:
            opt.zero_grad(set_to_none=True)
            z=model(X)
            loss=F.cross_entropy(z.reshape(-1,V),Y.reshape(-1))
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
        sync(device)
        elapsed=time.perf_counter()-t0
        step+=1
        if step==fixes: marks["tokens"]=(save(),step,elapsed)
        if elapsed<=seconds:
            previous_state=save()
            previous_elapsed=elapsed
        elif "wall" not in marks:
            if previous_state is None:
                raise RuntimeError("No update fit inside the prespecified wall budget")
            marks["wall"]=(previous_state,step-1,previous_elapsed)
            previous_state=None
        if len(marks)==2: break
    end_fit=time.perf_counter()-t0
    results={}
    eval_started=time.perf_counter()
    for key,(state,n,elapsed) in marks.items():
        head=None
        if direct:head=head_ridge(*state)
        else:model.load_state_dict(state)
        model.eval()
        delta=lambda prefix: math.sqrt(sum(float((p.detach()-initial[name]).double().square().sum()) for name,p in model.named_parameters() if name.startswith(prefix)))
        results[key]={"sender_or_block_displacement":delta("blocks."),"gradient_head_displacement":delta("head."),
                      "direct_head_frobenius":float(head.norm()) if direct else None,
                      "updates":n,"train_tokens":n*b*T,"fit_seconds":elapsed,
                      "causal_suffix_max_errors":causal(model,validation,device,V,head),
                      "validation":evaluate(model,validation,device,head),
                      "test":evaluate(model,test,device,head)}
    sync(device)
    return {"arm":arm,"seed":seed,"parameters":count,"gradient_parameters":0 if direct else count,
            "direct_written_coefficients":33*V if direct else 0,
            "device":str(device),"torch":torch.__version__,"hardware":torch.cuda.get_device_name(device) if device.type=="cuda" else platform.processor(),
            "cuda_version":torch.version.cuda,"peak_allocated_bytes":torch.cuda.max_memory_allocated(device) if device.type=="cuda" else None,
            "init_seconds":init_seconds,"total_fit_seconds":end_fit,"total_eval_seconds":time.perf_counter()-eval_started,
            "runtime_seconds":time.perf_counter()-boot,"source":source,"budgets":results}


def table_tensor(rows):
    return torch.tensor([row[-4:] for row in rows],dtype=torch.float32)


def command():
    ap=argparse.ArgumentParser()
    ap.add_argument("corpus",type=Path)
    ap.add_argument("table",type=Path)
    ap.add_argument("arm",choices=("hepta","lif","transformer","direct"))
    ap.add_argument("seed",type=int)
    ap.add_argument("out",type=Path)
    ap.add_argument("--device",default="cpu")
    ap.add_argument("--panel",action="store_true")
    a=ap.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    device=torch.device(a.device)
    if device.type=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is required by this language-model panel")
    raw=a.corpus.read_bytes()
    table=table_tensor(json.loads(a.table.read_text()))
    out=run_arm(raw,table,a.arm,a.seed,device,a.panel)
    a.out.write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    command()
