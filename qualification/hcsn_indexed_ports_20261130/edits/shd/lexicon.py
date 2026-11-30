"""Few-shot German speech transfer using English-only source encoders and direct target heads."""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
import zipfile
import numpy as np
from scipy.linalg import solve
import torch
from torch import nn
from torch.nn import functional as F
from supervised import Model,SEEDS
from strong import Attention,Recurrent

EDIT_SEEDS=(17,41,73,107)
DIGITS=np.eye(10)


class Raw(nn.Module):
    def __init__(self,mu,sd):
        super().__init__();self.register_buffer('original_mu',torch.from_numpy(mu.astype('f')));self.register_buffer('original_sd',torch.from_numpy(sd.astype('f')))
    def forward(self,x):
        obs=torch.expm1(x*self.original_sd+self.original_mu).round().clamp(min=0)
        feat=torch.stack([torch.log1p(obs),torch.sqrt(obs),(obs>0).to(obs)],-1)
        return feat.reshape(len(x),6,8,20,3).mean(2).reshape(len(x),360)


class Encoder(nn.Module):
    def __init__(self,kind,bank,imu,isd):
        super().__init__();self.kind=kind
        if kind=='raw':
            self.body=Raw(imu,isd);dim=360
        elif kind=='prices':
            d={'prices_'+k:v for k,v in [('w',np.zeros((360,20))),('b',np.zeros(20)),('mu',np.zeros(360)),('sd',np.ones(360))]}
            self.body=Model('prices',bank,d);self.body.classifier=nn.Identity();dim=360
        elif kind=='attention':
            self.body=Attention();self.body.head=nn.Identity();dim=16
        else:
            self.body=Recurrent();self.body.head=nn.Identity();dim=68
        self.dim=dim;self.head=nn.Linear(dim,10)
        self.register_buffer('mu',torch.zeros(dim));self.register_buffer('sd',torch.ones(dim))
    def encode(self,x):
        if self.kind=='raw':return self.body(x)
        if self.kind=='prices':return self.body(x)/5
        return self.body.encode(x)
    def forward(self,x):
        return 5*self.head((self.encode(x)-self.mu)/self.sd)


def batches(m,data):
    m.eval()
    with torch.no_grad():
        f=torch.cat([m.encode(x) for x in data.split(48)])
        score=5*m.head((f-m.mu)/m.sd)
    return f.double().numpy(),score.double().numpy()


def head(train,y,source,reg=1):
    # Fix units before target fitting, keep bias exempt, use the smaller primal or dual system.
    scale=np.maximum(source.std(0),1e-5)
    mean=train.mean(0);x=(train-mean)/scale
    target=DIGITS[y];b=target.mean(0);c=target-b
    if len(x)<x.shape[1]:
        w=x.T@solve(x@x.T+reg*np.eye(len(x)),c,assume_a='pos')
    else:
        w=solve(x.T@x+reg*np.eye(x.shape[1]),x.T@c,assume_a='pos')
    return mean,scale,w,b


def initialize(m,xe,y):
    f,_=batches(m,xe)
    mu,sd,w,b=head(f,y,f)
    scale=np.maximum(sd,.05)
    with torch.no_grad():
        m.mu.copy_(torch.from_numpy(mu));m.sd.copy_(torch.from_numpy(scale))
        m.head.weight.copy_(torch.from_numpy((w*(scale/sd)[:,None]).T))
        m.head.bias.copy_(torch.from_numpy(b))


