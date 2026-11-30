"""Matched chronological neural control runs and a direct summary-feature classifier."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'long'))
import curve
old=curve.previous

class HardLIF(nn.Module):
    def __init__(self):
        super().__init__();self.width=6
        self.input=nn.ModuleList([nn.Linear(6,6),nn.Linear(6,6)])
        self.recurrent=nn.ModuleList([nn.Linear(6,6,bias=False),nn.Linear(6,6,bias=False)])
        self.logit_decay=nn.Parameter(torch.full((2,6),1.5))
        self.head=nn.Linear(12,4)
    def forward(self,x):
        b=x.shape[1]
        mem=[x.new_zeros(b,6) for _ in range(2)]
        spikes=[x.new_zeros(b,6) for _ in range(2)]
        history=[]
        for frame in x:
            signal=frame
            for i in (0,1):
                v=torch.sigmoid(self.logit_decay[i])*mem[i]+self.input[i](signal)+self.recurrent[i](spikes[i])
                z=v-1
                hard=(z>=0).to(dtype=x.dtype)
                soft=z/(1+z.abs())
                spikes[i]=hard+(soft-soft.detach())
                mem[i]=v*(1-hard.detach())
                signal=spikes[i]
            history.append(torch.cat((spikes[-1],mem[-1]),dim=-1))
        return self.head(torch.stack(history).mean(0))

class Attention(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.proj=nn.Linear(6,width)
        length=100
        time_ix=torch.arange(length,dtype=torch.float64)[:,None]
        scale=torch.exp(-math.log(10000.)*torch.arange(0,width,2,dtype=torch.float64)/width)
        pos=torch.zeros(length,width,dtype=torch.float64)
        pos[:,0::2]=torch.sin(time_ix*scale);pos[:,1::2]=torch.cos(time_ix*scale)
        self.register_buffer('position',pos)
        blocks=1 if width==4 else 2
        self.blocks=nn.ModuleList([nn.TransformerEncoderLayer(width,1 if width==4 else 4,
            dim_feedforward=2*width,dropout=0.,activation='gelu',batch_first=True,norm_first=True) for _ in range(blocks)])
        self.norm=nn.LayerNorm(width);self.head=nn.Linear(width,4)
    def forward(self,x):
        z=self.proj(x.transpose(0,1))+self.position
        for block in self.blocks:z=block(z)
        return self.head(self.norm(z).mean(1))

def model(arm,seed):
    torch.manual_seed(seed)
    return (HardLIF() if arm=='lif' else Attention(4 if arm=='small' else 16)).double()

def stats(z,y):
    z=torch.as_tensor(z);y=torch.as_tensor(y)
    out=dict(nll=float(F.cross_entropy(z,y)),correct=int((z.argmax(1)==y).sum()),n=len(y),logits=z.tolist(),labels=y.tolist())
    out['confusion']=curve.confusion(out)
    c=np.array(out['confusion']);out['coverage_target']=bool(c.trace()>=30 and c.diagonal().min()>=5)
    return out

def fit_neural(a,xy):
    net=model(a.arm,a.seed);rng=np.random.default_rng(34000+a.seed)
    opt=torch.optim.Adam(net.parameters(),lr=.01)
    x,y=xy[0];history=[];secs=0;checks={};step=0
    for epoch in range(96):
        for batch in rng.permutation(32).reshape(4,8):
            t=time.perf_counter();opt.zero_grad(set_to_none=True)
            z=net(x[:,batch]);loss=F.cross_entropy(z,y[batch]);loss.backward()
            norm=torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
            if not torch.isfinite(norm):raise ArithmeticError('non-finite control gradient')
            opt.step();secs+=time.perf_counter()-t;step+=1;history.append([loss.item(),norm.item()])
            if step in [24,96,192,384]:
                file=a.out/f'{a.seed}-{a.arm}-{step}.pt';torch.save(net.state_dict(),file)
                with torch.no_grad():met=stats(net(xy[1][0]),xy[1][1])
                checks[step]=dict(dev=met,fit_seconds=secs,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    chosen=min(checks,key=lambda k:(checks[k]['dev']['nll'],k))
    return dict(seed=a.seed,arm=a.arm,n_params=sum(p.numel() for p in net.parameters()),
                checks=checks,selected=chosen,optim_seconds=secs,history=history)

def score_neural(a,xy,sel):
    net=model(a.arm,a.seed)
    outcomes={}
    for step in sorted({384,sel['selected']}):
        path=a.out/f'{a.seed}-{a.arm}-{step}.pt'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sel['digests'][str(step)]
        net.load_state_dict(torch.load(path,weights_only=True));net.eval()
        with torch.no_grad():outcomes[step]=stats(net(xy[2][0]),xy[2][1])
    return dict(seed=a.seed,arm=a.arm,selected=sel['selected'],outcomes=outcomes)

def features(t):
    x=t.transpose(0,1).numpy()
    m=x.mean(1);center=x-m[:,None,:]
    sd=x.std(1)
    lag=(center[:,1:]*center[:,:-1]).mean(1)/np.maximum(sd**2,1e-12)
    P=abs(np.fft.rfft(center,axis=1))**2/x.shape[1]**2
    seq=[m,sd,abs(x).mean(1),np.sqrt((x*x).mean(1)),x.min(1),x.max(1),
         *np.quantile(x,[.25,.5,.75],axis=1),lag,abs(np.diff(x,axis=1)).mean(1)]
    seq.extend([P[:,lo:hi+1].sum(1) for lo,hi in [(1,3),(4,8),(9,20),(21,50)]])
    return np.concatenate(seq,axis=1)
def ridge_train(a,xy):
    f,Y=features(xy[0][0]),xy[0][1].numpy()
    g=features(xy[1][0]);mu=f.mean(0);sd=np.maximum(f.std(0),1e-10)
    x=(f-mu)/sd;d=(g-mu)/sd;target=np.eye(4)[Y];avg=target.mean(0)
    vals=[]
    for lam in [.1,1,10,100]:
        W=x.T@np.linalg.solve(x@x.T+lam*np.eye(len(x)),target-avg)
        for scale in (1,4,16):
            dev=stats(scale*(d@W+avg),xy[1][1])
            vals.append((dev['nll'],lam,scale,dev,W.copy()))
    choices={}
    for name,options in [('ridge',[v for v in vals if v[2]==4]),('ridge12',vals)]:
        best=min(options,key=lambda v:v[:3]);_,lam,scale,_,W=best
        np.savez(a.out/(name+'.npz'),mu=mu,sd=sd,W=W,scale=scale,intercept=avg)
        choices[name]={'ridge':lam,'scale':scale,'candidates':len(options),'sha256':hashlib.sha256((a.out/(name+'.npz')).read_bytes()).hexdigest()}
    return {'dimensions':x.shape[1],'choices':choices,'dev':[dict(lam=v[1],scale=v[2],dev=v[3]) for v in vals]}

def main():
    p=argparse.ArgumentParser();p.add_argument('--train',type=Path,required=True);p.add_argument('--test',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--arm',default='lif');p.add_argument('--seed',type=int,default=41)
    p.add_argument('--mode',choices=['run','fit','score'],default='run')
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    if a.mode=='run':
        common=['--train',str(a.train),'--test',str(a.test),'--out',str(a.out)]
        order=[(0,'ridge'),(41,'lif'),(41,'small'),(41,'wide'),(83,'small'),(83,'wide'),(83,'lif'),(127,'wide'),(127,'lif'),(127,'small')]
        seal=[]
        for seed,arm in order:
            t=time.perf_counter()
            subprocess.run([sys.executable,__file__,*common,'--mode','fit','--seed',str(seed),'--arm',arm],check=True)
            elapsed=time.perf_counter()-t
            record=json.loads((a.out/f'{seed}-{arm}-selection.json').read_text())
            seal.append(dict(seed=seed,arm=arm,process_seconds=elapsed,selected=record.get('selected'),
                       digests={k:v['sha256'] for k,v in record.get('checks',{}).items()}))
        (a.out/'seal.json').write_text(json.dumps(seal,indent=2)+'\n')
        for seed,arm in order:
            subprocess.run([sys.executable,__file__,*common,'--mode','score','--seed',str(seed),'--arm',arm],check=True)
        return
    if a.mode=='fit':
        xy=curve.train_only(a.train);t=time.perf_counter()
        r=ridge_train(a,xy) if a.arm=='ridge' else fit_neural(a,xy)
        r['fit_and_dev_seconds']=time.perf_counter()-t
        path=a.out/f'{a.seed}-{a.arm}-selection.json'
    else:
        seal=json.loads((a.out/'seal.json').read_text())
        s=next(r for r in seal if r['seed']==a.seed and r['arm']==a.arm)
        xy=old.get_data(a.train,a.test)
        if a.arm=='ridge':
            selection=json.loads((a.out/'0-ridge-selection.json').read_text())
            test=features(xy[2][0]);r={}
            for name,choice in selection['choices'].items():
                weightfile=a.out/(name+'.npz')
                assert hashlib.sha256(weightfile.read_bytes()).hexdigest()==choice['sha256']
                z=np.load(weightfile)
                r[name]=stats(z['scale']*((test-z['mu'])/z['sd']@z['W']+z['intercept']),xy[2][1])
        else:r=score_neural(a,xy,s)
        path=a.out/f'{a.seed}-{a.arm}-held.json'
    path.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
