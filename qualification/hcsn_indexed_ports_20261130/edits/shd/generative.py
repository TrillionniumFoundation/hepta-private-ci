"""Closed-form label-only Gaussian edits plus attainable/actual open-competition thresholds."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import numpy as np
from scipy.linalg import cho_factor,cho_solve,cholesky
import torch
from lexicon import Encoder,batches,EDIT_SEEDS,SEEDS


def suff(x,y,ids):
    means=np.stack([x[y==k].mean(0) for k in ids]);n=np.array([np.sum(y==k) for k in ids])
    residual=np.concatenate([x[y==k]-m for k,m in zip(ids,means)])
    return means,n,residual.T@residual


def covariance(scatter,n):
    E=scatter/n;p=len(E);mu=np.trace(E)/p;a=np.mean(E**2)
    den=(n+1)*(a-mu**2/p);s=1 if den==0 else min(1,(a+mu**2)/den)
    return (1-s)*E+s*mu*np.eye(p)


def scorers(m,ns,S,xx):
    L=cho_factor(S);w=cho_solve(L,m.T)
    common=xx@w-.5*(m.T*w).sum(0)
    r=np.sum(xx*cho_solve(L,xx.T).T,axis=1)
    f=1+1/ns
    return {'lda':common,'predictive':(common-.5*r[:,None])/f-.5*xx.shape[1]*np.log(f)}


def offset(joint,labels,initial,tolerance):
    old=joint[:,:10];correct=old.argmax(1)==labels
    floor=int(np.ceil((initial-tolerance)*len(labels)-1e-10))
    if correct.sum()<floor:return None
    margin=old.max(1)-joint[:,10:].max(1)
    return float(np.nextafter(np.sort(margin[correct])[-max(1,floor)],-np.inf))


def report(j,yy,ss,base,delta):
    # Ties retain the earlier English label class.
    pred=np.where(j[:,:10].max(1)>=j[:,10:].max(1)+delta,j[:,:10].argmax(1),10+j[:,10:].argmax(1));old=yy<10
    out={'old':float(np.mean(pred[old]==yy[old])),'new':float(np.mean(pred[~old]==yy[~old])),
         'base':base,'delta':delta,'pooled':float(np.mean(pred==yy)),
         'old_restricted':float(np.mean(j[old,:10].argmax(1)==yy[old])),
         'new_restricted':float(np.mean(10+j[~old,10:].argmax(1)==yy[~old]))}
    out['subjects']={str(v):[float(np.mean(pred[old&(ss==v)]==yy[old&(ss==v)])),float(np.mean(pred[(~old)&(ss==v)]==yy[(~old)&(ss==v)]))] for v in (4,5)}
    return out,pred


def process(eng,ger,held,Y,G,TY,TS,indices,storage,predictions,prefix):
    mean=eng.mean(0);sd=np.maximum(eng.std(0),.05)
    e=(eng-mean)/sd;g=(ger-mean)/sd;h=(held-mean)/sd
    M,N,S=suff(e,Y,range(10));V=covariance(S,N.sum());d=e.shape[1]
    rng=np.random.default_rng(81306);sy=np.repeat(np.arange(10),256)
    syn=M[sy]+rng.normal(size=(len(sy),d))@cholesky(V,lower=True).T
    bx=np.vstack([h[TY<10],syn]);bas=scorers(M,N,V,bx);num_old=int((TY<10).sum())
    base={method:float(np.mean(a[:num_old].argmax(1)==TY[TY<10])) for method,a in bas.items()}
    synthetic_base={method:float(np.mean(a[num_old:].argmax(1)==sy)) for method,a in bas.items()}
    for seed,ix in indices.items():
        x=g[ix];y=G[ix]
        t=perf_counter()
        ne,nn,ss=suff(x,y,range(10,20));new_M=np.r_[M,ne];new_N=np.r_[N,nn]
        shared=covariance(S+ss,new_N.sum());fit=perf_counter()-t
        out=scorers(new_M,new_N,shared,np.vstack([h,syn]))
        for mode,val in out.items():
            scores,synthetic=val[:len(h)],val[len(h):]
            calibr=offset(synthetic,sy,synthetic_base[mode],.01)
            oracle=offset(scores[TY<10],TY[TY<10],base[mode],.02)
            for condition,delta in [('ordinary',0.),('synthetic',calibr if calibr is not None else 0.),('oracle',oracle)]:
                key=f'{prefix}/{seed}/{mode}/{condition}'
                if delta is None:
                    storage[key]={'oracle_feasible_old':False,'base':base[mode]};continue
                ans,p=report(scores,TY,TS,base[mode],delta)
                ans.update(synthetic_feasible_old=calibr is not None,oracle_feasible_old=oracle is not None,
                           old_synthetic_baseline=synthetic_base[mode],stats_update_seconds=fit)
                storage[key]=ans;predictions[key]=p.astype('u1')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('bank',type=Path);ap.add_argument('arm');a=ap.parse_args()
    root=a.root;torch.set_num_threads(1);d=np.load(root/'panels.npz');x=d['train_counts'];y=d['train_label'].astype(int);eng=y<10
    logs=np.log1p(x[eng].astype(float));mu=logs.mean((0,1));sd=np.maximum(logs.std((0,1)),.05)
    convert=lambda x:torch.as_tensor((np.log1p(x.astype(float))-mu)/sd,dtype=torch.float32)
    old=convert(x[eng]);ger=convert(x[~eng]);idx=np.isin(d['test_speaker'],[4,5]);held=convert(d['test_counts'][idx])
    ty=d['test_label'][idx].astype(int);sub=d['test_speaker'][idx];bank=json.loads(a.bank.read_text())
    indices={}
    for ed in EDIT_SEEDS:
        rng=np.random.default_rng(ed);indices[ed]=np.concatenate([rng.permutation(np.flatnonzero(y[~eng]==c))[:16] for c in range(10,20)])
    storage={};pred={'label':ty,'speaker':sub}
    with ZipFile(root/f'lex_{a.arm}_weights.zip') as bundle:
        for seed in SEEDS:
            torch.manual_seed(seed);net=Encoder(a.arm,bank,mu,sd)
            net.load_state_dict(torch.load(io.BytesIO(bundle.read(f'{seed}_trained.pt')),map_location='cpu',weights_only=True))
            E=batches(net,old);G=batches(net,ger);T=batches(net,held)
            for j,space in enumerate(('native','source_logits')):
                process(E[j],G[j],T[j],y[eng],y[~eng],ty,sub,indices,storage,pred,f'{seed}/{space}')
    (root/f'gen_{a.arm}.json').write_text(json.dumps(storage,separators=(',',':'),allow_nan=False)+'\n')
    np.savez_compressed(root/f'gen_{a.arm}_pred.npz',**pred)


if __name__=='__main__':main()
