"""Prospective cross-sensor generalization of training-only hidden projection writes."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import time
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'native_runner'/'stage'))
import numpy as np
from scipy.linalg import solve
from scipy.special import logsumexp
import torch
from torch import nn
from torch.nn import functional as F
import study
from literal_fv import FinancialChannelFVNetwork
from prepare import sha

SEEDS=(71,137,263)
PORTS=('american_put','credit_loss','off')
BASES=('supervised','pca','random')
T,D,H,C=12,128,6,11


def jwrite(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def normalized_fit(x,y):
    x=x.astype(np.float64).reshape(len(x),-1)
    center=x.mean(0); scale=x.std(0).clip(1e-6,None)
    z=(x-center)/scale
    target=np.eye(C)[y];offset=target.mean(0)
    target-=offset; zoff=z.mean(0); z-=zoff
    count=len(x)
    if z.shape[1]>count:
        gram=z@z.T
        gram.flat[::count+1]+=.001*count
        slope=z.T@solve(gram,target,assume_a='pos')
    else:
        gram=z.T@z
        gram.flat[::len(gram)+1]+=.001*count
        slope=solve(gram,z.T@target,assume_a='pos')
    return dict(center=center,scale=scale,weight=slope,offset=offset-zoff@slope)


def predict_linear(x,h):
    return (x.reshape(len(x),-1)-h['center'])/h['scale']@h['weight']+h['offset']


def signs(x):
    return x*np.where(x[np.argmax(abs(x),axis=0),np.arange(x.shape[1])]<0,-1,1)


def bases(x,h,seed):
    frames=x.reshape(-1,D).astype(np.float64)
    coeff=(h['weight']/h['scale'][:,None]).reshape(T,D,C).transpose(1,0,2).reshape(D,T*C)
    u=np.linalg.svd(coeff,full_matrices=False)[0]
    v=np.linalg.svd(frames-frames.mean(0),full_matrices=False)[2].T
    q=np.linalg.qr(np.random.default_rng(seed).standard_normal((D,H)),mode='reduced')[0]
    return dict(supervised=signs(u[:,:H]),pca=signs(v[:,:H]),random=signs(q))


class Physical(nn.Module):
    def __init__(self,port):
        super().__init__()
        self.enc=FinancialChannelFVNetwork(D,H,C,layers=2,risk_channel=port,atoms=4,dt=.25,dtype=torch.float32)
        self.enc.head=nn.Identity()
        self.head=nn.Linear(T*4*H,C,dtype=torch.float64)
        self.register_buffer('center',torch.zeros(T*4*H,dtype=torch.float64))
        self.register_buffer('scale',torch.ones(T*4*H,dtype=torch.float64))

    def feature(self,x):
        z,_=self.enc(x.transpose(0,1).contiguous())
        return z.transpose(0,1).flatten(1)

    def forward(self,x):
        return self.head((self.feature(x).double()-self.center)/self.scale)


def direct(port,basis,train,labels,fit_head=True):
    model=Physical(port)
    with torch.no_grad():
        coords=train.numpy().reshape(-1,D).astype(np.float64)@basis
        scale=coords.std(0).clip(1e-6,None)
        first,upper=model.enc.cells
        first.input_projection.weight.copy_(torch.tensor(.6*basis.T/scale[:,None]))
        first.input_projection.bias.copy_(torch.tensor(-.6*coords.mean(0)/scale))
        upper.input_projection.weight.copy_(torch.eye(H)/upper.log_wall_gain)
        upper.input_projection.bias.zero_()
        for cell in model.enc.cells:
            cell.recurrent.weight.copy_(.1*torch.eye(H));cell.flow_feedback.fill_(.25);cell.force_logits.fill_(-1.5)
        z=torch.cat([model.feature(b) for b in train.split(128)]).double().numpy()
        if fit_head:
            head=normalized_fit(z,labels.numpy())
            model.center.copy_(torch.tensor(head['center']));model.scale.copy_(torch.tensor(head['scale']))
            model.head.weight.copy_(torch.tensor(head['weight'].T));model.head.bias.copy_(torch.tensor(head['offset']))
        else:
            model.center.copy_(torch.tensor(z.mean(0)));model.scale.copy_(torch.tensor(z.std(0).clip(1e-6,None)))
            model.head.weight.zero_();model.head.bias.zero_()
    return model


def task_forward(model,kind,x):
    if kind in ('lif','attention'):
        return study.output(model,kind,x)
    return model(x)


def batch_scores(model,kind,x):
    with torch.no_grad():return torch.cat([task_forward(model,kind,b) for b in x.split(128)]).double().numpy()


def stats(a,y,u):
    h=a.argmax(1)==y
    nll=(logsumexp(a,axis=1)-a[np.arange(len(y)),y])
    by={str(s):float(h[u==s].mean()) for s in np.unique(u)}
    return {'rows':len(y),'accuracy':float(h.mean()),'nll':float(nll.mean()),'by_subject':by,
            'balanced_accuracy':float(np.mean(list(by.values())))}


def load_split(folder,split):
    z,meta=study.check_dataset(folder,split)
    return z['X'],z['y'],z['u'],meta


def fit(src,out):
    X,y,u,m=load_split(src,'train')
    out.mkdir(parents=True,exist_ok=False)
    train=~np.isin(u,(5,12,19)); dev=~train
    x=X[train]; center=x.mean(axis=(0,1),dtype=np.float64); scale=x.astype(np.float64).std(axis=(0,1)).clip(1e-6,None)
    def norm(a):return torch.from_numpy(((a-center)/scale).astype(np.float32))
    xt=norm(X[train]);xd=norm(X[dev]);yt=torch.tensor(y[train],dtype=torch.long);yd=y[dev]
    np.savez(out/'norm.npz',center=center,scale=scale)
    results={}
    for seed in SEEDS:
        base=out/str(seed);base.mkdir()
        torch.manual_seed(seed)
        start=time.perf_counter();teach=normalized_fit(xt.numpy(),yt.numpy());basis=bases(xt.numpy(),teach,seed)
        teacher_clock=time.perf_counter()-start
        np.savez(base/'teacher.npz',**teach);np.savez(base/'bases.npz',**basis)
        records={'teacher':{'dev':stats(predict_linear(xd.numpy(),teach),yd,u[dev]),'fit_seconds':teacher_clock,'type':'linear'}}
        for b in BASES:
            t=time.perf_counter()
            h=normalized_fit(xt.numpy()@basis[b],yt.numpy());np.savez(base/(b+'_linear.npz'),**h)
            records[b+'_linear']={'dev':stats(predict_linear(xd.numpy()@basis[b],h),yd,u[dev]),'fit_seconds':time.perf_counter()-t,'type':'linear'}
        plan=[(b,port) for b in BASES for port in (PORTS if b=='supervised' else ('american_put',))]
        for b,port in plan:
            t=time.perf_counter();name=b+'_'+port
            model=direct(port,basis[b],xt,yt)
            torch.save(model.state_dict(),base/(name+'.pt'))
            fit_s=time.perf_counter()-t
            records[name]={'dev':stats(batch_scores(model,name,xd),yd,u[dev]),'fit_seconds':fit_s,'type':'direct','port':port}
        for name in ('bp','hybrid','lif','attention'):
            t=time.perf_counter();torch.manual_seed(seed)
            if name in ('bp','hybrid'):
                model=direct('american_put',basis['random' if name=='bp' else 'supervised'],xt,yt,fit_head=name=='hybrid')
            else:
                model=study.model_for(name,seed)
            opt=torch.optim.Adam(model.parameters(),lr=.003 if name in ('bp','hybrid') else .008)
            gen=np.random.default_rng(seed+11000);steps=0
            for _ in range(4):
                order=gen.permutation(len(xt))
                for pos in range(0,len(xt),24):
                    idx=order[pos:pos+24];opt.zero_grad(set_to_none=True)
                    F.cross_entropy(task_forward(model,name,xt[idx]),yt[idx]).backward()
                    if name in ('bp','hybrid'):nn.utils.clip_grad_norm_(model.parameters(),1,error_if_nonfinite=True)
                    opt.step();steps+=1
            torch.save(model.state_dict(),base/(name+'.pt'))
            fit_s=time.perf_counter()-t
            records[name]={'dev':stats(batch_scores(model,name,xd),yd,u[dev]),'fit_seconds':fit_s,'type':'trained','steps':steps,'port':'american_put'}
            print('fit',seed,name,records[name]['dev']['balanced_accuracy'],flush=True)
        results[str(seed)]=records
    seal={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
    jwrite(out/'seal.json',{'train_subjects':np.unique(u[train]).tolist(),'train_clips':int(train.sum()),'dev_subjects':np.unique(u[dev]).tolist(),'dev_clips':int(dev.sum()),'source':m,'weights':seal,'arm_development':results,'protocol_sha256':sha(HERE/'PROTOCOL.md')})


def score(src,out):
    seal=json.loads((out/'seal.json').read_text())
    for path,expected in seal['weights'].items():
        if sha(out/path)!=expected: raise ValueError(path)
    X,y,u,m=load_split(src,'test')
    assert set(u)=={24,25,26,27,28,29} and not set(u)&set(seal['train_subjects']+seal['dev_subjects'])
    with np.load(out/'norm.npz') as norm:
        x=torch.from_numpy(((X-norm['center'])/norm['scale']).astype(np.float32))
    results={};all_logits={'y':y,'subject':u}
    for seed in SEEDS:
        base=out/str(seed);terms={};basis=np.load(base/'bases.npz')
        for name,record in seal['arm_development'][str(seed)].items():
            if record['type']=='linear':
                design=x.numpy() if name=='teacher' else x.numpy()@basis[name.replace('_linear','')]
                with np.load(base/(name+'.npz')) as head:
                    logits=predict_linear(design,head)
            else:
                model=study.model_for(name,seed) if name in ('lif','attention') else Physical(record['port'])
                model.load_state_dict(torch.load(base/(name+'.pt'),weights_only=True))
                logits=batch_scores(model,name,x)
            terms[name]=stats(logits,y,u);all_logits[f'{seed}_{name}']=logits
        results[str(seed)]=terms
    means={n:{k:float(np.mean([v[n][k] for v in results.values()])) for k in ('balanced_accuracy','accuracy','nll')} for n in terms}
    subjects=[str(s) for s in sorted(set(u))]
    avg={name:np.mean([[v[name]['by_subject'][s] for s in subjects] for v in results.values()],axis=0) for name in terms}
    comp={}
    for n in ('supervised_credit_loss','supervised_off','lif','attention','teacher'):
        d=avg['supervised_american_put']-avg[n];signs_=np.array(list(itertools.product([-1,1],repeat=6)))
        prob=float(np.mean(abs((signs_*d).mean(axis=1))>=abs(d.mean())-1e-12))
        comp[n]={'deltas':d.tolist(),'mean':float(d.mean()),'p':prob}
    adj=0
    for i,n in enumerate(sorted(comp,key=lambda n:comp[n]['p'])):
        adj=max(adj,min(1.,(5-i)*comp[n]['p']));comp[n]['holm_p']=adj
    np.savez_compressed(out/'held_logits.npz',**all_logits)
    jwrite(out/'scores.json',{'source':m,'seeds':list(SEEDS),'held_subjects':subjects,'means':means,'primary':comp,'per_seed':results,'held_logits_sha256':sha(out/'held_logits.npz')})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('op',choices=['fit','score']);p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    (fit if a.op=='fit' else score)(a.data,a.out)
