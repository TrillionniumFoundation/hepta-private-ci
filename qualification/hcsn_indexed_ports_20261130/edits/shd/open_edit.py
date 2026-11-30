"""Rank-constrained and sufficient-statistic bilingual head edits with no old-example update path."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import numpy as np
from scipy.linalg import solve,cho_factor,cho_solve
import torch
from lexicon import Encoder,batches,EDIT_SEEDS,SEEDS


def projection_information(k):
    _,s,vt=np.linalg.svd(k,full_matrices=False)
    numerical_rank=int(np.sum(s>s[0]*1e-10))
    keep95=int(np.searchsorted(np.cumsum(s*s),.95*np.sum(s*s))+1)
    return {'exact':vt[numerical_rank:].T,'approximate':vt[keep95:].T},numerical_rank,keep95


def update(regularized,cross,w0,X,Y,lam,bases,cholesky):
    t=perf_counter()
    full=solve(regularized+lam*(X.T@X),cross+lam*(X.T@Y),assume_a='pos')
    used=perf_counter()-t
    t=perf_counter()
    gain=cho_solve(cholesky,X.T)
    small=X@gain+np.eye(len(X))/lam
    lowrank=w0+gain@solve(small,Y-X@w0,assume_a='pos')
    lowsec=perf_counter()-t
    result={'updated':(full,used),'woodbury':(lowrank,lowsec),'new_columns':(np.c_[w0[:,:10],full[:,10:]],used)}
    for name,p in bases.items():
        t=perf_counter()
        if not p.shape[1]:
            adjusted=w0.copy()
        else:
            K=X@p;target=Y-X@w0
            if K.shape[1]<len(K):
                d=solve(K.T@K+np.eye(K.shape[1])/lam,K.T@target,assume_a='pos')
            else:
                d=K.T@solve(K@K.T+np.eye(len(K))/lam,target,assume_a='pos')
            adjusted=w0+p@d
        result[name]=(adjusted,perf_counter()-t)
    return result


def one_space(features,English,Ger,Etest,ytrain,yger,ytest,hold_s,ids,arm,seed,space):
    Xo=English;mu=Xo.mean(0);sd=np.maximum(Xo.std(0),.05)
    def convert(v):return np.c_[(v-mu)/sd,np.ones(len(v))]
    Xo=convert(Xo);G=convert(Ger);T=convert(Etest);Y=np.eye(20)[ytrain]
    penalty=np.eye(Xo.shape[1]);penalty[-1,-1]=0
    gram=Xo.T@Xo;R=gram+penalty;B=Xo.T@Y;W0=solve(R,B,assume_a='pos')
    st=perf_counter();ch=cho_factor(R);chol_time=perf_counter()-st
    bases,nrank,k95=projection_information(Xo);old=ytest<10;pre=T@W0;prepred=pre.argmax(1)
    results={};held_predictions={}
    for es,idx in ids.items():
        for shot in (1,4,16):
            take=np.concatenate([v[:shot] for v in idx]);new=G[take];N=np.eye(20)[yger[take]]
            lam=len(Xo)/len(take)
            matrices=update(R,B,W0,new,N,lam,bases,ch)
            # Independent raw replay, intentionally has different data access from update().
            t=perf_counter()
            pair=np.vstack([Xo,np.sqrt(lam)*new]);yy=np.vstack([Y,np.sqrt(lam)*N])
            reference=solve(pair.T@pair+penalty,pair.T@yy,assume_a='pos')
            replay_time=perf_counter()-t
            exact=matrices['updated'][0]
            assert np.max(abs(T@(matrices['woodbury'][0]-exact)))<1e-7
            residual=float(np.max(abs(T@(exact-reference))))
            assert residual<1e-7
            for method,(W,t) in matrices.items():
                yhat=T@W;pred=yhat.argmax(1)
                delta=W-W0;drift=Xo@delta
                rows={'old_open':float(np.mean(pred[old]==ytest[old])),'german_open':float(np.mean(pred[~old]==ytest[~old])),
                       'old_restricted':float(np.mean(yhat[old,:10].argmax(1)==ytest[old])),
                       'german_restricted':float(np.mean(yhat[~old,10:].argmax(1)+10==ytest[~old])),
                       'open_score':float(np.mean(pred==ytest)),'old_open_class_changed':float(np.mean(pred[old]!=prepred[old])),
                       'old_train_rms_all_scores':float(np.sqrt(np.mean(drift**2))),
                       'old_train_max_all_scores':float(np.max(abs(drift))),
                       'old_train_max_original_ten_scores':float(np.max(abs(drift[:,:10]))),
                       'update_seconds':t,'reference_replay_seconds':replay_time,'initial_cholesky_seconds':chol_time,'replay_score_error':residual,'dimension':Xo.shape[1],
                       'key_rank':nrank,'exact_edit_dimensions':bases['exact'].shape[1],
                       'approximate_edit_dimensions':bases['approximate'].shape[1],
                       'initial_old_open':float(np.mean(prepred[old]==ytest[old]))}
                rows['balanced_languages']=(rows['old_open']+rows['german_open'])/2
                rows['subjects']={}
                for ss in (4,5):
                    scope=hold_s==ss
                    rows['subjects'][str(ss)]=[float(np.mean(pred[scope&old]==ytest[scope&old])),
                                              float(np.mean(pred[scope&~old]==ytest[scope&~old]))]
                if method=='exact':
                    assert rows['old_train_max_all_scores']<1e-6
                if method=='new_columns':
                    assert rows['old_train_max_original_ten_scores']==0
                key=f'{seed}/{space}/{es}/{shot}/{method}'
                results[key]=rows;held_predictions[key]=pred.astype('u1')
    return results,held_predictions


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('bank',type=Path);ap.add_argument('arm');a=ap.parse_args()
    root=a.root;torch.set_num_threads(1)
    d=np.load(root/'panels.npz');train=d['train_counts'];y=d['train_label'].astype(int);eng=y<10
    logs=np.log1p(train[eng].astype(float));mu=logs.mean((0,1));sd=np.maximum(logs.std((0,1)),.05)
    to_t=lambda x:torch.as_tensor((np.log1p(x.astype(float))-mu)/sd,dtype=torch.float32)
    X=to_t(train[eng]);G=to_t(train[~eng]);hold=np.isin(d['test_speaker'],[4,5]);T=to_t(d['test_counts'][hold])
    ty=d['test_label'][hold].astype(int);ts=d['test_speaker'][hold]
    supports={}
    for es in EDIT_SEEDS:
        rng=np.random.default_rng(es);supports[es]=[rng.permutation(np.flatnonzero(y[~eng]==i))[:16] for i in range(10,20)]
    bank=json.loads(a.bank.read_text());out={};pred={'label':ty,'speaker':ts}
    with ZipFile(root/f'lex_{a.arm}_weights.zip') as z:
        for seed in SEEDS:
            torch.manual_seed(seed);m=Encoder(a.arm,bank,mu,sd)
            m.load_state_dict(torch.load(io.BytesIO(z.read(f'{seed}_trained.pt')),map_location='cpu',weights_only=True))
            e=batches(m,X);g=batches(m,G);t=batches(m,T)
            for j,space in enumerate(('native','source_logits')):
                r,p=one_space(None,e[j],g[j],t[j],y[eng],y[~eng],ty,ts,supports,a.arm,seed,space)
                out.update(r);pred.update(p)
    (root/f'open_{a.arm}.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    np.savez_compressed(root/f'open_{a.arm}_pred.npz',**pred)


if __name__=='__main__':
    main()
