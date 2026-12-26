"""Two-layer causal language model. Prepend data.py and the HX modules via pack.py."""
from pathlib import Path
import math
import json
import traceback
from time import perf_counter as now
import torch
from torch import nn
import torch.nn.functional as F
from cuda_hx import Boundary
import flow

D,B,N,epochs=128,64,2,5
tags=("hx","leak","attn","front","hybrid","front_leak")
seeds=(13,41,97)

def tables():
    c=torch.tensor(np.stack([flow._CALL.c.T,flow._PANIC.c.T],axis=2),
                   device="cuda",dtype=torch.float32)
    l=torch.zeros_like(c)
    l[:,3,0],l[:,3,1]=float(flow.C0),float(flow.P0)
    return c,l

class Mixer(nn.Module):
    def __init__(self,tag,tbl):
        super().__init__()
        self.tag=tag
        self.norm=nn.LayerNorm(D)
        self.ff=nn.Sequential(nn.LayerNorm(D),nn.Linear(D,D*2),nn.GELU(),nn.Linear(D*2,D))
        if tag=="attn":
            # 4 D (3D/4) = 3D^2 projections, as in the recurrent branch.
            self.qkv=nn.Linear(D,288,bias=False)
            self.out=nn.Linear(96,D,bias=False)
        else:
            self.drive=nn.Linear(D,D,bias=False)
            self.recur=nn.Parameter(torch.randn(D,D)*(.32/math.sqrt(D)))
            self.out=nn.Linear(D,D,bias=False)
            self.tbl=tbl[int("leak" in tag)]

    def forward(self,x):
        z=self.norm(x)
        if self.tag=="attn":
            q,k,v=(a.reshape(len(z),z.size(1),3,32).transpose(1,2)
                   for a in self.qkv(z).chunk(3,-1))
            m=F.scaled_dot_product_attention(q,k,v,is_causal=True)
            m=m.transpose(1,2).reshape(len(z),z.size(1),96)
        else:
            m=Boundary.apply(self.drive(z),self.recur,self.tbl)
            if self.tag.startswith("front"):
                p=F.pad(m,(0,0,2,0))
                m=(m-.97*p[:,1:-1]+.217*p[:,:-2])/.4446
        x=x+self.out(m)
        return x+self.ff(x)

class LM(nn.Module):
    def __init__(self,tag,v,tbl):
        super().__init__()
        self.emb=nn.Embedding(v,D)
        self.pos=nn.Parameter(torch.randn(1,T,D)*.16)
        self.head=nn.Sequential(nn.LayerNorm(D),nn.Linear(D,v))
        kinds=("front","attn") if tag=="hybrid" else (tag,)*N
        self.mix=nn.Sequential(*(Mixer(k,tbl) for k in kinds))
    def forward(self,x):
        return self.head(self.mix(self.emb(x)+self.pos[:,:x.shape[1]]))

def ce(model,rows):
    scores=model(rows[:,:-1])
    return F.cross_entropy(scores.flatten(0,1),rows[:,1:].flatten(),reduction="none").view(len(rows),-1)

@torch.no_grad()
def losses(model,x):
    return torch.cat([ce(model,b).mean(1) for b in x.split(B)]) / math.log(2)

def run(tag,seed,train,valid,test,v,tbl,warm=False):
    torch.manual_seed(seed)
    gen=torch.Generator(device="cuda").manual_seed(seed*173)
    nsteps=(len(train)-1)//(T*B)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    base=torch.cuda.memory_allocated()
    start=now()
    m=LM(tag,v,tbl).cuda()
    opt=torch.optim.AdamW(m.parameters(),lr=.003,betas=(.9,.98),weight_decay=.03,fused=True)
    best=math.inf
    trace=[]
    for ep in range(epochs):
        # Every pair in a sampled segment is from train. No wrap-around at the cut.
        starts=torch.randint(0,len(train)-T,(nsteps,B,1),device="cuda",generator=gen)
        rows=train[starts+torch.arange(T+1,device="cuda")]
        for j,row in enumerate(rows.unbind(0)):
            it=ep*nsteps+j
            f=min(1.,(it+1)/32)*(.15+.85*(.5+.5*math.cos(math.pi*it/(nsteps*epochs))))
            opt.param_groups[0]["lr"]=.003*f
            opt.zero_grad(set_to_none=True)
            ce(m,row).mean().backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),1.)
            opt.step()
            if warm and j==3:
                losses(m,valid)
                return
        val=losses(m,valid).mean().item()
        trace.append(round(val,5))
        if val<best:
            best,bep=val,ep+1
            chosen={k:p.detach().clone() for k,p in m.state_dict().items()}
    torch.cuda.synchronize()
    elapsed=now()-start
    assert math.isfinite(best)
    m.load_state_dict(chosen)
    with torch.no_grad():
        x=test[:8,:T].clone()
        y=x.clone()
        y[:,63:]=(x[:,63:]+1)%v
        err=(m(x)[:,:63]-m(y)[:,:63]).abs().max().item()
        assert err<2e-5
        z=losses(m,test).cpu().numpy().astype(float)
    assert np.isfinite(z).all()
    return dict(tag=tag,seed=seed,params=sum(p.numel() for p in m.parameters()),
                seconds=round(elapsed,4),peak_MB=round((torch.cuda.max_memory_allocated()-base)*1e-6,2),
                val=trace,chosen=bep,future=err,bpc=round(z.mean(),6),
                chunks=[round(a.mean(),5) for a in np.array_split(z,15)])

def main():
    start=now()
    parts,v=corpus()
    a,b,c=[torch.tensor(x if i==0 else windows(x),device="cuda",dtype=torch.long)
           for i,x in enumerate(parts)]
    tbl=tables()
    result=dict(torch=str(torch.__version__),device=torch.cuda.get_device_name(0),hash=HASH,
                split=list(map(len,parts)),tokens=((len(a)-1)//(T*B))*(T*B)*epochs,
                test_tokens=len(c)*T,rows=[])
    for tag in tags:
        run(tag,3,a,b,c,v,tbl,True)
    for i,seed in enumerate(seeds):
        for tag in tags[2*i:]+tags[:2*i]:
            result["rows"].append(run(tag,seed,a,b,c,v,tbl))
    result["total"]=round(now()-start,4)
    return result

if __name__=="__main__":
    try:
        out=json.dumps(main(),separators=(",",":"),allow_nan=False)
        assert len(out)<11300
    except Exception:
        out=json.dumps(dict(error=traceback.format_exc()[-2200:]))
    Path("result.json").write_text(out)
