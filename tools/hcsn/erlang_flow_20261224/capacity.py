"""Time shared label projections at different widths. Selection uses only validation."""
import json
import numpy as np
import torch
from torch.nn import functional as F
from data import tensors
from gpu import image_data
from spatial import local_channels
from study import recurrent, ridge, stamp


@torch.no_grad()
def grow(parts, mode, harmonics, scales):
    (x, labels),(xv, yv),(xt, yt) = parts
    device = x.device
    start = stamp(device)
    classes = F.one_hot(labels,10).to(x)
    t = (torch.arange(8,device=device,dtype=x.dtype)+.5)*(torch.pi/8)
    h = torch.arange(harmonics,device=device,dtype=x.dtype)
    basis = torch.cos(t[:,None]*h[None,:])
    y = (basis[:,None,:,None]*(classes-classes.mean(0))[None,:,None,:]).flatten(0,1).flatten(1)
    u = x.transpose(0,1).flatten(0,1)
    w,b = ridge(u,y,.04)
    norm = (u@w).std(0,unbiased=False).clamp_min(1e-5)
    w,b = w/norm,b/norm

    def features(inp):
        z = inp.transpose(0,1)@w+b
        def apply(z):
            if mode=="static":
                return torch.cat([recurrent(zi[None],"dual") for zi in z.unbind()])
            if mode=="linear":
                return z
            return recurrent(z,mode)
        return torch.cat([apply(s*z).transpose(0,1).flatten(1) for s in scales],1)

    train = features(x)
    mean = train.mean(0)
    sd = train.std(0,unbiased=False).clamp_min(.05)
    train = (train-mean)/sd
    valid = (features(xv)-mean)/sd
    bias = classes.mean(0)
    gram = train.T@train/len(x)
    rhs = train.T@(classes-bias)/len(x)
    best = None
    for penalty in (.001,.01,.1,1.):
        gram2 = gram.clone()
        gram2.diagonal().add_(penalty)
        weight = torch.linalg.solve(gram2,rhs)
        scores = valid@weight+bias
        rank = (float((scores.argmax(1)==yv).double().mean()),
                -float((scores-F.one_hot(yv,10)).square().mean()))
        if best is None or rank>best[0]:
            best = (rank,penalty,weight)
    sec = stamp(device)-start
    _,penalty,weight = best
    pred = features(xt)@(weight/sd[:,None])+bias-(mean/sd)@weight
    return dict(mode=mode, harmonics=harmonics, scales=list(scales), penalty=penalty,
                parameters=w.numel()+b.numel()+weight.numel()+bias.numel(),
                seconds=sec, valid=best[0][0],accuracy=float((pred.argmax(1)==yt).double().mean()))


def capacity():
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    raw, y, order = image_data(raw_data=True)
    x = torch.cat([local_channels(batch) for batch in raw.split(2000)])
    parts = tensors(x.numpy(),y,[order[:55000],order[55000:],np.arange(60000,70000)])
    parts = [(x.cuda(),k.cuda()) for x,k in parts]
    sizes = [(3,(.4,)),(8,(.4,)),(8,(.18,.55,1.3))]
    arms = [(mode,h,s) for h,s in sizes for mode in ("dual","tanh","lif","static","no_put","no_reset")]
    arms.append(("linear",8,(.4,)))
    rows = []
    for mode,h,s in arms[:6]:
        grow([(a[:600],b[:600]) for a,b in parts],mode,h,s)
    for k in range(3):
        for i in np.random.default_rng(716+k).permutation(len(arms)):
            row = grow(parts,*arms[i])
            row.update(repeat=k)
            rows.append(row)
            print(k,i,row["mode"],row["accuracy"],round(row["seconds"],4),flush=True)
    with open("gpu.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(),torch=torch.__version__,rows=rows),f,
                  separators=(",",":"),allow_nan=False)


if __name__ == "__main__":
    capacity()
