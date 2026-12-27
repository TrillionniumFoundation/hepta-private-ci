"""Paired fixed-batch causal language modelling on CPython's public standard library."""
import hashlib
import json
import math
import random
import sys
import sysconfig
import time
from pathlib import Path
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from .fused import Recurrent, init_table, verify_operator

# All files are fixed standard library modules. No local user inputs.
FILES=[
 "ast enum argparse pathlib inspect ipaddress typing tarfile zipfile dataclasses _pydecimal pickle statistics string difflib dis textwrap configparser platform calendar uuid fractions logging/__init__",
 "tokenize functools csv datetime heapq unittest/case",
 "shutil doctest pprint base64 copy types traceback collections/__init__"]
MODES=['hx','leak','lif','no_call','no_risk','attention']
WIDTH=128
STEPS=400
LEN=128
BS=24
LAYERS=3


def corpus():
    # Do not cross files. Drop exact repeated 129-byte windows across splits.
    folder=Path(sysconfig.get_path('stdlib'))
    seen=set()
    data=[]
    meta=[]
    for names in FILES:
        rows=[]
        for f in names.split():
            name=folder/(f+'.py')
            if not name.is_file():
                name=folder/f/'__init__.py'
            if not name.is_file():
                continue
            buf=name.read_bytes().replace(b'\r\n',b'\n')
            for i in range(0,len(buf)-LEN,LEN):
                r=buf[i:i+LEN+1]
                if r not in seen:
                    seen.add(r)
                    rows.append(r)
        assert len(rows)>=BS
        m=np.frombuffer(b''.join(rows),np.uint8).reshape(-1,LEN+1).copy()
        meta.append([len(rows),hashlib.sha256(m.tobytes()).hexdigest()])
        data.append(torch.as_tensor(m,device='cuda',dtype=torch.long))
    return data,meta


class Block(nn.Module):
    def __init__(self,kind,table,h0):
        super().__init__()
        self.kind=kind
        self.h0=0. if kind==4 else h0
        self.table=table
        d=WIDTH
        self.norm=nn.LayerNorm(d)
        self.mix=nn.Linear(d,3*d)
        self.out=nn.Linear(d,d)
        self.ff=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,2*d),nn.GELU(),nn.Linear(2*d,d))
    def forward(self,x):
        b,t,d=x.shape
        a,k,v=self.mix(self.norm(x)).chunk(3,-1)
        if self.kind==5:
            def split(y):
                return y.view(b,t,4,d//4).transpose(1,2)
            y=F.scaled_dot_product_attention(split(a),split(k),split(v),is_causal=True)
            y=y.transpose(1,2).reshape(b,t,d)
        else:
            # A delayed projection, current input, and output gate.
            u=.55*torch.tanh(a+F.pad(k[:,:-1],(0,0,1,0)))
            s=Recurrent.apply(u.transpose(0,1).contiguous(),self.table,self.h0,self.kind)
            y=s.transpose(0,1)*torch.sigmoid(v)
        x=x+self.out(y)
        return x+self.ff(x)


class Net(nn.Module):
    def __init__(self,kind,table,h0):
        super().__init__()
        self.emb=nn.Embedding(256,WIDTH)
        self.pos=nn.Parameter(torch.randn(1,LEN,WIDTH)*.1)
        self.net=nn.Sequential(*[Block(kind,table,h0) for _ in range(LAYERS)])
        self.head=nn.Sequential(nn.LayerNorm(WIDTH),nn.Linear(WIDTH,256))
    def forward(self,x):
        return self.head(self.net(self.emb(x)+self.pos))


def run(kind,seed,data,table,h0):
    train,val,test=data
    torch.manual_seed(seed)
    net=Net(kind,table,h0).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    batches=torch.randint(len(train),(STEPS,BS),device='cuda')
    def loss(rows):
        return F.cross_entropy(net(rows[:,:-1]).flatten(0,1),rows[:,1:].reshape(-1))
    @torch.no_grad()
    def evaluate(rows):
        return float(sum(loss(x)*len(x) for x in rows.split(64))/len(rows)/math.log(2))
    with torch.no_grad():
        a=train[:2,:-1].clone()
        b=a.clone()
        b[:,64:]=(b[:,64:]+1)%256
        causal=float((net(a)[:,:64]-net(b)[:,:64]).abs().max())
        assert causal<1e-5
    hist=[]
    best=float('inf')
    torch.cuda.synchronize()
    warmup=time.perf_counter()
    for i,b in enumerate(batches,1):
        opt.zero_grad(set_to_none=True)
        l=loss(train[b])
        l.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.step()
        if i==20:
            torch.cuda.synchronize()
            tic=time.perf_counter()
            torch.cuda.reset_peak_memory_stats()
        if i%100==0:
            v=evaluate(val)
            assert np.isfinite(v)
            hist.append(round(v,6))
            if v<best:
                best=v
                which=i
                cp={k:y.detach().clone()for k,y in net.state_dict().items()}
    torch.cuda.synchronize()
    sec=time.perf_counter()-tic
    peak=torch.cuda.max_memory_allocated()
    net.load_state_dict(cp)
    return dict(mode=MODES[kind],seed=seed,n=sum(p.numel()for p in net.parameters()),
                val=hist,step=which,test=round(evaluate(test),7),warm=round(tic-warmup,4),
                seconds=round(sec,5),peak=peak,causal=causal)


def main():
    assert torch.cuda.is_available()
    torch.backends.cuda.matmul.allow_tf32=False
    torch.manual_seed(743)
    import triton as tr
    data,meta=corpus()
    table,h=init_table()
    output=dict(device=torch.cuda.get_device_name(),torch=str(torch.__version__),
                triton=tr.__version__,python=sys.version.split()[0],corpus=meta,
                checks=verify_operator(table,h),records=[])
    for seed in (413,751):
        seq=list(range(len(MODES)))
        random.Random(seed).shuffle(seq)
        for mode in seq:
            row=run(mode,seed,data,table,h)
            output["records"].append(row)
            print(row,flush=True)
            Path("result.json").write_text(json.dumps(output,allow_nan=False))


if __name__=="__main__":
    main()
