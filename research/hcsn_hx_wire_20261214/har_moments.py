"""Post hoc matched moment heads on the official HAR participant split."""
import json
from pathlib import Path
import traceback

import torch
import torch.nn.functional as F
import numpy as np
import har
import torch_compare as tc
import cuda_hx as hx
import flow


def pool(x):
    return torch.cat([x.mean(1),x.std(1,unbiased=False),x.diff(dim=1).abs().mean(1)],1)


def features(name,p,x,table,pos):
    if name in ("hx","leak"):
        return hx.Boundary.apply(x@p["win"]+p["b"],p["w"],table)
    # Forward before the readout is the same as torch_compare.predict.
    x = x@p["input"]+p["offset"]+pos
    n,t,d = x.shape
    heads = 4 if name=="wide" else 1
    q,k,v = [u.reshape(n,t,heads,-1).transpose(1,2)
             for u in (F.layer_norm(x,(d,))@p["qkv"]).chunk(3,-1)]
    a = F.scaled_dot_product_attention(q,k,v).transpose(1,2).reshape(n,t,-1)
    y = x+a@p["proj"]
    h = F.gelu(F.layer_norm(y,(d,))@p["ff1"],approximate="tanh")
    return F.layer_norm(y+h@p["ff2"],(d,))


def fit(name,seed,x,y,group,table,pos,warm=False):
    rng = np.random.default_rng(seed)
    clock = tc.begin()
    p = (flow.init("hx",6,16,6,rng) if name in ("hx","leak")
         else tc.baselines.init(name,6,16,6,rng))
    p["out"] = np.random.default_rng(seed+342).normal(0,48**-.5,(48,6))
    p = tc.tensor_map(p,"cuda",x.dtype)
    opt = torch.optim.Adam(list(p.values()),lr=.005)
    def forward(q):
        return pool(features(name,p,q,table,pos))@p["out"]+p["bias"]
    rng = np.random.default_rng(seed+1000)
    for epoch in range(15):
        order = torch.tensor(rng.permutation(7352),device="cuda")
        for ix in order.split(256):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(forward(x[ix]),y[ix])
            loss.backward()
            opt.step()
            if warm: return
    with torch.no_grad():
        t = torch.cat([forward(q) for q in x[7352:].split(256)])
        if not torch.isfinite(t).all().item(): raise ValueError("nonfinite output")
        timing = tc.stop(*clock)
        return [name,seed,sum(v.numel() for v in p.values()),round(timing["seconds"],6),
                timing["peak_extra_bytes"],*har.report(t,y,group)]


def channels(x,y):
    # Per-class raw second moment and first difference second moment contrasts.
    factors = F.one_hot(y,6).double()
    factors = factors/factors.sum(0)
    M = torch.zeros((6,6),device=x.device,dtype=torch.float64)
    for u in (x,x.diff(dim=1)):
        cov = (u.transpose(1,2)@u/u.shape[1]).double()
        contrast = (factors.T@cov.flatten(1)).reshape(6,6,6)-cov.mean(0)
        contrast = contrast/(cov.mean(0).norm()+1e-10)
        M += (contrast.transpose(1,2)@contrast).sum(0)
    extra = torch.linalg.eigh(M).eigenvectors[:,-2:]
    proj = torch.cat([torch.eye(6,device=x.device),extra.float()],1)
    return torch.stack([proj,-proj],2).flatten(1)


