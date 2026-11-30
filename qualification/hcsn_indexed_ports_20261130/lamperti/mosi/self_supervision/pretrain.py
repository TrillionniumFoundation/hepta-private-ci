"""Masked-modality self-supervision on complete real MOSI utterances and separate frozen probes."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent));sys.path.insert(0,str(here.parent.parent/'retrieval'))
sys.path.insert(0,str(here.parents[2]/'network'))
try:import encoder as enc
except ImportError:import mosi_model as enc
from native_credit import NativeReceiver

KINDS=('native','brownian','lif','attention')
MODES=('word','audio','face')
CHECKS=(90,180,360)

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def baseline(data,train):
    ids=np.arange(64)[None,:]<data['length'][train,None]
    tok=data['text'][train][ids]
    count=np.bincount(tok,minlength=1024)+.5
    prior=count/count.sum()
    means=[];scale=[float(-np.log(prior[tok]).mean())]
    for k in ['audio','face']:
        values=data[k][train][ids].astype('f8');m=values.mean(0);means.append(m)
        scale.append(float(np.mean((values-m)**2)))
    return prior,means,np.array(scale)

class Masked(nn.Module):
    def __init__(self,kind,table,original):
        super().__init__();self.kind=kind
        self.core=enc.Encoder('finance' if kind=='native' else kind,enc.Boundary(original))
        del self.core.head
        if kind=='native':
            r=NativeReceiver(table,'native')
            c=r.tails(np.linspace(.07,.76,8193));center=r.tails(.38)
            for layer in self.core.layers:
                layer.cdf.copy_(torch.tensor(c,dtype=layer.cdf.dtype))
                layer.center.copy_(torch.tensor(center,dtype=layer.center.dtype))
        self.head=nn.ModuleList([nn.Linear(32,n) for n in (1024,74,35)])
    def hidden(self,batch,drop):
        tok,a,v,l=batch;m=int(l.max());tok,a,v=tok[:,:m],a[:,:m],v[:,:m]
        mask=torch.arange(m)[None,:]<l[:,None];base=self.core
        z=[base.word(tok),base.audio(a),base.face(v)]
        if drop is not None:z[drop]=torch.zeros_like(z[drop])
        h=base.fuse(torch.cat(z,-1))*mask[:,:,None]
        if self.kind=='attention':
            h=h+base.position[:m];causal=torch.ones((m,m),dtype=torch.bool).triu(1)
            for layer in base.layers:h=layer(h,src_mask=causal,src_key_padding_mask=~mask)
        else:
            for layer in base.layers:h=layer(h,mask)
        return h,mask,(tok,a,v)
    def error(self,batch,drop):
        h,mask,targets=self.hidden(batch,drop);pred=self.head[drop](h)
        if drop==0:
            e=F.cross_entropy(pred.transpose(1,2),targets[0],reduction='none')
        else:e=(pred-targets[drop]).square().mean(-1)
        return (e*mask).sum(1),mask.sum(1)
    def features(self,batch):
        h,mask,_,=self.hidden(batch,None);l=batch[-1]
        return torch.cat([(h*mask[:,:,None]).sum(1)/l[:,None],h[torch.arange(len(h)),l-1]],-1)

def per_utterance(net,x,ids):
    net.eval();pieces=[]
    with torch.no_grad():
        for group in np.array_split(ids,int(np.ceil(len(ids)/32))):
            b=enc.subset(x,group);vals=[net.error(b,j) for j in range(3)]
            pieces.append(torch.stack([v[0] for v in vals]+[vals[0][1]],1).numpy().astype('f8'))
    return np.vstack(pieces)
def vectors(net,x,ids):
    net.eval()
    with torch.no_grad():
        return np.vstack([net.features(enc.subset(x,g)).numpy() for g in np.array_split(ids,int(np.ceil(len(ids)/32)))]).astype('f8')

def basic_eval(matrix,norm):
    scores=matrix[:,:3].sum(0)/matrix[:,3].sum()
    return dict(frame_count=int(matrix[:,3].sum()),word_nats=float(scores[0]),audio_MSE=float(scores[1]),face_MSE=float(scores[2]),
                relative_mean=float(np.mean(scores/norm)))

def fit(args):
    t=time.perf_counter();torch.set_num_threads(1);torch.manual_seed(args.seed)
    d=np.load(args.panel);x=enc.tensor_data(d);train=np.flatnonzero(d['partition']==0);valid=np.flatnonzero(d['partition']==1)
    net=Masked(args.kind,json.loads(args.price.read_bytes()),json.loads(args.shared.read_bytes()))
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    _,_,norm=baseline(d,train)
    batch=np.random.default_rng(args.seed).choice(train,size=(360,24),replace=True)
    best=None;steps=[];training=0.;scoring=0.
    for i,group in enumerate(batch,1):
        tick=time.perf_counter();j=(i-1)%3;net.train();opt.zero_grad(set_to_none=True)
        tot,n=net.error(enc.subset(x,group),j);loss=(tot.sum()/n.sum())/norm[j];loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();training+=time.perf_counter()-tick
        if i in CHECKS:
            tick=time.perf_counter();row=basic_eval(per_utterance(net,x,valid),norm);row['step']=i;steps.append(row)
            if best is None or row['relative_mean']<best[0]:best=(row['relative_mean'],i,deepcopy(net.state_dict()))
            scoring+=time.perf_counter()-tick
    path=args.out/f'{args.kind}-{args.seed}.pt';torch.save(best[2],path)
    rec=dict(kind=args.kind,seed=args.seed,selected_step=best[1],valid=steps,norm=norm.tolist(),
        train_subjects=len(np.unique(d['videos'][train])),train_utterances=len(train),train_aligned_tokens=int(d['length'][train].sum()),
        batch_sha256=hashlib.sha256(batch.astype('<i8').tobytes()).hexdigest(),optimizer_s=training,selection_s=scoring,
        total_s=time.perf_counter()-t,weights_sha256=digest(path),parameters=sum(p.numel() for p in net.parameters()))
    path.with_suffix('.dev.json').write_text(json.dumps(rec,indent=2)+'\n')

def load(args,trained):
    torch.manual_seed(args.seed);torch.set_num_threads(1)
    net=Masked(args.kind,json.loads(args.price.read_bytes()),json.loads(args.shared.read_bytes()))
    if trained:
        checkpoint=args.out/f'{args.kind}-{args.seed}.pt'
        dev=json.loads(checkpoint.with_suffix('.dev.json').read_bytes())
        if digest(checkpoint)!=dev['weights_sha256']:raise ValueError('selected checkpoint does not match its seal')
        net.load_state_dict(torch.load(checkpoint,weights_only=True))
    return net

def probe(args):
    d=np.load(args.panel);x=enc.tensor_data(d);y=d['y'].astype('f8')
    fit=np.flatnonzero(d['partition']==0);val=np.flatnonzero(d['partition']==1)
    results={};ws={}
    for name,trained in [('random',False),('pretrained',True)]:
        net=load(args,trained);h=vectors(net,x,fit);g=vectors(net,x,val)
        mean=h.mean(0);sd=np.maximum(h.std(0),1e-8);h=(h-mean)/sd;g=(g-mean)/sd
        target=y[fit];offset=target.mean()
        u,s,vt=np.linalg.svd(h,full_matrices=False);ut=u.T@(target-offset);opts=[];best=None
        for alpha in [.1,1.,10.,100.,1000.]:
            w=vt.T@(s*ut/(s*s+alpha));pr=g@w+offset
            loss=float(np.mean(abs(pr-y[val])));opts.append([alpha,loss])
            if best is None or loss<best[0]:best=(loss,alpha,w.copy())
        results[name]=dict(validation=opts,selected=best[1],mae=best[0])
        ws[name+'_w']=best[2]/sd;ws[name+'_b']=np.array([offset-mean@(best[2]/sd)])
    file=args.out/f'{args.kind}-{args.seed}.probe.npz';np.savez_compressed(file,**ws)
    (args.out/f'{args.kind}-{args.seed}.probe.json').write_text(json.dumps(dict(results=results,weights_sha256=digest(file)),indent=2)+'\n')

def test(args):
    d=np.load(args.panel);x=enc.tensor_data(d);idx=np.flatnonzero(d['partition']==2);y=d['y'][idx]
    result={};pred={'y':y,'videos':d['videos'][idx],'keys':d['keys'][idx]}
    path=args.out/f'{args.kind}-{args.seed}.probe.npz'
    verify=json.loads(path.with_suffix('.json').read_bytes());assert digest(path)==verify['weights_sha256']
    with np.load(path) as saved:
        for k,trained in [('pretrained',True),('random',False)]:
            net=load(args,trained);h=vectors(net,x,idx);score=h@saved[k+'_w']+saved[k+'_b']
            pred[k]=score;result[k]=enc.metrics(y,score)
            if trained:pred['masked_errors']=per_utterance(net,x,idx)
    ids=np.flatnonzero(d['partition']==0);prior,means,norm=baseline(d,ids)
    length=x[-1][idx].numpy();mask=np.arange(64)[None,:]<length[:,None]
    sums=[(-np.log(prior[x[0][idx].numpy()])*mask).sum(1)]
    for values,mu in zip(x[1:3],means):
        frame_mse=np.square(values[idx].numpy()-mu).mean(-1)
        sums.append((frame_mse*mask).sum(1))
    pred['constant_errors']=np.column_stack([*sums,length])
    result['masked']=basic_eval(pred['masked_errors'],norm);result['constant']=basic_eval(pred['constant_errors'],norm)
    np.savez_compressed(args.out/f'{args.kind}-{args.seed}.held.npz',**pred)
    (args.out/f'{args.kind}-{args.seed}.test.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    for field in ['panel','price','shared','out']:a.add_argument(field,type=Path)
    a.add_argument('kind',choices=KINDS);a.add_argument('seed',type=int);a.add_argument('stage',choices=['fit','probe','test'])
    args=a.parse_args();args.out.mkdir(exist_ok=True,parents=True);{'fit':fit,'probe':probe,'test':test}[args.stage](args)
