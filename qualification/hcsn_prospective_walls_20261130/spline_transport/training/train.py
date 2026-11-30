"""Train the original frozen-geometry FV graph, changing only the transport implementation."""
import time
START=time.perf_counter()
import argparse
import ctypes as ct
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import torch
from torch.nn import functional as F
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import study as kernel_study
PINS={'torch_fv.py':'c7ab624e6aa7d6fb26d3379789b50dc7fc4f3694','torch_banded.py':'92b35cf9f638ef6fb7357a3bb9bddb1c2f355deb','batched_action.c':'70a84c0e350cd4e04d3bf9bacb4dfc6879f12113','hepta_spiking/network.py':'c665014b834c968bdfad53c93b301998ac78615f','hepta_spiking/pricing.py':'c407196927e11ff15553b10728513c19506ff678'}
def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()

def get_data(train_path,test_path):
    from numpy import array
    classes=['badminton','running','standing','walking']
    sets=[]
    for p,sha in [(train_path,'49452c6e6309742dc0609896136aa3e727428533'),(test_path,'f44be88c557bb914c3d30098ac809795a269c41d')]:
        raw=p.read_bytes()
        assert blob(raw)==sha
        vals=[];labels=[]
        for ln in raw.decode().lower().split('@data')[-1].strip().splitlines():
            fields=ln.strip().split(':')
            vals.append([np.fromstring(v,sep=',') for v in fields[:6]])
            labels.append(classes.index(fields[-1]))
        sets.append((array(vals).transpose(0,2,1),array(labels)))
    (train,y),(test,yt)=sets
    dev=np.sort(np.concatenate([np.where(y==k)[0][:2] for k in range(4)]))
    fit=np.setdiff1d(np.arange(40),dev)
    assert len(fit)==32 and len(dev)==8 and test.shape==(40,100,6)
    mean=train[fit].mean((0,1));std=train[fit].std((0,1))
    def make(a,b):return torch.tensor((a-mean)/std,dtype=torch.float64).transpose(0,1), torch.tensor(b,dtype=torch.int64)
    return make(train[fit],y[fit]),make(train[dev],y[dev]),make(test,yt)

class TransportCache:
    def __init__(self,grid,dt,upstream):
        if dt!=.1:raise ValueError('Wrong clock')
        self.spacing=.05;self.lower=-10.1
        self.temp=tempfile.TemporaryDirectory()
        dest=Path(self.temp.name)/'cache.so'
        t=time.perf_counter()
        subprocess.run(['cc','-O3','-std=c99','-shared','-fPIC',str(HERE/'batch_cache.c'),str(upstream),'-lm','-o',str(dest)],check=True)
        self.lib=ct.CDLL(str(dest));self.action=self.lib.cache_batch
        D=ct.c_double;I=ct.c_int;arr=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')
        self.action.argtypes=[I,I,I,D,D,arr,arr,I,arr,arr,arr];self.action.restype=I
        self.compile_time=time.perf_counter()-t
        t=time.perf_counter()
        # The common harness reads the fixed clock to construct its exact exponential.
        kernel_study.DT=dt
        self.bank=np.ascontiguousarray([kernel_study.transition(grid,self.lower+j*self.spacing) for j in range(405)])
        self.table_time=time.perf_counter()-t;self.lo=np.inf;self.hi=-np.inf
    def apply(self,s,mu,reverse):
        a=np.ascontiguousarray(s.detach().numpy());q=np.ascontiguousarray(mu.detach().numpy())
        self.lo=min(self.lo,float(q.min()));self.hi=max(self.hi,float(q.max()))
        if q.min() < -10 or q.max() > 10:raise ValueError('Drift outside admitted table range')
        out=np.empty_like(a);grad=np.empty_like(a)
        rc=self.action(q.size,a.shape[-1]-1,len(self.bank),self.lower,self.spacing,self.bank,q,int(reverse),a,out,grad)
        if rc: raise RuntimeError(rc)
        return torch.from_numpy(out),torch.from_numpy(grad)

class CacheBP(torch.autograd.Function):
    @staticmethod
    def forward(ctx,state,drift,cache):
        out,der=cache.apply(state,drift,False);ctx.save_for_backward(drift,der);ctx.cache=cache
        return out
    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx,g):
        mu,der=ctx.saved_tensors
        adj,_=ctx.cache.apply(g,mu,True)
        return adj,(g*der).sum(-1),None

def cache_transport(self,active,drift):
    v=CacheBP.apply(F.pad(active,(1,0)),drift,self.transport_cache)
    return v[...,1:],v[...,0]

def make_model(seed,cache):
    from torch_banded import BandedFVNetwork
    from hepta_spiking.pricing import Contract,Prices
    from types import MethodType
    torch.manual_seed(seed)
    net=BandedFVNetwork(6,4,4,layers=2,atoms=12,dt=.1,dtype=torch.float64)
    contract=Contract()
    quote=[Prices(replace(contract,principal=contract.principal*k)) for k in (.72,1.28)]
    for cell in net.cells:
        with torch.no_grad():
            cell.loss_quotes.copy_(torch.stack([p.boundary/p.gamma*torch.exp(-p.gamma*cell.grid) for p in quote]))
        if cache:
            cell.transport_cache=cache
            cell._transport=MethodType(cache_transport,cell)
    return net

