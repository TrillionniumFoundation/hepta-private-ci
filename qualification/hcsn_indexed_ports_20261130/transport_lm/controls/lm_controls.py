"""Preregistered equal-size attention, hard LIF and analog-residual LIF controls."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

LENGTH=16
BATCH=32
SEEDS=(1801,1807,1811)
STOPS=(64,192,384)
PANEL_SHA="1f3558f6c932f33fab84016e6ddfbcc50380f04196445464d77550462024ee3b"
ARMS=("attention20","hard_lif","residual_lif")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sync(device):
    if device.type=="cuda": torch.cuda.synchronize()


class Attention20(nn.Module):
    def __init__(self):
        super().__init__()
        d=20
        self.emb=nn.Embedding(256,d)
        self.pos=nn.Parameter(torch.randn(LENGTH,d)*.02)
        self.layers=nn.ModuleList(nn.TransformerEncoderLayer(d,4,58,dropout=0.,
            batch_first=True,activation="gelu",norm_first=True) for _ in range(2))
        self.register_buffer("causal",torch.ones(LENGTH,LENGTH,dtype=torch.bool).triu(1))
        self.norm=nn.LayerNorm(d)
        self.out=nn.Linear(d,256)

    def forward(self,ids,trace=False):
        n=ids.shape[1]
        x=self.emb(ids)+self.pos[:n]
        aux=[]
        for layer in self.layers:
            x=layer(x,src_mask=self.causal[:n,:n],is_causal=True)
            if trace: aux.append((x,None))
        logits=self.out(self.norm(x))
        return (logits,aux) if trace else logits


class LIFLayer(nn.Module):
    def __init__(self,residual):
        super().__init__()
        d=32
        self.drive=nn.Linear(d,d)
        self.norm=nn.LayerNorm(d)
        self.leak_logit=nn.Parameter(torch.full((d,),math.log(.8/.2)))
        self.threshold_raw=nn.Parameter(torch.full((d,),math.log(math.expm1(.5))))
        self.gain_raw=nn.Parameter(torch.full((d,),math.log(math.expm1(1.))))
        self.bias=nn.Parameter(torch.zeros(d))
        self.residual=residual

    def forward(self,x,trace):
        amt=self.drive(self.norm(x))*F.softplus(self.gain_raw)+self.bias
        decay=torch.sigmoid(self.leak_logit)
        threshold=F.softplus(self.threshold_raw)
        membrane=amt.new_zeros((amt.shape[0],amt.shape[2]))
        sequence=[];events=[]
        for current in amt.unbind(1):
            pre=decay*membrane+current
            gap=pre-threshold
            hard=(gap>=0).to(pre.dtype)
            surrogate=gap/(1+gap.abs())
            spike=hard+(surrogate-surrogate.detach())
            membrane=pre-threshold*spike
            value=spike+.25*torch.tanh(membrane/threshold) if self.residual else spike
            sequence.append(value)
            if trace: events.append(spike)
        return torch.stack(sequence,1),torch.stack(events,1) if trace else None


class LIFLM(nn.Module):
    def __init__(self,residual):
        super().__init__()
        self.emb=nn.Embedding(256,32)
        self.layers=nn.ModuleList(LIFLayer(residual) for _ in range(2))
        self.norm=nn.LayerNorm(32);self.out=nn.Linear(32,256)

    def forward(self,ids,trace=False):
        x=self.emb(ids);aux=[]
        for layer in self.layers:
            x,spike=layer(x,trace)
            if trace:aux.append((x,spike))
        logits=self.out(self.norm(x))
        return (logits,aux) if trace else logits


def build(kind):
    return Attention20() if kind=="attention20" else LIFLM(kind=="residual_lif")


def metrics(values,event):
    d=values.shape[-1]
    values=values.double().reshape(-1,d)
    mean=values.mean(0)
    centered=values-mean
    cov=centered.T@centered/len(values)
    eig=torch.linalg.eigvalsh(cov).clamp_min(0)
    variance=eig.sum()
    weights=eig[ eig>0 ]/variance if variance>0 else eig[:0]
    eff=float(torch.exp(-(weights*weights.log()).sum())) if len(weights) else 0.
    out=dict(mean_coordinate_std=float(cov.diagonal().clamp_min(0).sqrt().mean()),
             near_constant_coordinates=int((cov.diagonal()<1e-12).sum()),effective_rank=eff,
             all_token_vectors_identical=bool((centered.abs()<1e-10).all()),
             width=d,n_observations=len(values))
    if event is not None:
        binary=event.double().reshape(-1,d)
        assert ((binary==0)|(binary==1)).all()
        into=binary.mean(0);active=(into>0)&(into<1);v=into[active]
        ent=-(v*v.log2()+(1-v)*(1-v).log2()).sum()/d
        out.update(firing_rate=float(into.mean()),silent_coordinates=int((into==0).sum()),
                   always_on_coordinates=int((into==1).sum()),mean_marginal_entropy_bits=float(ent),
                   min_firing_rate=float(into.min()),max_firing_rate=float(into.max()),
                   binary_forward=True,transmitted_values_binary=bool(((values==0)|(values==1)).all()))
    return out


def diagnostics(model,rows):
    model.eval();v=[[],[]];s=[[],[]]
    with torch.no_grad():
        for block in rows.split(32):
            _,aux=model(block[:,:-1],True)
            for i,(x,spikes) in enumerate(aux):
                v[i].append(x.cpu())
                if spikes is not None:s[i].append(spikes.cpu())
    return [metrics(torch.cat(a),torch.cat(b) if b else None) for a,b in zip(v,s)]


def run(args):
    sys.path.insert(0,str(args.source.resolve()))
    import model as original
    data=(args.source/"panels.npz").read_bytes()
    assert sha(data)==PANEL_SHA
    panels=dict(np.load(io.BytesIO(data)))
    device=torch.device(args.device)
    if device.type=="cuda": assert torch.cuda.is_available()
    torch.set_num_threads(1)
    rows={k:torch.as_tensor(v.astype(np.int64),device=device) for k,v in panels.items()}
    args.out.mkdir(parents=True,exist_ok=True)
    weights_dir=args.out/"weights";weights_dir.mkdir(exist_ok=True)
    out=dict(panel_sha256=sha(data),device=str(device),torch=str(torch.__version__),
             gpu=torch.cuda.get_device_name(0) if device.type=="cuda" else None, arms={})
    for seed in SEEDS:
        ids=np.random.default_rng(seed).integers(0,len(rows["train"]),size=(384,BATCH))
        idx=torch.tensor(ids,device=device)
        for arm in ARMS:
            init=time.perf_counter()
            torch.manual_seed(seed);model=build(arm).to(device)
            n=sum(p.numel() for p in model.parameters())
            assert n==(19172 if arm=="attention20" else 19200),n
            optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01)
            sync(device);init=time.perf_counter()-init
            with torch.no_grad():
                model.eval();a=rows["validation"][:8,:-1].clone();b=a.clone();b[:,8:]=(b[:,8:]+1)%256
                causality=float((model(a)[:,:8]-model(b)[:,:8]).abs().max())
                assert causality<1.e-5
            start=time.perf_counter()
            diag={"0":diagnostics(model,rows["validation"])}
            sync(device);diag_seconds=time.perf_counter()-start
            fit=0.;checks=[]
            for step in range(1,385):
                start=time.perf_counter()
                model.train();optimizer.zero_grad(set_to_none=True)
                batch=rows["train"][idx[step-1]]
                loss=F.cross_entropy(model(batch[:,:-1]).transpose(1,2),batch[:,1:])
                loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();sync(device)
                fit+=time.perf_counter()-start
                if step in STOPS:
                    start=time.perf_counter();check=original.score(model,rows["validation"]);sync(device)
                    checks.append(dict(step=step,validation_bpb=check["bpb"],fit_seconds=fit,validation_seconds=time.perf_counter()-start))
                    start=time.perf_counter();diag[str(step)]=diagnostics(model,rows["validation"]);sync(device)
                    diag_seconds+=time.perf_counter()-start
            start=time.perf_counter();blob=original.encode_state(model)
            clone=build(arm).to(device);clone.load_state_dict(torch.load(io.BytesIO(blob),map_location=device,weights_only=True))
            sync(device);reload_seconds=time.perf_counter()-start
            start=time.perf_counter();clone.eval();model.eval()
            with torch.no_grad():
                a=rows["test"][:8,:-1];difference=float((clone(a)-model(a)).abs().max())
                assert difference<1.e-5
            result=original.score(clone,rows["test"]);sync(device);test_seconds=time.perf_counter()-start
            path=weights_dir/f"{arm}-{seed}.pt";path.write_bytes(blob);assert sha(path.read_bytes())==sha(blob)
            key=f"{arm}-{seed}"
            out["arms"][key]=dict(seed=seed,arm=arm,parameters=n,steps=384,train_index_sha256=sha(ids.astype("<i8").tobytes()),
               exposures=384*BATCH*LENGTH,face="hard 0/1" if arm=="hard_lif" else ("spike plus bounded membrane" if arm=="residual_lif" else "continuous"),
               init_seconds=init,fit_seconds=fit,checks=checks,validation_diagnostics=diag,diagnostic_seconds=diag_seconds,
               max_causality_error=causality,max_reload_difference=difference,reload_seconds=reload_seconds,test_seconds=test_seconds,
               weights_sha256=sha(blob),test=result)
            tmp=args.out/"result.json.tmp";tmp.write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n");tmp.replace(args.out/"result.json")
            print(arm,seed,n,result["bpb"],fit,flush=True)
    with zipfile.ZipFile(args.out/"weights.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(weights_dir.glob("*.pt")):z.write(path,path.name)
    out["weights_zip_sha256"]=sha((args.out/"weights.zip").read_bytes())
    (args.out/"result.json").write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--device",choices=["cpu","cuda"],required=True)
    run(ap.parse_args())