def reservoir(name,x,y,table):
    # Eight groups of two units. A common amplitude within each group.
    if name.startswith("axis"):
        proj = torch.eye(6,device=x.device)[:,[0,1,2,3,4,5,0,3]]
        u = torch.stack([proj,-proj],2).flatten(1)
    else:
        u = channels(x,y)
    w = torch.diag(torch.tensor([.16,.16]*8,device=x.device))
    target = F.one_hot(y,6).double()
    target = target-target.mean(0)
    trial, rates = [],[]
    levels = [.0625,.125,.25,.5,1.,2.,4.]
    pre = x@u
    for level in levels:
        m = hx.Boundary.apply(pre*level,w,table)
        margin = .32+(m-.35*F.pad(m[:,:-1],(0,0,1,0)))/2.6
        rates.append((margin.reshape(len(x),128,8,2).amin((1,3))<=0).float().mean(0))
        z = pool(m).double()
        z = (z-z.mean(0))/(z.std(0,unbiased=False)+1e-6)
        z = z.view(len(x),3,8,2).transpose(1,2).reshape(len(x),8,6).transpose(0,1)
        c = z.transpose(1,2)@target
        gram = z.transpose(1,2)@z+7.352*torch.eye(6,device=x.device,dtype=z.dtype)
        trial.append((c*torch.linalg.solve(gram,c)).sum((1,2)))
    rates = torch.stack(rates)
    raw = torch.stack(trial)
    valid = (rates>=.05)&(rates<=.95)
    score = torch.where(valid.any(0),raw.masked_fill(~valid,-torch.inf),raw)
    which = score.argmax(0)
    selected = rates.gather(0,which[None]).squeeze(0)
    gain = torch.tensor(levels,device=x.device)[which]
    return u*gain.repeat_interleave(2),w,which,selected


def solve(name,seed,x,y,group,table):
    clock = tc.begin()
    u,w,selection,rate = reservoir(name,x[:7352],y[:7352],table)
    parts,counts = [],[]
    for ix,q in enumerate((x[:7352],x[7352:])):
        m = hx.Boundary.apply(q@u,w,table)
        parts.append(pool(m).double())
        if ix:
            margin = .32+(m-.35*F.pad(m[:,:-1],(0,0,1,0)))/2.6
            counts = ((margin<=0)&(F.pad(margin[:,:-1],(0,0,1,0),value=.32)>0)).sum()
    mu,sd = parts[0].mean(0),parts[0].std(0,unbiased=False)+1e-6
    f,g = [F.pad((q-mu)/sd,(0,1),value=1.) for q in parts]
    a = torch.linalg.solve(f.T@f+7.352*torch.eye(f.shape[1],device=x.device,dtype=f.dtype),
                           f.T@F.one_hot(y[:7352],6).double())
    logits = g@a
    if not torch.isfinite(logits).all().item(): raise ValueError("nonfinite")
    timing = tc.stop(*clock)
    return [name,seed,662,round(timing["seconds"],6),timing["peak_extra_bytes"],
            *har.report(logits,y,group),selection.tolist(),(rate*7352).round().int().tolist(),counts.item()]


def main():
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(422)
    x,y,g = har.load()
    c = torch.tensor(np.stack([flow._CALL.c.T,flow._PANIC.c.T],axis=2),device="cuda").float()
    leak = torch.zeros_like(c)
    leak[:,3,0],leak[:,3,1] = flow.C0,flow.P0
    pos = torch.tensor(tc.baselines._positions(128,16),device="cuda").float()
    out = dict(device=torch.cuda.get_device_name(),version=str(torch.__version__),
               group_sizes=[int((g==j).sum()) for j in sorted(set(g))],
               fields="model seed weights seconds extra_bytes hits CE per_person_hits [gain_indices train_pair_hits test_downs]",
               trained=[],ridge=[])
    models = ["hx","leak","wide","transformer","axis","axis_leak","program","program_leak","raw","fixed","fixed_leak"]
    for seed in (7,13,41,97):
        for name in np.random.default_rng(seed).permutation(models).tolist():
            table = leak if "leak" in name else c
            if name in models[:4]:
                line = fit(name,seed,x,y,g,table,pos,seed==7)
                if seed!=7: out["trained"].append(line)
            else:
                with torch.no_grad():
                    method = har.solve if name in models[-3:] else solve
                    line = method(name,seed,x,y,g,table)
                    if seed!=7: out["ridge"].append(line)
    return out


if __name__=="__main__":
    try:
        result = json.dumps(main(),allow_nan=False,separators=(",",":"))
    except Exception:
        result = json.dumps({"failure":traceback.format_exc()[-2200:]})
    Path("result.json").write_text(result)
