import io
import json
import sys
import time
import zipfile
from pathlib import Path
import numpy as np
import torch
import experiment as e
from gradient import torch as _thread_config


def data(path):
    with zipfile.ZipFile(path) as z:
        files=[s for s in z.namelist() if s.endswith(('.tra','.tes'))]
        tr=np.loadtxt(io.BytesIO(z.read(next(s for s in files if s.endswith('.tra')))),delimiter=',')
        te=np.loadtxt(io.BytesIO(z.read(next(s for s in files if s.endswith('.tes')))),delimiter=',')
    x=tr[:,:-1];mean=x.mean(0);std=x.std(0)
    xt=(te[:,:-1]-mean)/std;x=(x-mean)/std
    _,sv,v=np.linalg.svd(x,full_matrices=False);axis=v[:e.D].T
    scl=sv[:e.D]/np.sqrt(len(x))
    return x@axis/scl,xt@axis/scl,tr[:,-1].astype(int),te[:,-1].astype(int),(mean,std,scl,axis)


class Native(torch.nn.Module):
    def __init__(self,grid):
        super().__init__()
        self.raw=torch.nn.Parameter(torch.randn(e.D,e.K))
        self.scale=torch.nn.Parameter(torch.zeros(e.K))
        self.offset=torch.nn.Parameter(torch.zeros(e.K))
        self.head=torch.nn.Linear(2*e.K,10)
        self.register_buffer('grid',grid)
    def params(self):
        w=torch.nn.functional.normalize(self.raw,dim=0)*(.35+.5*self.scale.sigmoid())
        b=.35+.4*self.offset.sigmoid()
        return w,b
    def forward(self,x):
        w,b=self.params();index=((x@w+b)*2000).clamp(0,len(self.grid)-1.000001)
        j=index.detach().long()
        f=self.grid[j]+(index-j).unsqueeze(-1)*(self.grid[j+1]-self.grid[j])
        return self.head(f.flatten(1))


def supervised(seed,grid,x,y,steps,distill=False):
    t=time.perf_counter()
    torch.manual_seed(seed)
    mod=Native(grid)
    opt=torch.optim.Adam(mod.parameters(),lr=.02)
    rng=np.random.default_rng(seed)
    for _ in range(steps):
        ids=rng.integers(0,len(x),128)
        h=mod(x[ids]);loss=(h-y[ids]).square().mean() if distill else torch.nn.functional.cross_entropy(h,y[ids])
        opt.zero_grad();loss.backward();opt.step()
    return mod,time.perf_counter()-t


def test(seed,grid,curves,x,xt,y,yt,basis):
    tt=torch.from_numpy
    mod,original_cost=supervised(seed,grid,tt(x),tt(y),1200)
    with torch.no_grad():
        reference=mod(tt(xt)).numpy()
    def logits(u):
        with torch.no_grad():
            return mod(tt(np.atleast_2d(u))).numpy()
    scalar_proj=np.random.default_rng(2077).normal(size=10);scalar_proj/=np.linalg.norm(scalar_proj)
    # Reuse the fitting code with strictly terminal outputs. The dummy arrays
    # feed the existing diagnostics after fitting; no true weights enter estimation.
    original=e.design
    def teacher_override(s):
        return np.eye(e.D,e.K),np.ones(e.K),np.ones(e.K),np.zeros((e.K,2)),lambda v:logits(v)@scalar_proj
    e.design=teacher_override
    holder={}
    try:
        fitted=e.train(seed,0,curves,training_record=holder)
    finally:
        e.design=original
    if not fitted['identifiable']:
        return dict(seed=seed,failed=True,parent_accuracy=float((reference.argmax(1)==yt).mean()))
    axes=np.asarray(fitted['directions_hat']);scale=np.asarray(fitted['scale_hat']);bias=np.asarray(fitted['bias_hat'])
    def design(u):
        return np.column_stack([np.ones(len(u)),curves(u@axes*scale+bias).reshape(len(u),-1)])
    queries=holder['x'];head=np.linalg.lstsq(design(queries),logits(queries),rcond=1e-10)[0]
    student=design(xt)@head
    take=np.random.default_rng(167).choice(len(x),size=len(queries),replace=False)
    passive,passive_s=supervised(seed+800,grid,tt(x[take]),tt(logits(x[take])),1200,True)
    with torch.no_grad():
        pass_y=passive(tt(xt)).numpy()
    m,s,p,a=basis;raw=(queries*p)@a.T*s+m
    def compare(out):
        return dict(accuracy=float((out.argmax(1)==yt).mean()),agreement=float((out.argmax(1)==reference.argmax(1)).mean()),
                    relative_logit_error=float(np.linalg.norm(out-reference)/np.linalg.norm(reference-reference.mean(0))))
    return dict(seed=seed,failed=False,parent_accuracy=float((reference.argmax(1)==yt).mean()),
                parent_train_seconds=original_cost,queries=len(queries),held_logits=reference.size,
                active=compare(student),passive=compare(pass_y),passive_seconds=passive_s,
                minimum_queries_outside_raw_range=int(np.any((raw<0)|(raw>100),axis=1).sum()),
                active_scalar_stage_seconds=fitted['fit_including_queries_seconds'],
                active_weights=dict(w=(axes*scale).tolist(),b=bias.tolist(),head=head.tolist()))


if __name__=='__main__':
    curves=e.Curves();grid=torch.from_numpy(curves(np.arange(12001)/2000))
    values=data(Path(sys.argv[1]))
    print(json.dumps([test(i,grid,curves,*values) for i in (191,267,541)],indent=2))
