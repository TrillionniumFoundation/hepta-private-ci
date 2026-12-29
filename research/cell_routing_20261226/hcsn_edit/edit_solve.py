"""Closed-form quadratic upper-bound step versus autodiff on the identical frozen head."""
import statistics
from time import perf_counter_ns

import torch
from torch.nn import functional as F

REG = .02
METHODS = ("closed","bp1","bp8","adam8")
REPEATS = 8


def ensure(cond,label):
    if not cond:
        raise ValueError(label)


def objective(x,y,w,d):
    return F.cross_entropy(x@(w+d),y)+.5*REG*d.square().sum()


def stats(x,y,w):
    ensure(x.ndim==2 and y.ndim==1 and x.shape[0]==y.shape[0]>0,"shape")
    neg = -(x@w).softmax(-1)
    rows=torch.arange(x.shape[0])
    neg[rows,y]+=1
    return len(x), x.T@x, x.T@neg


def fold(rows):
    return tuple(sum(v) for v in zip(*rows,strict=True))


def matrices(row):
    n,g,b=row
    ensure(n>0,"empty")
    a = g*(.5/n)+REG*torch.eye(len(g),dtype=g.dtype)
    return a,b/n


def solve(row):
    a,b=matrices(row)
    return torch.linalg.solve(a,b)


def write(shards,w):
    return solve(fold([stats(x,y,w) for x,y in shards]))


def train(x,y,w,method):
    ensure(method in METHODS[1:],"unknown")
    d=torch.zeros_like(w,requires_grad=True)
    if method=="adam8":
        opt = torch.optim.Adam([d],lr=.01)
        for _ in range(8):
            opt.zero_grad(set_to_none=True)
            objective(x,y,w,d).backward()
            opt.step()
    else:
        L = .5*torch.linalg.eigvalsh(x.T@x)[-1]/len(x)+REG
        for _ in range(1 if method=="bp1" else 8):
            d.grad=None
            objective(x,y,w,d).backward()
            with torch.no_grad():
                d.sub_(d.grad/L)
    return d.detach()


def audit(shards,w,closed):
    pieces = [stats(x,y,w) for x,y in shards]
    total = fold(pieces)
    h,c = matrices(total)
    residual = float((h@closed-c).abs().max())
    predicted = float((c*closed).sum()/2)
    verify = []
    for index,fragment in enumerate(pieces):
        remainder = tuple(a-b for a,b in zip(total,fragment,strict=True))
        other = shards[:index]+shards[index+1:]
        xx,yy = (torch.cat(a) for a in zip(*other,strict=True))
        rebuilt = solve(stats(xx,yy,w))
        verify.append(float((solve(remainder)-rebuilt).abs().max()))
    ensure(max(verify)<=1e-9 and residual<=1e-9,"subtraction or normal equation")
    return dict(max_equation_error=residual,omission_error=verify,predicted_decrease=predicted,
                degrees=w.numel(),observations=total[0],stats_values=1+sum(v.numel() for v in total[1:]))


def fit(shards,w):
    x,y = (torch.cat(a) for a in zip(*shards,strict=True))
    ensure(x.dtype==w.dtype==torch.float64 and not (w.requires_grad or x.requires_grad),"frozen")
    def perform(name):
        if name=="closed":
            with torch.no_grad():
                return write(shards,w)
        return train(x,y,w,name)
    ref = {k:perform(k) for k in METHODS}
    times = {k:[] for k in METHODS}
    for r in range(REPEATS):
        for name in METHODS[r%4:]+METHODS[:r%4]:
            start=perf_counter_ns()
            result=perform(name)
            elapsed=perf_counter_ns()-start
            ensure(elapsed>0 and torch.equal(ref[name],result),"repeatability")
            times[name].append(elapsed)
    info = audit(shards,w,ref["closed"])
    ref = {"base":torch.zeros_like(w),**ref}
    loss = {k:float(objective(x,y,w,d)) for k,d in ref.items()}
    gain = loss["base"]-loss["closed"]
    ensure(gain+1e-9>=info["predicted_decrease"]>=0,"quadratic bound")
    duration = {k:statistics.median(vals) for k,vals in times.items()}
    return ref,dict(**info,observed_decrease=gain,objectives=loss,ns=times,median_ns=duration)
