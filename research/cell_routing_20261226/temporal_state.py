"""Terminal versus timed extraction from the same two frozen HCSN layers."""
from time import perf_counter_ns as clock

import torch

from image_readout import Readout,require

ARMS = ("last","four","all","block")
COST = {"last":128,"four":512,"all":3584,"block":512}
SUBS = (6,13,20,27)


@torch.no_grad()
def whole(model,batch):
    result = model.stem(batch,return_edit_cache=True)
    parts = result["cache"]["blocks"]
    sequence = torch.cat([parts[i][key] for i in range(2) for key in ("b","ready")],dim=-1)
    final = torch.cat([q for z in result["state"] for q in z],dim=-1)
    require(torch.equal(sequence[:,-1],final) and sequence.shape==(len(batch),28,128),"states")
    return sequence


@torch.no_grad()
def extract(model,pixels,verify=False):
    seq = []
    diff = 0.
    for batch in pixels.split(32):
        full = whole(model,batch)
        if verify:
            state = None
            for j in range(28):
                state = model.stem(batch[:,j:j+1],state=state)["state"]
                y = torch.cat([q for z in state for q in z],dim=-1)
                diff = max(diff,float((y-full[:,j]).abs().max()))
        seq.append(full)
    require(diff<=2.e-5,"stepping")
    return torch.cat(seq),diff


class Project(Readout):
    def __init__(self,arm,seed):
        require(arm in ARMS,"projection")
        self.arm = arm
        self.kind = "C"
        generator = torch.Generator().manual_seed(seed+60000)
        shape = (4,128,16) if arm=="block" else (COST[arm],64)
        self.W = torch.randn(shape,generator=generator,dtype=torch.float64)/shape[-2]**.5

    def features(self,x):
        if self.arm=="last":
            return (x[:,-1].double()-.5)@self.W
        if self.arm=="all":
            return (x.flatten(1).double()-.5)@self.W
        views = x[:,SUBS,:].double()-.5
        if self.arm=="block":
            return torch.cat([views[:,i]@self.W[i] for i in range(4)],dim=1)
        return views.flatten(1)@self.W

    def solve(self,train,images,val,targets):
        # Identical ridge rule and selection order to Readout.fit. States are
        # cached outside; repeat just the projection and readout fit here.
        from image_readout import GRID,CUTS
        begin = clock()
        z = self.features(train)
        v = self.features(val)
        y = images.flatten(1).double()
        split = clock()
        records = []
        best = None
        for step in CUTS:
            n = step*32
            xm = z[:n].mean(0)
            sd = z[:n].std(0,correction=0).clamp_min(1.e-12)
            x = (z[:n]-xm)/sd
            ym = y[:n].mean(0)
            gram = x.T@x/n
            rhs = x.T@(y[:n]-ym)/n
            for rate in GRID:
                a = gram+torch.eye(64,dtype=x.dtype)*rate
                W = torch.cholesky_solve(rhs,torch.linalg.cholesky(a))
                res = float((a@W-rhs).abs().max())
                require(res<1.e-8,"linear solve")
                fit = dict(xm=xm,sd=sd,ym=ym,W=W)
                score = float((self.predict(fit,v)-targets.double()).square().mean())
                item = dict(step=step,rate=rate,mse=score,residual=res)
                records.append(item)
                if best is None or score<best[0]["mse"]:
                    best = item,fit
        end = clock()
        return best[1],dict(projection_ns=split-begin,fit_ns=end-split,
                      selected=best[0],cases=records,width=COST[self.arm],
                      projection_products=self.W.numel(),transmitted_f32=COST[self.arm]*4)

    def state_values(self,x):
        if self.arm=="last":
            return x[:,-1:]
        if self.arm=="all":
            return x
        return x[:,SUBS,:]


def mse(pred,target):
    error = (pred-target.double()).square()
    pixel = error.reshape(-1,4,7,28)
    return dict(mse=float(error.mean()),bands=pixel.mean((0,2,3)).tolist(),
                halves=error.reshape(-1,2,14,28).mean((0,2,3)).tolist())


def intervene(pixels,j,source):
    out = pixels.clone()
    part = slice(j*7,(j+1)*7)
    if source.ndim==2:
        out[:,part] = source[part]
    else:
        require(source.shape==pixels.shape,"shape")
        out[:,part] = source[:,part]
    require(torch.equal(out[:,:7*j],pixels[:,:7*j]) and
            torch.equal(out[:,(j+1)*7:],pixels[:,(j+1)*7:]),"isolation")
    return out