def target_rows(saved,stage,source,train,target,label,truth,speaker,support,rows,preds):
    for mode,(src,tr,te) in {'native':(source[0],train[0],target[0]),'source_logits':(source[1],train[1],target[1])}.items():
        for es,allix in support.items():
            for shot in (1,4,16):
                ix=np.concatenate([v[:shot] for v in allix])
                for scale_from in ('english','support'):
                    st=perf_counter()
                    mu,scale,w,b=head(tr[ix],label[ix],src if scale_from=='english' else tr[ix])
                    elapsed=perf_counter()-st
                    pred=((te-mu)/scale@w+b).argmax(1)
                    key=f'{saved}_{stage}_{mode}_{es}_{shot}_{scale_from}'
                    rows[key]=dict(accuracy=float(np.mean(pred==truth)),subject={str(s):float(np.mean(pred[speaker==s]==truth[speaker==s])) for s in np.unique(speaker)},
                                   per_class=[float(np.mean(pred[truth==c]==c)) for c in range(10)],seconds=elapsed,dimension=len(scale))
                    preds[key]=pred.astype(np.uint8)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('bank',type=Path);ap.add_argument('arm',choices=('raw','prices','attention','adaptive'))
    a=ap.parse_args();torch.set_num_threads(1);root=a.root
    d=np.load(root/'panels.npz');bank=json.loads(a.bank.read_text());x=d['train_counts'];xx=d['test_counts'];tl=d['train_label'].astype(int);ye=d['test_label'].astype(int)
    speakers=d['test_speaker'];eng=tl<10;ger=~eng;held=np.isin(speakers,[4,5]);gh=held&(ye>=10);eh=held&(ye<10)
    raw=np.log1p(x[eng].astype(float));mu=raw.mean((0,1));sd=np.maximum(raw.std((0,1)),.05)
    def convert(x):
        return torch.tensor((np.log1p(x.astype(float))-mu)/sd,dtype=torch.float32)
    X=convert(x[eng]);G=convert(x[ger]);GE=convert(xx[gh]);EE=convert(xx[eh]);Y=tl[eng];Yt=torch.as_tensor(Y)
    supports={}
    for es in EDIT_SEEDS:
        rng=np.random.default_rng(es);supports[es]=[rng.permutation(np.flatnonzero(tl[ger]-10==c))[:16] for c in range(10)]
    rows={};preds={'labels':ye[gh]-10,'speakers':speakers[gh]};source_rows={};weights={}
    for seed in SEEDS:
        torch.manual_seed(seed);net=Encoder(a.arm,bank,mu,sd)
        t=perf_counter();initialize(net,X,Y);init_seconds=perf_counter()-t
        initial=copy.deepcopy(net);stream=np.random.default_rng(seed).integers(0,len(X),(192,32),dtype=np.int64)
        opt=torch.optim.Adam(net.parameters(),lr=.0025);st=perf_counter();net.train()
        for ix in stream:
            opt.zero_grad(set_to_none=True);loss=F.cross_entropy(net(X[ix]),Yt[ix]);loss.backward();nn.utils.clip_grad_norm_(net.parameters(),1);opt.step()
        fit_seconds=perf_counter()-st
        for stage,m in [('initial',initial),('trained',net)]:
            sr=batches(m,X);tr=batches(m,G);te=batches(m,GE);engtest=batches(m,EE)[1].argmax(1)
            source_rows[f'{seed}_{stage}']=dict(english_unseen_accuracy=float(np.mean(engtest==ye[eh])),initial_ridge_seconds=init_seconds,train_seconds=fit_seconds if stage=='trained' else 0.,parameters=sum(p.numel() for p in m.parameters()))
            out=io.BytesIO();torch.save(m.state_dict(),out);v=out.getvalue();weights[f'{seed}_{stage}.pt']=v
            target_rows(seed,stage,sr,tr,te,tl[ger]-10,ye[gh]-10,speakers[gh],supports,rows,preds)
        print(a.arm,seed,'done',flush=True)
    pre='lex_'+a.arm
    np.savez_compressed(root/(pre+'_pred.npz'),**preds)
    with zipfile.ZipFile(root/(pre+'_weights.zip'),'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)
    result=dict(n_source_training=int(eng.sum()),n_target_candidate=int(ger.sum()),n_source_test=int(eh.sum()),n_target_test=int(gh.sum()),source=source_rows,target=rows,
                source_train_speakers=np.unique(d['train_speaker'][eng]).tolist(),target_support_indices={str(es):[d['train_ids'][ger][q].tolist() for q in vals] for es,vals in supports.items()})
    (root/(pre+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
