"""Original wall-only graph, matched attention and binary/noisy paths for the scale experiment."""
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent));sys.path.insert(0,str(ROOT.parent/"direct"))
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from study import C,D,LAYERS,T,Model
from compiler import log_table,program
from lif_graph import LIFBlock
from data import advance_counts


class ResidualLIF(LIFBlock):
    def forward(self,x):
        return x+super().forward(x)


class LIFNet(Model):
    def __init__(self,residual):
        nn.Module.__init__(self)
        self.embed=nn.Embedding(256,D);self.pos=nn.Parameter(torch.zeros(T,D))
        block=ResidualLIF if residual else LIFBlock
        self.blocks=nn.Sequential(*[block() for _ in range(LAYERS)])
        self.norm=nn.LayerNorm(D);self.head=nn.Linear(D,256)


def model_for(arm,tables):
    if arm in ("lif","lif_residual"):return LIFNet(arm=="lif_residual")
    return Model("full" if arm=="hybrid" else arm,tables)


def written(tables,rows,stream,steps):
    tick=time.perf_counter();counts=np.zeros((256,256),dtype=np.int64)
    advance_counts(counts,rows,stream.ids[:steps]);assert int(counts.sum())==steps*32*T
    logp=log_table(counts);count_seconds=time.perf_counter()-tick
    t=time.perf_counter();model=program(logp,tables,"full");compile_seconds=time.perf_counter()-t
    return model,{"statistic_seconds":count_seconds,"compilation_seconds":compile_seconds,
                  "samples":steps*32*T,"nonzero_counts":int((counts>0).sum()),
                  "index_sha256":stream.digest(steps),"backward_steps":0},logp


def cast(device):
    return torch.autocast(device.type,dtype=torch.float16,enabled=device.type=="cuda")


def sync(device):
    if device.type=="cuda":torch.cuda.synchronize(device)


def update(net,opt,batch,device):
    opt.zero_grad(set_to_none=True)
    with cast(device):out=net(batch[:,:-1])
    ce=F.cross_entropy(out.float().flatten(0,1),batch[:,1:].reshape(-1))
    (64.*ce).backward()
    grads=[p.grad for p in net.parameters()]
    if any(g is None for g in grads):raise RuntimeError("Registered trainable parameter disconnected")
    torch._foreach_mul_(grads,1./64)
    grad_norm=nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
    opt.step()
    return ce.detach(),grad_norm.detach()


@torch.inference_mode()
def score(net,rows,device,activity=False,compact=False):
    net.eval();parts=[];totals=[];handles=[]
    if activity:
        for b in net.blocks:
            total=torch.zeros(896,device=device,dtype=torch.int64);totals.append(total)
            def observe(_,inputs,acc=total):
                spikes=inputs[0]
                if not bool(((spikes==0)|(spikes==1)).all()):raise ValueError("Nonbinary forward spike")
                acc.add_(spikes.sum(dim=(0,1),dtype=torch.int64))
            handles.append(b.receive.register_forward_pre_hook(observe))
    try:
        for block in rows.split(32):
            x=block.to(device).long()
            with cast(device):z=net(x[:,:-1])
            nll=F.cross_entropy(z.float().flatten(0,1),x[:,1:].reshape(-1),reduction="none").view(-1,T)
            parts.append(nll.double().mean(1).cpu()/np.log(2.))
    finally:
        for h in handles:h.remove()
    p=torch.cat(parts).numpy();assert np.isfinite(p).all()
    import hashlib
    ans={"bpb":float(p.mean()),"windows":len(p),"targets":len(p)*T,
         "array_sha256":hashlib.sha256(p.astype("<f8").tobytes()).hexdigest()}
    if compact:ans["consecutive_512_window_means"]=[float(p[i:i+512].mean()) for i in range(0,len(p),512)]
    else:ans["per_window_bpb"]=p.tolist()
    if activity:
        n=len(p)*T
        ans["binary_activity"]=[{"rate":float(t.sum())/(n*len(t)),"silent":int((t==0).sum()),"always":int((t==n).sum()),"varying":int(((t>0)&(t<n)).sum()),"units":len(t)} for t in totals]
    return ans


@torch.inference_mode()
def structural_checks(net,arm,rows,device):
    net.eval();x=rows[:2,:-1].to(device).long()
    z=net(x);prefix=[]
    for j in (1,7,14,20):
        alt=x.clone();alt[:,j:]=(alt[:,j:]+37)%256
        prefix.append(float((z[:,:j]-net(alt)[:,:j]).abs().max()))
    if max(prefix)>3e-5:raise ValueError("Causal prefix failed")
    cut=[]
    if arm in ("full","off","hybrid"):
        from unittest.mock import patch
        for b in net.blocks:
            def fixed(inp):
                return inp.new_zeros((inp.shape[0],inp.shape[1],C))
            with patch.object(b,"boundary",side_effect=fixed):
                cut.append(float((net(x)-net((x+43)%256)).abs().max()))
        if max(cut)!=0:raise ValueError("Wall bypass detected")
    return {"prefix_maximum_errors":prefix,"wall_input_displacement_after_each_boundary_clamp":cut}
