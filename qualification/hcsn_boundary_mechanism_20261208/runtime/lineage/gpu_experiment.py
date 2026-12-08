"""Kaggle payload; build.py appends a zlib/base64 public-input fixture and main()."""
import base64
import hashlib
import io
import json
import time
import zlib
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from math import exp,expm1

def sync(device):
    if device=="cuda":
        torch.cuda.synchronize()

class Net(nn.Module):
    def __init__(self,name,table):
        super().__init__()
        self.name=name
        self.register_buffer("table",table)
        self.embed=nn.Linear(2,24)
        self.gain=nn.Parameter(torch.ones(2,24))
        self.head=nn.Linear(48,10)

    def encode(self,a):
        x=self.embed(a).sigmoid()
        p=x*(self.table.shape[0]-1)
        i=p.long().clamp(max=self.table.shape[0]-2)
        eq,loss=self.table[i].lerp(self.table[i+1],(p-i).unsqueeze(-1)).unbind(-1)
        drive=.15+1.7*torch.sigmoid(F.softplus(self.gain[1])*loss-F.softplus(self.gain[0])*eq)
        v=torch.zeros_like(x[:,0])
        z=torch.zeros_like(v)
        total=torch.zeros_like(v)
        for d in drive.unbind(1):
            free=d+(v-d)*exp(-.2)
            hit=free>=.5
            dh=torch.where(hit,d,torch.ones_like(d))
            vh=torch.where(hit,v,torch.zeros_like(v))
            residual=.2-torch.log((dh-vh)/(dh-.5))
            v=torch.where(hit,-dh*torch.expm1(-residual),free)
            z=z*exp(-.2)+torch.where(hit,torch.exp(-residual),torch.zeros_like(z))
            output=z
            if self.name!="jump":
                phase=(2*v).clamp(0.,1.)
                shape=torch.exp(4-1/(phase*(1-phase)).clamp(min=1e-7))
                output=z+phase+.2*shape
            total=total+output
        return torch.cat([total/len(drive[0]),output],1)

    def forward(self,x):
        return self.head(self.encode(x))


def fit(name,table,data,seed,device):
    sync(device)
    start=time.perf_counter()
    torch.manual_seed(seed)
    model=Net(name,table).to(device)
    x,y,xt,yt=data
    def score(a,b):
        with torch.no_grad():
            logits=torch.cat([model(v) for v in a.split(512)])
            return int((logits.argmax(1)==b).sum().item()),float(F.cross_entropy(logits,b).item())
    initial=score(xt,yt)
    sync(device)
    frozen_start=time.perf_counter()
    with torch.no_grad():
        features=torch.cat([model.encode(v) for v in x.split(512)]).double()
        ymat=F.one_hot(y,10).double()
        m,sd=features.mean(0),features.std(0,unbiased=False).clamp(min=1e-5)
        a=(features-m)/sd
        w=torch.linalg.solve(a.T@a+torch.eye(a.shape[1],device=device,dtype=a.dtype),a.T@(ymat-ymat.mean(0)))
        w=w/sd[:,None]
        model.head.weight.copy_(5*w.T)
        model.head.bias.copy_(5*(ymat.mean(0)-m@w))
    sync(device)
    init_time=time.perf_counter()-frozen_start
    direct=score(xt,yt)
    opt=torch.optim.Adam(model.parameters(),lr=.003)
    rng=np.random.default_rng(seed)
    sync(device)
    start_fit=time.perf_counter()
    if device=="cuda":
        begin,end=torch.cuda.Event(enable_timing=True),torch.cuda.Event(enable_timing=True)
        begin.record()
    for k in range(64):
        idx=torch.as_tensor(rng.integers(len(x),size=192),device=device)
        opt.zero_grad(set_to_none=True)
        loss=F.cross_entropy(model(x[idx]),y[idx])
        loss.backward()
        opt.step()
    if device=="cuda":
        end.record()
    sync(device)
    elapsed=time.perf_counter()-start_fit
    gpu_ms=begin.elapsed_time(end) if device=="cuda" else None
    final=score(xt,yt)
    with torch.no_grad():
        replay=model(xt[:25]).cpu().tolist()
    state={k:v.detach().cpu().tolist() for k,v in model.named_parameters()}
    return dict(name=name,initial=initial,direct=direct,full=final,readout_fit=init_time,
                adam_fit=elapsed,adam_cuda_ms=gpu_ms,whole_seconds=time.perf_counter()-start,
                state=state,replay25=replay)


def main(payload,device="cuda"):
    if device=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("Requested GPU absent")
    torch.set_num_threads(1)
    start=time.perf_counter()
    raw=zlib.decompress(base64.b64decode(payload))
    f=np.load(io.BytesIO(raw))
    arrays=[torch.as_tensor(f[k],device=device) for k in ("x","y","xt","yt")]
    x,y,xt,yt=arrays
    x=x.float().reshape(-1,8,2)
    xt=xt.float().reshape(-1,8,2)
    mean,sd=x.mean((0,1)),x.std((0,1),unbiased=False)
    data=((x-mean)/sd,y.long(),(xt-mean)/sd,yt.long())
    a=torch.arange(1024,device=device,dtype=torch.float32).reshape(32,32)
    check=float((a@a.T)[0,0].item())
    if check!=10416: raise RuntimeError("Device arithmetic")
    tables={k:torch.as_tensor(f[k],device=device) for k in ("native","generic")}
    sync(device)
    output=dict(fixture_sha=hashlib.sha256(raw).hexdigest(),test=len(yt),train=len(y),
                device=device,model=torch.cuda.get_device_name(0) if device=="cuda" else "CPU",
                torch=str(torch.__version__),device_check=check,setup_seconds=time.perf_counter()-start,rows=[])
    for name in ("jump","generic","phase"):
        output["rows"].append(fit(name,tables["generic" if name=="generic" else "native"],data,8529,device))
    Path("result.json").write_text(json.dumps(output,allow_nan=False,separators=(",",":")))