def evaluate(net,xy):
    with torch.no_grad():
        x,y=xy;logits=net(x)[0].mean(0)
        return {'nll':F.cross_entropy(logits,y).item(),'correct':int((logits.argmax(1)==y).sum()),'n':len(y),'logits':logits.tolist(),'labels':y.tolist()}

def fit(args,xy):
    from torch_banded import native
    fitset,dev,held=xy
    compiler=table_time=0.;cache=None
    if args.arm=='cache':
        cache=TransportCache(np.linspace(.015,1.30,12),.1,args.stage/'batched_action.c')
        compiler=cache.compile_time;table_time=cache.table_time
    else:
        t=time.perf_counter();native();compiler=time.perf_counter()-t
    model=make_model(args.seed,cache)
    initial={k:v.detach().clone() for k,v in model.named_parameters()}
    opt=torch.optim.Adam(model.parameters(),lr=.01)
    rng=np.random.default_rng(34000+args.seed)
    history=[];t=time.perf_counter()
    for epoch in range(6):
        idx=rng.permutation(32).reshape(4,8)
        for batch in idx:
            x,y=fitset
            opt.zero_grad(set_to_none=True)
            scores=model(x[:,batch])[0].mean(0)
            loss=F.cross_entropy(scores,y[batch]);loss.backward()
            if any(p.grad is None or not torch.isfinite(p.grad).all() for p in model.parameters()):raise ArithmeticError('gradient failure')
            norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step();history.append([loss.item(),norm.item()])
    fit_seconds=time.perf_counter()-t
    stats={k:evaluate(model,v) for k,v in [('fit',fitset),('dev',dev),('held',held)]}
    change={k:float((v.detach()-initial[k]).abs().max()) for k,v in model.named_parameters()}
    wk=args.out/f'{args.seed}-{args.arm}.pt';torch.save(model.state_dict(),wk)
    rec=dict(seed=args.seed,arm=args.arm,torch=str(torch.__version__),threads=torch.get_num_threads(),n_params=sum(p.numel() for p in model.parameters()),
             compiler_seconds=compiler,table_seconds=table_time,fit_seconds=fit_seconds,steps=len(history),history=history,sets=stats,
             max_change_by_tensor=change,weights_sha256=hashlib.sha256(wk.read_bytes()).hexdigest(),table_bytes=cache.bank.nbytes if cache else 0,
             observed_drift=[cache.lo,cache.hi] if cache else None)
    rec['internal_seconds_through_checkpoint']=time.perf_counter()-START
    (args.out/f'{args.seed}-{args.arm}.json').write_text(json.dumps(rec,indent=2)+'\n')

def compare(args,xy):
    from torch_banded import native
    cache=TransportCache(np.linspace(.015,1.30,12),.1,args.stage/'batched_action.c')
    native()
    base=make_model(args.seed,None);other=make_model(args.seed,cache)
    z=torch.load(args.out/f'{args.seed}-banded.pt',weights_only=True)
    base.load_state_dict(z);other.load_state_dict(z)
    x,y=xy[2]
    fields=('active','refractory','log_boundary','equity','credit_loss')
    biggest={k:0. for k in (*fields,'active_l1','logits')}
    with torch.no_grad():
        sa=[c.initial_state(x.shape[1]) for c in base.cells]
        sb=[c.initial_state(x.shape[1]) for c in other.cells]
        logits=[0.,0.]
        for frame in x:
            a=b=frame
            for j,(ca,cb) in enumerate(zip(base.cells,other.cells)):
                sa[j]=ca.step(a,sa[j]);sb[j]=cb.step(b,sb[j])
                for fld in fields:
                    diff=abs(getattr(sa[j],fld)-getattr(sb[j],fld))
                    biggest[fld]=max(biggest[fld],float(diff.max()))
                    if fld=='active':biggest['active_l1']=max(biggest['active_l1'],float(diff.sum(-1).max()))
                a=sa[j].log_boundary;b=sb[j].log_boundary
            frame_scores=[]
            for net,state in ((base,sa[-1]),(other,sb[-1])):
                frame_scores.append(net.head(torch.cat((state.log_boundary,state.refractory,state.equity/20,state.credit_loss/20),-1)))
            biggest['logits']=max(biggest['logits'],float((frame_scores[0]-frame_scores[1]).abs().max()))
            for j in range(2):logits[j]=logits[j]+frame_scores[j]/len(x)
    return dict(seed=args.seed,maxima=biggest,held_nll=[float(F.cross_entropy(s,y)) for s in logits],
                held_correct=[int((s.argmax(1)==y).sum()) for s in logits],decision_disagreements=int((logits[0].argmax(1)!=logits[1].argmax(1)).sum()),observed_drift=[cache.lo,cache.hi])

def main():
    p=argparse.ArgumentParser()
    for name in ['stage','train','test','out']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--seed',type=int,required=True);p.add_argument('--arm',choices=['banded','cache','compare'],required=True)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    for path,val in PINS.items():
        if blob((args.stage/path).read_bytes())!=val:raise ValueError('source mismatch '+path)
    sys.path.insert(0,str(args.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    xy=get_data(args.train,args.test)
    with threadpool_limits(1):
        if args.arm=='compare':
            record=compare(args,xy)
            (args.out/f'{args.seed}-compare.json').write_text(json.dumps(record,indent=2)+'\n')
        else:fit(args,xy)
if __name__=='__main__':main()
