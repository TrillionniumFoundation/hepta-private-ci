"""Colab comparison on public Digits and controlled sequence length probes."""
from pathlib import Path
from time import perf_counter
import json
import numpy as np
import torch
import torch.nn.functional as F
from sklearn.datasets import load_digits
import baselines
import flow
from torch_check import model, tensor_map


class Spike(torch.autograd.Function):
    @staticmethod
    def forward(ctx, v):
        ctx.save_for_backward(v)
        return (v>=1).to(v.dtype)

    @staticmethod
    def backward(ctx, g):
        v, = ctx.saved_tensors
        return g*(1-(v-1).abs()).relu()


def predict(kind, p, seq, coeff, pos):
    if kind=="hx":
        return model(p,seq,coeff)
    x = seq@p["input"]+p["offset"]
    if kind in ("lif","tanh"):
        a = v = torch.zeros_like(x[:,0])
        h = []
        for u in x.unbind(1):
            z = u+a@p["rec"]
            if kind=="lif":
                v = .75*v+z
                a = Spike.apply(v)
                v = v-a
            else:
                a = z.tanh()
            h.append(a)
        seq = torch.stack(h,dim=1)
    else:
        x = x+pos
        n,t,d = x.shape
        heads = 4 if kind=="wide" else 1
        q,k,v = [(v.reshape(n,t,heads,-1).transpose(1,2))
                  for v in (F.layer_norm(x,(d,))@p["qkv"]).chunk(3,-1)]
        att = F.scaled_dot_product_attention(q,k,v).transpose(1,2).reshape(n,t,-1)
        y = x+att@p["proj"]
        mid = F.gelu(F.layer_norm(y,(d,))@p["ff1"], approximate="tanh")
        seq = F.layer_norm(y+mid@p["ff2"],(d,))
    return torch.cat((seq.mean(1),seq[:,-1]),dim=1)@p["out"]+p["bias"]


def direct(x, labels):
    """Fixed raw-key Gaussian ridge. All tensors already resident."""
    a = x.flatten(1)
    f = a[:1078]
    scale = 2*f.var(0,unbiased=False).sum()
    k = torch.exp(-torch.cdist(a,f).square()/scale)
    L = torch.linalg.cholesky(k[:1078]+.05*torch.eye(1078,device=x.device))
    w = torch.cholesky_solve(F.one_hot(labels[:1078],10).to(x.dtype),L)
    return k[1078:]@w


def begin():
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    return perf_counter(),torch.cuda.memory_allocated()


def stop(start, mem):
    torch.cuda.synchronize()
    return dict(seconds=perf_counter()-start,peak_extra_bytes=torch.cuda.max_memory_allocated()-mem)


def fit(kind, seed, x, y, coeff, pos):
    rng = np.random.default_rng(1000+seed)
    start = begin()
    if kind=="raw_ridge":
        scores = direct(x,y)
        hits = int((scores[359:].argmax(1)==y[1437:]).sum().item())
        return dict(method=kind,seed=seed,hits=hits,**stop(*start))
    source = flow if kind=="hx" else baselines
    p = tensor_map(source.init(kind,8,16,10,np.random.default_rng(seed)),"cuda",torch.float32)
    opt = torch.optim.Adam(list(p.values()),lr=.005)
    best, chosen = np.inf,None
    for epoch in range(1,31):
        order = torch.tensor(rng.permutation(1078),device="cuda")
        for ix in order.split(48):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(predict(kind,p,x[ix],coeff,pos),y[ix])
            loss.backward()
            opt.step()
        with torch.no_grad():
            dv = predict(kind,p,x[1078:1437],coeff,pos)
            val = F.cross_entropy(dv,y[1078:1437]).item()
            if val<best:
                best, chosen = val,epoch
                selection = {k:v.detach().clone() for k,v in p.items()}
    with torch.no_grad():
        scores = predict(kind,selection,x[1437:],coeff,pos)
        hits = int((scores.argmax(1)==y[1437:]).sum().item())
    return dict(method=kind,seed=seed,hits=hits,chosen=chosen,val=best,**stop(*start))


def check(kind, data, coeff, pos):
    source = flow if kind=="hx" else baselines
    p = source.init(kind,8,16,10,np.random.default_rng(13))
    g = np.random.default_rng(60).normal(size=(8,10))/8
    y,_,grad,_ = source.run(kind,p,data,g)
    pt = tensor_map(p,"cuda",torch.float64)
    out = predict(kind,pt,torch.tensor(data,device="cuda"),coeff,pos)
    out.backward(torch.tensor(g,device="cuda"))
    e = max([float(np.abs(y-out.detach().cpu().numpy()).max())]+[
        float(np.abs(grad[k]-v.grad.cpu().numpy()).max()) for k,v in pt.items()])
    if e>1e-8:
        raise ValueError((kind,e))
    return e


def scale_test(kind,t,c):
    x = torch.randn((32,t,128),device="cuda")
    pos = torch.tensor(baselines._positions(t,128),device="cuda",dtype=x.dtype)
    source = flow if kind=="hx" else baselines
    p = tensor_map(source.init(kind,128,128,10,np.random.default_rng(77)),"cuda",x.dtype)
    def step():
        for v in p.values():
            v.grad = None
        loss = predict(kind,p,x,c,pos).square().mean()
        loss.backward()
        return loss
    step()
    trials = []
    for _ in range(3):
        tic = begin()
        z = step()
        trials.append(stop(*tic))
    if not torch.isfinite(z).item() or not all(torch.isfinite(v.grad).all().item() for v in p.values()):
        raise ValueError("nonfinite")
    return dict(method=kind,params=sum(v.numel() for v in p.values()),steps=t,trials=trials)


def main():
    if not torch.cuda.is_available():
        return dict(device="no_cuda")
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(47)
    task = load_digits()
    data = (task.images-task.images[:1078].mean((0,1)))/(task.images[:1078].std((0,1))+1e-6)
    x = torch.tensor(data,dtype=torch.float32,device="cuda")
    y = torch.tensor(task.target,dtype=torch.long,device="cuda")
    co = torch.tensor(np.stack([flow._CALL.c.T,flow._PANIC.c.T],axis=2),device="cuda")
    pos = torch.tensor(baselines._positions(8,16),device="cuda")
    methods = ("hx","lif","tanh","transformer","wide")
    results = dict(device=torch.cuda.get_device_name(),version=str(torch.__version__),
                   verify={k:check(k,data[:8],co,pos) for k in methods},runs=[],probe=[])
    c, q = co.float(),pos.float()
    direct(x,y)
    for kind in methods:
        src = flow if kind=="hx" else baselines
        p = tensor_map(src.init(kind,8,16,10,np.random.default_rng(21)),"cuda",torch.float32)
        opt = torch.optim.Adam(list(p.values()),lr=.005)
        F.cross_entropy(predict(kind,p,x[:48],c,q),y[:48]).backward()
        opt.step()
    for seed in (13,41,97):
        for k in np.random.default_rng(seed).permutation(methods+("raw_ridge",)):
            results["runs"].append(fit(str(k),seed,x,y,c,q))
    for t in (8,64,256):
        for k in ("hx","lif","tanh","transformer","wide"):
            results["probe"].append(scale_test(k,t,c))
    return results


if __name__ == "__main__":
    Path("result.json").write_text(json.dumps(main(),allow_nan=False,separators=(",",":")))
