"""Train-only alternative optimizers for the same profiled SHD physical encoder."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
from scipy.linalg import solve
import torch
from torch import nn
from tangent import (get_panel,features,fit_head,normal_system,save_state,scores,SEEDS,Model)
from generative import suff,covariance,scorers


def normalize(f,mu,sd):return (f-mu)/sd


def loss(f,mu,sd,w,b,y):return float((np.square(normalize(f,mu,sd)@w+b-y).sum()+np.square(w).sum())/len(y))


def score_methods(f,ft,mu,sd,w,b,y,yt,sp):
    t=perf_counter();x=normalize(f,mu,sd);xx=normalize(ft,mu,sd)
    r=(xx@w+b).argmax(1)
    M,N,S=suff(x,y.argmax(1),range(20));V=covariance(S,N.sum())
    o=scorers(M,N,V,xx)['lda'].argmax(1)
    return {'ridge':scores(r,yt,sp),'oas':scores(o,yt,sp),'aux_score_seconds':perf_counter()-t},r,o


def reverse_gradient(x,y,mix,table,obs,mu,sd,w,b):
    """Envelope gradient with the conditional head fixed at its training optimum."""
    W=torch.tensor(mix,requires_grad=True);K=torch.as_tensor(table);slope=K.diff(dim=0)
    O=torch.as_tensor(obs);norm=torch.as_tensor(mu);scale=torch.as_tensor(sd);ww=torch.as_tensor(w);bb=torch.as_tensor(b)
    for i in range(0,len(x),32):
        xx=torch.as_tensor(x[i:i+32]);yy=torch.as_tensor(y[i:i+32]);n=len(xx)
        z=32*(1+torch.tanh(xx@W[:,:20].T+W[:,20]));ix=z.long().clamp(0,63)
        kernels=K[ix]+(z-ix)[...,None,None]*slope[ix]
        state=torch.zeros((n,20,1,6),dtype=torch.float64);state[...,2]=1;seq=[]
        for tr in kernels.unbind(1):
            state=state@tr;seq.append((state@O).squeeze(-2))
        f=torch.stack(seq,1).reshape(n,6,8,20,3).mean(2).reshape(n,360)
        (( ((f-norm)/scale@ww+bb-yy)**2).sum()/len(y)).backward()
    return W.grad.numpy().copy()


def lbfgs(gradient,pairs):
    g=gradient.ravel().copy()
    if not pairs:return -g
    alphas=[]
    for s,y,rho in reversed(pairs):
        a=rho*(s@g);alphas.append(a);g-=a*y
    s,y,_=pairs[-1];g*=s@y/(y@y)
    for (s,y,rho),a in zip(pairs,reversed(alphas)):g+=s*(a-rho*(y@g))
    return -g


def render(q,rows,preds,weights,extra):
    key='tplus_'+q.arm+'_'+q.mode
    (q.root/(key+'.json')).write_text(json.dumps({'rows':rows,**extra},indent=2,allow_nan=False)+'\n')
    np.savez_compressed(q.root/(key+'_pred.npz'),**preds)
    with ZipFile(q.root/(key+'_weights.zip'),'w',ZIP_DEFLATED) as z:
        for name,pay in weights.items():z.writestr(name,pay)


def run(q):
    torch.set_num_threads(1)
    t=perf_counter();x,test,y,yt,sp,bank,table,obs,init=get_panel(q.root,q.bank,q.arm);panel=perf_counter()-t
    t=perf_counter();ft0=features(x,init,table,obs);mu=ft0.mean(0);sd=np.maximum(ft0.std(0),1e-5)
    w0,b0=fit_head(ft0,y,mu,sd);setup=perf_counter()-t
    rows={};preds={'truth':yt,'speaker':sp};weights={};history={}
    seeds=SEEDS if q.mode in ('partition','adam025','adam075') else (0,)
    for seed in seeds:
        mix=init.copy();ft=ft0.copy();w=w0.copy();b=b0.copy();total=setup
        if q.mode.startswith('adam'):
            rate={'adam025':.00025,'adam075':.00075}[q.mode]
            d={q.arm+'_mu':mu,q.arm+'_sd':sd,q.arm+'_w':w,q.arm+'_b':b}
            torch.manual_seed(seed);m=Model(q.arm,bank,d)
            with torch.no_grad():
                m.scale.copy_(torch.tensor(sd));m.classifier.weight.copy_(torch.tensor(w.T));m.classifier.bias.copy_(torch.tensor(b))
            X=torch.tensor(x,dtype=torch.float32);Y=torch.tensor(y,dtype=torch.float32);Z=torch.tensor(test,dtype=torch.float32)
            op=torch.optim.Adam(m.parameters(),lr=rate)
            stream=np.random.default_rng(seed).integers(0,len(y),(192,32),dtype=np.int64)
            t=perf_counter()
            for ix in stream:
                op.zero_grad(set_to_none=True);u=m(X[ix])/5
                objective=(u-Y[ix]).square().sum(1).mean()+m.classifier.weight.square().sum()/len(y)
                objective.backward();nn.utils.clip_grad_norm_(m.parameters(),1);op.step()
            total+=perf_counter()-t
            with torch.no_grad():pred=torch.cat([m(a).argmax(1) for a in Z.split(32)]).numpy()
            key=str(seed);rows[key]={'scores':scores(pred,yt,sp),'fit_seconds':total,'lr':rate}
            preds[key]=pred.astype('u1');s=io.BytesIO();torch.save(m.state_dict(),s);weights[key+'.pt']=s.getvalue()
            continue
        rng=np.random.default_rng(seed);fcs=[[] for _ in range(4)]
        for k in range(20):
            p=np.array_split(rng.permutation(np.flatnonzero(y.argmax(1)==k)),4)
            for j in range(4):fcs[j].extend(p[j].tolist())
        fcs=[np.array(a) for a in fcs]
        assert len(np.unique(np.concatenate(fcs)))==len(x)
        lastg=None;lastmix=None;pairs=[];hist=[]
        for it in range(5):
            if it in (0,1,2,4):
                testft=features(test,mix,table,obs)
                record,r,o=score_methods(ft,testft,mu,sd,w,b,y,yt,sp)
                key=f'{seed}_{it}';rows[key]={**record,'fit_seconds':total,'train_objective':loss(ft,mu,sd,w,b,y)}
                preds[key+'_ridge']=r.astype('u1');preds[key+'_oas']=o.astype('u1')
                save_state(weights,key,mix=mix,w=w,b=b,mu=mu,sd=sd)
            if it==4:break
            t=perf_counter()
            if q.mode=='partition':
                ix=fcs[it];direction,_,_=normal_system(x[ix],y[ix],mix,table,obs,mu,sd,w,b)
                alphas=(1.,.5,.25,0.)
            else:
                g=reverse_gradient(x,y,mix,table,obs,mu,sd,w,b);flat=g.ravel()
                if lastg is not None:
                    dx=(mix-lastmix).ravel();dg=flat-lastg;dot=float(dx@dg)
                    if dot>1e-12:pairs.append((dx.copy(),dg.copy(),1/dot));pairs=pairs[-4:]
                if q.mode=='steep':direction=-flat
                elif q.mode=='lbfgs':direction=lbfgs(flat,pairs)
                else:raise ValueError(q.mode)
                if direction@flat>=0:direction=-flat
                direction=(.5*direction/np.linalg.norm(direction)).reshape(20,21)
                lastg=flat.copy();lastmix=mix.copy()
                alphas=tuple(.5**i for i in range(8))+(0.,)
            base=loss(ft,mu,sd,w,b,y)
            for alpha in alphas:
                candidate=mix+alpha*direction
                new_f=features(x,candidate,table,obs) if alpha else ft
                if loss(new_f,mu,sd,w,b,y)<=base+1e-10 or alpha==0.:break
            mix=candidate;ft=new_f;w,b=fit_head(ft,y,mu,sd);total+=perf_counter()-t
            hist.append({'cycle':it+1,'alpha':alpha,'step':float(np.linalg.norm(alpha*direction))})
        history[str(seed)]=hist
    if q.mode=='existing':
        raise ValueError('unused')
    render(q,rows,preds,weights,{'panel_seconds':panel,'init_seconds':setup,'history':history})


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('bank',type=Path)
    a.add_argument('arm');a.add_argument('mode',choices=('partition','steep','lbfgs','adam025','adam075'))
    run(a.parse_args())
