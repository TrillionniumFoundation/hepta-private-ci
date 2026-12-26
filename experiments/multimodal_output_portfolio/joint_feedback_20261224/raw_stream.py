"""Online four-stream encoder study. Train and score numerical targets only."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time
import zipfile

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from lazy_check import load_model
from prepare import BANK, BANK_JSON, bound, write, dump
from saved import check, decode, quality
from residual import text_options
from switch import phase
from analyze import TRAIN, EVAL

def packet(z, row, side):
    values = tuple(decode(m,bound(z.read(p['name']),p['sha256']))
                   for m,p in enumerate(row[side]))
    check(len(values)==4 and values[0] and values[0].isascii(), "text domain")
    return values


def raw_input(items):
    def arr(m, shape):
        return torch.tensor(np.stack([r[m] for r in items]),dtype=torch.float32).reshape(-1,*shape)
    t = torch.tensor([list(r[0])+[256]*(64-len(r[0])) for r in items])
    im = arr(1,(32,32,3)).permute(0,3,1,2)/255.
    au = arr(2,(1,16000))/32768.
    vi = arr(3,(4,32,32,3)).permute(0,1,4,2,3)/255.
    return t, im, au, vi


def check_inputs(rows):
    t,im,a,v=rows
    check((t==95).any(1).all().item(),"at least one unknown")
    check((im[:,:,8:24,8:24]==128/255.).all().item(),"center")
    check((a[:,:,4000:12000]==0.).all().item(),"gap")
    check((v[:,1:3]==128/255.).all().item(),"frames")


def audio_stat(a):
    # Measurement of existing signal energy, no waveform synthesis.
    return torch.log10(1.+1000*a.square().mean(-1).sqrt())/3.


def anchors(x):
    t,im,a,v=x
    left,right = v[:,0],v[:,3]
    mid = .5*(left+right)
    w = torch.arange(1,17,dtype=im.dtype)[None,None,:,None]/17.
    slab = im.clone()
    slab[:,:,8:24,8:24]=.5*((1-w)*im[:,:,7:8,8:24]+w*im[:,:,24:25,8:24]
        +(1-w.transpose(-1,-2))*im[:,:,8:24,7:8]+w.transpose(-1,-2)*im[:,:,8:24,24:25])
    proposals = torch.stack([slab,mid,left,right],dim=1)
    def interp(l,r):
        return torch.stack([(2*l+r)/3,(l+2*r)/3],dim=1)
    frame = torch.stack([interp(left,right),torch.stack((left,right),1),
                         torch.stack((slab,slab),1),torch.stack((mid,mid),1)],dim=1)
    z = a[:,0].reshape(-1,16,1000)
    energy = audio_stat(z)
    w = torch.arange(1,9,dtype=im.dtype)[None,:]/9
    au = torch.stack([(1-w)*energy[:,3:4]+w*energy[:,12:13],
                      (.5*(energy[:,:4].mean(-1,True)+energy[:,12:].mean(-1,True))).expand(-1,8),
                      energy[:,:4].repeat(1,2),energy[:,12:].repeat(1,2)],dim=1)
    return proposals[:,:, :,8:24,8:24],au,frame


def truth(y):
    t,im,a,v=y
    return t, im[:,:,8:24,8:24], audio_stat(a[:,0,4000:12000].reshape(-1,8,1000)), v[:,1:3]


def featurize_text(tokens):
    # Only the visible neighbors, no reference or ID.
    pad = F.pad(tokens,(2,2),value=256)
    return torch.stack([pad[:,j:j+64] for j in (0,1,3,4)],dim=-1)


class Streams(nn.Module):
    def __init__(self):
        super().__init__()
        self.text = nn.Sequential(nn.Embedding(257,12,padding_idx=256),nn.Flatten(1),
                                  nn.Linear(64*12,24),nn.Tanh())
        def frame(cin):
            return nn.Sequential(nn.Conv2d(cin,12,5,stride=3),nn.SiLU(),
                  nn.Conv2d(12,8,3,stride=2),nn.SiLU(),nn.Flatten(1),nn.Linear(8*4*4,24),nn.Tanh())
        self.image = frame(3)
        self.audio = nn.Sequential(nn.Conv1d(1,8,40,40),nn.SiLU(),nn.Conv1d(8,8,10,10),
                                   nn.SiLU(),nn.Flatten(1),nn.Linear(320,24),nn.Tanh())
        self.video = frame(12)

    def forward(self,t,im,a,v):
        return torch.stack((self.text(t),self.image(2*im-1),self.audio(8*a),
                            self.video(2*v.flatten(1,2)-1)),dim=1)


class RawModel(nn.Module):
    def __init__(self,body):
        super().__init__()
        self.streams = Streams()
        self.stem = nn.Linear(96,16)
        self.b0 = nn.Parameter(body['bias_0'].detach().clone())
        self.b1 = nn.Parameter(body['bias_1'].detach().clone())
        self.u1 = nn.Parameter(body['U_1'].detach().clone())
        self.exposures = nn.Linear(16,12)
        self.bytes = nn.Embedding(257,12,padding_idx=256)
        self.text_head = nn.Sequential(nn.Linear(48+16,40),nn.Tanh(),nn.Linear(40,128))

    def latent(self,x,use_phase,mask=None):
        raw = self.streams(*x)
        h = self.stem((raw if mask is None else raw*mask).flatten(1)).tanh()
        if use_phase:
            return phase(torch,h,self.b0,self.u1,self.b1,steps=4)
        # Preserve the 24 physical parameter slots and the 16-dimensional state.
        w,v=h.double().reshape(-1,2,4,2).unbind(1)
        u = w+(self.b0-.8675)[None,:,None]
        r = v+(self.b1-.8675)[None,:,None]+self.u1@u
        return torch.stack((u,r),1).flatten(1).float()

    def forward(self,x,bases,use_phase,mask=None):
        h = self.latent(x,use_phase,mask)
        local=self.bytes(featurize_text(x[0])).flatten(-2)
        logits=self.text_head(torch.cat((local,h[:,None].expand(-1,64,-1)),-1))
        allocation = self.exposures(h).reshape(-1,3,4).softmax(-1)
        media = tuple(torch.einsum('nk,nk...->n...',allocation[:,i],z) for i,z in enumerate(bases))
        return logits, *media


def measure_score(x,y,proposed,soft=False):
    t,im,a,v=proposed
    mask=x[0]==95
    length=(x[0]!=256).sum(1)
    if soft:
        correct=t.softmax(-1).gather(-1,y[0].clamp_max(127).unsqueeze(-1)).squeeze(-1)
        text=1-((1-correct)*mask).sum(1)/length
    else:
        text=1-((t!=y[0])&mask).sum(1)/length
    scores=[text.double()]
    for pred,target in zip((im,a,v),y[1:],strict=True):
        diff=pred.double()-target.double()
        scores.append(1-diff.square().flatten(1).mean(1))
    return torch.stack(scores,1)


def utility(score):
    gross=score.sum(1)/8+score.amin(1)/2
    return math.log(len(gross))-torch.logsumexp(-gross,0)


def discrete(x,proposal):
    logits,im,a,v=proposal
    # Each text is a fixed-length completion, valid printable ASCII only.
    t=torch.where(x[0]==95,logits[:,:,32:127].argmax(-1)+32,x[0])
    return t,(255*im).round()/255.,a,(255*v).round()/255.


def checksum(weights):
    h=hashlib.sha256()
    for name, value in sorted(weights.items()):
        h.update(name.encode()+b'\0')
        h.update(value.detach().cpu().numpy().tobytes())
    return h.hexdigest()


def fit(model,arm,x,bases,y,steps):
    ph=arm!='plain'
    if arm=='frozen':
        model.streams.requires_grad_(False)
    params = [p for p in model.parameters() if p.requires_grad]
    init = {n:p.detach().clone() for n,p in model.named_parameters()}
    optimizer = torch.optim.Adam(params,lr=.003,foreach=False)
    grads={}
    history=[]
    start=time.perf_counter()
    for step in range(steps):
        optimizer.zero_grad(set_to_none=True)
        proposal=model(x,bases,ph)
        ce=utility(measure_score(x,y,proposal,True))
        mask=x[0]==95
        # A common auxiliary loss is declared separately from the CE criterion.
        ll=F.cross_entropy(proposal[0][mask],y[0][mask])
        loss=-ce+.02*ll
        loss.backward()
        for name,tensor in model.named_parameters():
            if tensor.requires_grad:
                check(tensor.grad is not None and bool(torch.isfinite(tensor.grad).all()),"grad")
                part=name.split('.')[1] if name.startswith('streams.') else name.split('.')[0]
                grads[part]=max(grads.get(part,0.),tensor.grad.double().norm().item())
        torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
        optimizer.step()
        with torch.no_grad():
            model.b0.clamp_(-4.,4.)
            model.b1.clamp_(-4.,4.)
            model.u1.clamp_(-1.,1.)
        if step in (0,steps//2-1,steps-1):
            history.append([step+1,float(ce.detach()),float(ll.detach())])
    changes={}
    for name,tensor in model.named_parameters():
        part=name.split('.')[1] if name.startswith('streams.') else name.split('.')[0]
        changes[part]=changes.get(part,0)+int((tensor!=init[name]).sum().item())
    for name in ('text','image','audio','video'):
        check((changes[name]>0)==(arm!='frozen'),"stream update")
    return dict(seconds=time.perf_counter()-start,active=sum(p.numel() for p in params),
                changes=changes,grad_max=grads,history=history,
                before=checksum(init),after=checksum(model.state_dict()))


def dictionary(x,y):
    words=[bytes(int(t) for t in row if t!=256) for row in y[0]]
    t=x[0].clone()
    for j,row in enumerate(t):
        draft=bytes(int(v) for v in row if v!=256)
        w=text_options(draft,words)[0][2]
        check(len(w)==len(draft) and w.isascii(),"length")
        t[j,:len(w)]=torch.tensor(list(w))
    return t


def fixed_weights(bases,y):
    from scipy.optimize import minimize
    mats=[]
    for z,t in zip(bases,y[1:],strict=True):
        d=(z.double()-t.double()[:,None]).flatten(2)
        mats.append(((d@d.transpose(-1,-2))/d.shape[-1]).mean(0).numpy())
    def solve(h):
        r=minimize(lambda a:a@h@a,np.ones(4)/4,jac=lambda a:2*h@a,
            bounds=[(0.,1.)]*4,constraints={'type':'eq','fun':lambda a:a.sum()-1,
            'jac':lambda a:np.ones(4)},method='SLSQP',options={'ftol':1e-13,'maxiter':500})
        check(r.success and abs(r.x.sum()-1)<1e-9,'simplex')
        g=2*h@r.x
        return r.x,float(r.x@g-g.min())
    w,gap=zip(*(solve(h) for h in mats))
    return torch.tensor(np.stack(w),dtype=torch.float32),max(gap)


def mix(text,bases,w):
    im,a,v=(torch.einsum('k,nk...->n...',weights,z) for z,weights in zip(bases,w,strict=True))
    return text,(255*im).round()/255.,a,(255*v).round()/255.


def cut(rows,who):
    return tuple(r[list(who)] for r in rows)


def compare(x,y,forecasts,who):
    loc=cut(x,who)
    check((loc[0][loc[0]!=95]==y[0][loc[0]!=95]).all().item(),"known text")
    scores={k:measure_score(loc,y,cut(v,who)) for k,v in forecasts.items()}
    rec={}
    for name,s in scores.items():
        t,im,a,v=cut(forecasts[name],who)
        check(all(torch.isfinite(r).all() for r in (im,a,v)),"finite")
        check((t[loc[0]!=95]==loc[0][loc[0]!=95]).all().item(),"changed visible")
        u=s.sum(1)/8+s.amin(1)/2
        old=scores["static"]
        oth=old.sum(1)/8+old.amin(1)/2
        rec[name]=dict(ce=float(utility(s)),mean=s.mean(0).tolist(),
          wins_vs_static=int((u>oth).sum()),losses_vs_static=int((u<oth).sum()),
          delta_vs_static=float(utility(s)-utility(old)),
          missing_accuracy=float((t[loc[0]==95]==y[0][loc[0]==95]).double().mean()))
    return rec


def run(case,bank,out,original=None,steps=40,seeds=(112,113,114)):
    os.umask(0o077)
    out.mkdir(mode=0o700)
    start=time.perf_counter()
    init,_,guard=load_model(case,out,original)
    info=dict(dataset=BANK,steps=steps,seeds=seeds,fits={})
    bound(bank.read_bytes(),BANK)
    z=zipfile.ZipFile(bank)
    rows=json.loads(bound(z.read('BANK_MANIFEST.json'),BANK_JSON))['packets']
    check([p['split'] for p in rows]==['eval']*8+['train']*8,"split")
    x=raw_input([packet(z,row,'inputs') for row in rows])
    check_inputs(x)
    def targets(who):
        return truth(raw_input([packet(z,rows[i],'targets') for i in who]))
    y=targets(TRAIN)
    bases=anchors(x)
    xt,bt=cut(x,TRAIN),cut(bases,TRAIN)
    w,gap=fixed_weights(bt,y)
    d=dictionary(x,y)
    forecasts={'static':mix(d,bases,w),'equal':mix(d,bases,torch.full((3,4),.25))}
    info['simplex_gap']=gap
    know={}
    for seed in seeds:
        for arm in ('plain','frozen','phase'):
            torch.manual_seed(seed)
            model=RawModel(init[1])
            tag=arm+'_'+str(seed)
            r=fit(model,arm,xt,bt,y,steps)
            if seed in know:
                check(know[seed]==r['before'],"initial mismatch")
            know[seed]=r['before']
            info['fits'][tag]=r
            raw=out/(tag+'.pt')
            with raw.open('xb') as f:
                torch.save(model.state_dict(),f)
            restored=RawModel(init[1])
            restored.load_state_dict(torch.load(raw,weights_only=True,map_location='cpu'))
            check(checksum(restored.state_dict())==r['after'],"restore")
            with torch.no_grad():
                prediction=discrete(x,restored(x,bases,arm!='plain'))
                check(all(torch.equal(u,v) for u,v in zip(prediction,
                        discrete(x,model(x,bases,arm!='plain')))),"prediction")
                forecasts[tag]=prediction
                forecasts[tag+'_dictionary']=(d,*prediction[1:])
                if arm=='phase':
                    for k in range(4):
                        mask=torch.ones((1,4,1))
                        mask[:,k]=0.
                        forecasts[tag+'_drop'+str(k)]=discrete(x,restored(x,bases,True,mask))
            print(tag,r['history'][-1],flush=True)
    guard()
    check(all(not t.requires_grad for row in forecasts.values() for t in row),"detached")
    seal=checksum({k+'.'+str(i):p for k,r in forecasts.items() for i,p in enumerate(r)})
    write(out/'seal.json',dump(dict(outputs=seal,weights={k:r['after'] for k,r in info['fits'].items()})))
    info['output_seal']=seal
    info['secs_until_eval']=time.perf_counter()-start
    info['train']=compare(x,y,forecasts,TRAIN)
    info['evaluation']=compare(x,targets(EVAL),forecasts,EVAL)
    info['seconds']=time.perf_counter()-start
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('case','bank','out','result'):
        p.add_argument(n,type=Path)
    p.add_argument('--original',type=Path)
    a=p.parse_args()
    info=run(a.case,a.bank,a.out,a.original)
    with a.result.open('x') as f:
        print(json.dumps(info,indent=2,sort_keys=True,allow_nan=False),file=f)
