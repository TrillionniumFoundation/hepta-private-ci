"""Three-way word, acoustic and visual CMU-MOSI regression with physical and conventional encoders."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn

import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'retrieval'))
from paired import Boundary

CHECKS=(50,100,175,250)
SEEDS=(38071,38113,38287)
WIDTH=32


class PriceBlock(nn.Module):
    def __init__(self,cell,kind):
        super().__init__()
        self.current=nn.Linear(WIDTH,WIDTH);self.history=nn.Linear(WIDTH,WIDTH,bias=False)
        self.mix=nn.Linear(2*WIDTH,WIDTH);self.norm=nn.LayerNorm(WIDTH)
        x=np.linspace(.07,.76,8193)
        distance=cell.z if kind=='finance' else lambda a:a/cell.constant
        z=distance(x)
        vals=np.stack([cell.hit(z,1.),cell.hit(z+distance(.20),.92)],1)
        self.register_buffer('cdf',torch.from_numpy(vals.astype('f4')))
        # Constant normalization keeps both receiver channels active without a learned bypass.
        self.register_buffer('center',torch.tensor([cell.hit(distance(.38),1.),cell.hit(distance(.38)+distance(.20),.92)],dtype=torch.float32))
        self.register_buffer('scale',torch.tensor([.20,.10]))

    def forward(self,y,mask):
        t=torch.arange(1,y.shape[1]+1,device=y.device,dtype=y.dtype)[None,:,None]
        history=(y*mask[:,:,None]).cumsum(1)/t
        log_wall=.22*torch.tanh(self.current(y)+self.history(history))
        x=1.38*torch.exp(-log_wall)-1
        # The contractual margin range is about [.107,.720], strictly inside the price table.
        u=(x-.07)*(8192/.69)
        lo=u.long().clamp(0,8191);w=(u-lo).unsqueeze(-1)
        f=self.cdf[lo]*(1-w)+self.cdf[lo+1]*w
        y=self.norm(self.mix(((f-self.center)/self.scale).flatten(-2)))
        return y*mask[:,:,None]


class HardLIF(nn.Module):
    def __init__(self):
        super().__init__()
        self.input=nn.Linear(WIDTH,WIDTH);self.feedback=nn.Linear(WIDTH,WIDTH,bias=False)
        self.norm=nn.LayerNorm(WIDTH)

    def forward(self,y,mask):
        current=self.norm(self.input(y));v=torch.zeros_like(y[:,0]);spike=torch.zeros_like(v);seq=[]
        for k in range(y.shape[1]):
            v=.7*v+current[:,k]+self.feedback(spike)+.25
            surrogate=torch.sigmoid(4*(v-.7))
            hard=(v>=.7).to(v.dtype)
            spike=(hard+(surrogate-surrogate.detach()))*mask[:,k,None]
            v=(v-.7*spike.detach())*mask[:,k,None]
            seq.append(spike)
        return torch.stack(seq,1)


class Encoder(nn.Module):
    def __init__(self,kind,cell):
        super().__init__();self.kind=kind
        self.word=nn.Embedding(1024,24,padding_idx=0);self.audio=nn.Linear(74,24);self.face=nn.Linear(35,24)
        self.fuse=nn.Sequential(nn.Linear(72,WIDTH),nn.LayerNorm(WIDTH))
        if kind in ('finance','brownian'):
            self.layers=nn.ModuleList([PriceBlock(cell,kind) for i in range(2)])
        elif kind=='lif':
            self.layers=nn.ModuleList([HardLIF() for i in range(2)])
        else:
            self.layers=nn.ModuleList([nn.TransformerEncoderLayer(WIDTH,4,64,0.,batch_first=True,norm_first=False) for i in range(2)])
            self.position=nn.Parameter(torch.zeros(64,WIDTH))
            nn.init.normal_(self.position,std=.02)
        self.head=nn.Linear(2*WIDTH,1)

    def forward(self,x,mode='all'):
        tok,a,v,length=x
        max_t=int(length.max());tok=tok[:,:max_t];a=a[:,:max_t];v=v[:,:max_t]
        mask=torch.arange(max_t,device=a.device)[None,:]<length[:,None]
        word=self.word(tok)
        if mode=='no_text':word=word*0
        if mode=='no_av':a=a*0;v=v*0
        h=self.fuse(torch.cat([word,self.audio(a),self.face(v)],-1))*mask[:,:,None]
        if self.kind=='attention':
            h=h+self.position[:max_t]
            causal=torch.ones((max_t,max_t),device=h.device,dtype=torch.bool).triu(1)
            for layer in self.layers:h=layer(h,src_mask=causal,src_key_padding_mask=~mask)
        else:
            for layer in self.layers:h=layer(h,mask)
        mean=(h*mask[:,:,None]).sum(1)/length[:,None]
        last=h[torch.arange(len(h)),length-1]
        return self.head(torch.cat([mean,last],-1)).squeeze(-1)


def tensor_data(d):
    return tuple(torch.from_numpy(d[k]).long() if k in ('text','length') else torch.from_numpy(d[k]).float() for k in ('text','audio','face','length'))


def subset(x,idx):
    return tuple(v[idx] for v in x)


def predict(net,x,ids,mode='all'):
    net.eval()
    with torch.no_grad():
        return np.concatenate([net(subset(x,block),mode).numpy() for block in np.array_split(ids,max(1,int(np.ceil(len(ids)/64))))])


def metrics(target,pred):
    strict=target!=0.
    corr=float(np.corrcoef(target,pred)[0,1])
    return dict(mae=float(np.mean(abs(target-pred))),pearson=corr,nonneutral_count=int(strict.sum()),
                nonneutral_accuracy=float(np.mean((target[strict]>0)==(pred[strict]>0))))


def train(panel,price,out,kind,seed):
    out.mkdir(parents=True,exist_ok=True)
    now=time.perf_counter();torch.set_num_threads(1);torch.manual_seed(seed)
    d=np.load(panel);x=tensor_data(d);y=torch.from_numpy(d['y']);part=d['partition']
    train=np.flatnonzero(part==0);val=np.flatnonzero(part==1)
    rng=np.random.default_rng(seed)
    batches=rng.choice(train,size=(250,32),replace=True)
    start=time.perf_counter();net=Encoder(kind,Boundary(json.loads(price.read_bytes())))
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    setup=time.perf_counter()-start;logs=[];best_loss=float('inf');best=None;first_grad=None
    learn=0.;select=0.
    for i,ids in enumerate(batches,1):
        t=time.perf_counter();net.train();opt.zero_grad(set_to_none=True)
        loss=nn.functional.smooth_l1_loss(net(subset(x,ids)),y[ids]);loss.backward()
        if i==1:
            first_grad={'embedding':net.word.weight.grad.norm().item(),'first_encoder':next(net.layers[0].parameters()).grad.norm().item(),
                        'last_encoder':next(net.layers[-1].parameters()).grad.norm().item()}
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();learn+=time.perf_counter()-t
        if i in CHECKS:
            t=time.perf_counter();m=metrics(d['y'][val],predict(net,x,val));select+=time.perf_counter()-t
            logs.append({'step':i,**m})
            if m['mae']<best_loss:best_loss=m['mae'];best=i;weights=deepcopy(net.state_dict())
    dest=out/(kind+'-'+str(seed)+'.pt');torch.save(weights,dest)
    ref=Encoder(kind,Boundary(json.loads(price.read_bytes())));ref.load_state_dict(torch.load(dest,weights_only=True))
    assert abs(metrics(d['y'][val],predict(ref,x,val))['mae']-best_loss)<1e-6
    report=dict(kind=kind,seed=seed,batch_sha256=hashlib.sha256(batches.astype('<i8').tobytes()).hexdigest(),arm_trainable=sum(p.numel() for p in net.parameters()),
                best_step=best,validation=logs,weights_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
                setup_s=setup,optimizer_s=learn,validation_s=select,total_s=time.perf_counter()-now,first_gradient=first_grad)
    dest.with_suffix('.dev.json').write_text(json.dumps(report,indent=2)+'\n')
    print('DEV',kind,seed,best,best_loss,learn,flush=True)


def test(panel,price,out):
    torch.set_num_threads(1);d=np.load(panel);x=tensor_data(d);idx=np.flatnonzero(d['partition']==2);y=d['y'][idx]
    result={};predictions={}
    for k in ('finance','brownian','lif','attention'):
        res=[]
        for seed in SEEDS:
            name=k+'-'+str(seed);pt=out/(name+'.pt');dev=json.loads(pt.with_suffix('.dev.json').read_bytes())
            assert hashlib.sha256(pt.read_bytes()).hexdigest()==dev['weights_sha256']
            m=Encoder(k,Boundary(json.loads(price.read_bytes())));m.load_state_dict(torch.load(pt,weights_only=True))
            row={}
            for mode in ('all','no_text','no_av'):
                h=predict(m,x,idx,mode);row[mode]=metrics(y,h);predictions[name+'_'+mode]=h
            res.append(row)
        result[k]=res
    np.savez_compressed(out/'test_predictions.npz',**predictions,y=y,videos=d['videos'][idx],keys=d['keys'][idx])
    (out/'test.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:np.mean([v['all']['mae'] for v in rows]) for k,rows in result.items()})


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for arg in ['panel','price','out']:a.add_argument(arg,type=Path)
    a.add_argument('stage',choices=['train','test']);a.add_argument('--kind',choices=['finance','brownian','lif','attention']);a.add_argument('--seed',type=int,choices=SEEDS)
    opt=a.parse_args()
    if opt.stage=='train':train(opt.panel,opt.price,opt.out,opt.kind,opt.seed)
    else:test(opt.panel,opt.price,opt.out)
