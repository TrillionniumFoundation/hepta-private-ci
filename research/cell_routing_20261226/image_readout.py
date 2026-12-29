"""Analytic readouts on frozen HCSN states, frozen MLP and pixel projections."""
from time import perf_counter_ns as clock

import torch

GRID = (1.e-6,1.e-4,1.e-2,1.)
CUTS = (50,100)


def require(ok,what):
    if not ok:
        raise ValueError(what)


class Readout:
    def __init__(self,kind,model,seed):
        self.kind = kind
        self.model = model
        if model is not None:
            model.eval()
            model.requires_grad_(False)
        if kind=="E":
            rng = torch.Generator().manual_seed(seed+40000)
            self.projection = torch.randn((784,64),generator=rng)/28.
        require(kind in ("C","D","E","F","G"),"arm")

    @torch.no_grad()
    def extract(self,batch):
        if self.kind in ("C","F"):
            # No access to pixels from the projection or readout.
            result = self.model.stem(batch)
            return torch.cat([t for pair in result["state"] for t in pair],dim=1)
        if self.kind=="D":
            e = torch.tanh(self.model.encoder(batch.flatten(1)))
            return torch.tanh(self.model.body(e))
        pixels = batch.flatten(1)
        return pixels@self.projection if self.kind=="E" else pixels

    @torch.no_grad()
    def features(self,z):
        if self.kind in ("C","F"):
            z = torch.tanh(self.model.decoder[0](2*z-1))
        return z.double()

    def design(self,pixels):
        return torch.cat([self.features(self.extract(v)) for v in pixels.split(32)])

    def predict(self,fit,z):
        x = (z-fit["xm"])/fit["sd"]
        if self.kind=="G":
            x = x@fit["U"]
        return (x@fit["W"]+fit["ym"]).clip(0.,1.).reshape(-1,28,28)

    def fit(self,pixels,indices,val):
        start = clock()
        train = pixels[indices.flatten()]
        z = self.design(train)
        v = self.design(val)
        y = train.double().flatten(1)
        now = clock()
        best = None
        records = []
        for step in CUTS:
            n = step*32
            x = z[:n]
            xm = x.mean(0)
            sd = torch.ones_like(xm) if self.kind=="G" else x.std(0,correction=0).clamp_min(1.e-12)
            xc = (x-xm)/sd
            ym = y[:n].mean(0)
            yc = y[:n]-ym
            gram = (xc.T@xc)/n
            if self.kind!="G":
                rhs = (xc.T@yc)/n
            for rate in ((0.,) if self.kind=="G" else GRID):
                fit = dict(xm=xm,ym=ym,sd=sd)
                if self.kind=="G":
                    _,Q = torch.linalg.eigh(gram)
                    U = Q[:,-64:]
                    fit.update(U=U,W=U.T)
                    residual = float((U.T@U-torch.eye(64,dtype=U.dtype)).abs().max())
                    obj = float(((xc@U@U.T-yc)**2).sum()/n)
                    require(residual<1.e-10,"PCA")
                else:
                    mat = gram+rate*torch.eye(gram.shape[0],dtype=gram.dtype)
                    if self.kind=="F":
                        w = gradient_fit(xc,yc,rate,mat)
                    else:
                        w = torch.cholesky_solve(rhs,torch.linalg.cholesky(mat))
                    fit["W"] = w
                    residual = float((mat@w-rhs).abs().max())
                    if self.kind!="F":
                        require(residual<1.e-8,"normal equation")
                    obj = float(((xc@w-yc)**2).sum()/n+rate*w.square().sum())
                pred = self.predict(fit,v)
                score = float((pred-val.double()).square().mean())
                require(0<=score<=1 and 0<=obj<1.e6,"validation")
                r = dict(step=step,rate=rate,mse=score,residual=residual,obj=obj)
                records.append(r)
                if best is None or score<best[0]["mse"]:
                    best = r,fit
        end = clock()
        r,fit = best
        meta = dict(selected_step=r["step"],rate=r["rate"],features=z.shape[1],
                    estimated_weights=784*(65 if self.kind=="G" else z.shape[1]+1),
                    cases=records,training_ns=end-start,feature_ns=now-start,
                    solve_validate_ns=end-now)
        return fit,meta,z

    @torch.no_grad()
    def evaluate(self,fit,images):
        state = torch.cat([self.extract(x) for x in images.split(32)])
        def predict(z):
            return self.predict(fit,torch.cat([self.features(x) for x in z.split(32)]))
        return predict(state),predict(torch.zeros_like(state)),predict(state.roll(1,0))


def gradient_fit(x,y,rate,mat):
    # The gradient of ||X W-Y||_F^2/n + rate*||W||_F^2 has Lipschitz
    # constant 2*lambda_max(X'X/n + rate*I).
    eta = 1./float(2*torch.linalg.eigvalsh(mat)[-1])
    w = torch.zeros((x.shape[1],y.shape[1]),dtype=x.dtype,requires_grad=True)
    for _ in range(100):
        objective = (x@w-y).square().sum()/len(x)+rate*w.square().sum()
        (g,) = torch.autograd.grad(objective,w)
        with torch.no_grad():
            w.add_(g,alpha=-eta)
    return w.detach()
