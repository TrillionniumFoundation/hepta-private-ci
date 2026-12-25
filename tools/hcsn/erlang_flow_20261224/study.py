"""Matched 8-step digit encoders. Rows from a sequence share all hidden weights."""
import argparse
import copy
import json
from time import perf_counter

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from cell import flow
from data import audio_bank, split

WIDTH = 30
STEPS = 8
MODES = ("dual", "no_call", "no_put", "no_reset", "tanh", "lif", "transformer")
METHODS = ("write", "bp", "hybrid", "head")


def recurrent(x, mode):
    # The three controls remove a channel or the unavailable population.
    if mode in MODES[:4]:
        return 6 * (flow(x)[0] - .375) if mode == "dual" else 6 * (flow(x, mode=mode)[0] - .375)
    h = torch.zeros_like(x[0])
    out = []
    for u in x.unbind(0):
        if mode == "tanh":
            h = torch.tanh(.45*h + u)
            out.append(h)
        elif mode == "lif":
            v = .75*h + u
            proxy = torch.sigmoid(5*(v-.5))
            fired = (v >= .5).to(x) + (proxy - proxy.detach())
            h = v - .5*fired
            out.append(fired)
        else:
            raise ValueError(mode)
    return torch.stack(out)


class Classifier(nn.Module):
    def __init__(self, features, mode):
        super().__init__()
        self.mode = mode
        if mode == "transformer":
            # One pre-LN block and a positional embedding, full-context classification.
            self.embed = nn.Linear(features, 16)
            self.pos = nn.Parameter(torch.randn(STEPS, 1, 16)*.2)
            self.block = nn.TransformerEncoderLayer(16, 4, 40, dropout=0.,
                                                      activation="gelu", norm_first=True)
            width = 16
        else:
            self.layers = nn.ModuleList([nn.Linear(features, WIDTH), nn.Linear(WIDTH, WIDTH)])
            width = WIDTH
        self.head = nn.Linear(width*STEPS,10)

    def features(self, x):
        h = x.transpose(0,1)
        if self.mode == "transformer":
            h = self.block(self.embed(h) + self.pos)
        else:
            for layer in self.layers:
                h = recurrent(layer(h), self.mode)
        return h.transpose(0,1).flatten(1)

    def forward(self, x):
        return self.head(self.features(x))


def ridge(x, y, penalty):
    mean = x.mean(0)
    target = y.mean(0)
    u = x - mean
    a = u.T @ u / len(x)
    a.diagonal().add_(penalty)
    w = torch.linalg.solve(a, u.T @ (y-target)/len(x))
    return w, target-mean@w


@torch.no_grad()
def write(net, x, labels, *, hidden=True):
    """Direct class/time moment writes, followed by a fit on realized features."""
    y = F.one_hot(labels,10).to(x)
    if hidden:
        t = (torch.arange(STEPS, device=x.device, dtype=x.dtype)+.5) * (torch.pi/STEPS)
        basis = torch.stack([torch.ones_like(t),torch.cos(t),torch.cos(2*t)],1)
        codes = (basis[:,None,:,None]*(y-y.mean(0))[None,:,None,:]).flatten(2)
        h = x.transpose(0,1)
        for layer in net.layers:
            u = h.flatten(0,1)
            w, b = ridge(u, codes.flatten(0,1), .04)
            scale = .4 / (u@w).std(0,unbiased=False).clamp_min(1.e-5)
            layer.weight.copy_((w*scale).T)
            layer.bias.copy_(b*scale)
            h = recurrent(layer(h),net.mode)
        phi = h.transpose(0,1).flatten(1)
    else:
        phi = net.features(x)
    # Standardization and intercept are folded into this same readout.
    sd = phi.std(0,unbiased=False).clamp_min(.05)
    w, b = ridge(phi/sd, y, .1)
    net.head.weight.copy_((w/sd[:,None]).T)
    net.head.bias.copy_(b)


@torch.no_grad()
def quality(net, data):
    x, labels = data
    logits = net(x)
    return [float((logits.argmax(1) == labels).double().mean()),
            float((logits-F.one_hot(labels,10)).square().mean())]


def stamp(device):
    if device.type == "cuda":
        torch.cuda.synchronize()
    return perf_counter()


def fit(parts, mode, method, seed, epochs=16):
    (x,y), valid, test = parts
    device = x.device
    torch.manual_seed(seed)
    gen = torch.Generator(device=device).manual_seed(500+seed)
    net = Classifier(x.shape[-1],mode).to(device)
    candidates = []
    best = None
    start = stamp(device)
    def consider(epoch):
        nonlocal best
        acc,mse = quality(net,valid)
        if best is None or (acc,-mse) > best[0]:
            best = ((acc,-mse),epoch,copy.deepcopy(net.state_dict()))
        candidates.append((epoch,acc,stamp(device)-start))
    if method != "bp":
        write(net,x,y,hidden=method != "head")
        consider(0)
    if method in ("bp","hybrid"):
        opt = torch.optim.AdamW(net.parameters(), lr=.003 if method == "bp" else .0006,
                                weight_decay=.001)
        target = F.one_hot(y,10).to(x)
        for step in range(1,epochs+1):
            for ix in torch.randperm(len(x), generator=gen, device=device).split(128):
                opt.zero_grad(set_to_none=True)
                loss = F.mse_loss(net(x[ix]),target[ix])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
                opt.step()
            consider(step)
    total = stamp(device)-start
    net.load_state_dict(best[2])
    score = quality(net,test)
    if not np.isfinite(score).all():
        raise ArithmeticError("nonfinite model")
    return net, dict(mode=mode,method=method,seed=seed,parameters=sum(p.numel() for p in net.parameters()),
                     seconds=total,epoch=best[1],valid=best[0][0],accuracy=score[0],mse=score[1],
                     curve=candidates)


def panel(task, fold, audio, device, quick=False):
    parts = [(x.to(device),y.to(device)) for x,y in split(task,fold,audio)]
    seed = 3100+fold
    arms = [(mode,"bp") for mode in MODES]
    arms += [(mode,"write") for mode in ("dual","tanh","lif")]
    arms += [("dual","hybrid"),("dual","head"),("tanh","hybrid")]
    # Initialization and optimizer import are excluded; fit and validation are included.
    for mode in ("dual","lif","tanh","transformer"):
        fit([(x[:24],y[:24]) for x,y in parts],mode,"bp",seed,1)
    fit([(x[:24],y[:24]) for x,y in parts],"dual","write",seed)
    order = np.random.default_rng(seed).permutation(len(arms))
    for i in order:
        mode,method = arms[i]
        _, row = fit(parts,mode,method,seed,epochs=2 if quick else 16)
        row.update(task=task,fold=fold)
        print(json.dumps(row, allow_nan=False),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task",choices=["audio","digits","pen"])
    parser.add_argument("fold",type=int,choices=range(6))
    parser.add_argument("--fsdd")
    parser.add_argument("--device",default="cpu",choices=["cpu","cuda"])
    parser.add_argument("--quick",action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    data = audio_bank(args.fsdd) if args.task=="audio" else None
    panel(args.task,args.fold,data,torch.device(args.device),args.quick)
