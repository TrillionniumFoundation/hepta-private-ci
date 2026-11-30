"""Forward profile gradient for the true 420 physical drives; it contracts label residuals without a reverse tape."""
import json
from pathlib import Path
import numpy as np
from tangent import get_panel,features
from generative import suff,covariance,scorers


def gradient(x,y,mix,table,obs,mu,sd,w,b,full_features=None):
    f=features(x,mix,table,obs) if full_features is None else full_features
    residual=(f-mu)/sd@w+b-y;head=(w/sd[:,None]).T
    full=np.zeros_like(mix);dtable=np.diff(table,axis=0)
    for i in range(0,len(x),32):
        xx=x[i:i+32];n=len(xx)
        e=(residual[i:i+n]@head).reshape(n,6,20,3)
        u=np.concatenate((xx,np.ones((n,48,1))),axis=-1)
        v=np.tanh(u@mix.T);loc=32*(v+1.);ix=np.minimum(loc.astype(np.intp),63)
        s=np.zeros((n,20,1,6));s[...,2]=1
        ds=np.zeros((n,20,21,6))
        for t in range(48):
            jj=ix[:,t];dk=dtable[jj];K=table[jj]+(loc[:,t]-jj)[...,None,None]*dk
            q=32*(1-v[:,t]**2)[:,:,None]*u[:,t,None,:]
            ds=ds@K+q[...,None]*(s@dk)
            s=s@K
            if t%8==0:mass=ds.copy()
            else:mass+=ds
            if t%8==7:
                kernel=mass@obs
                full+=np.einsum('bcif,bcf->ci',kernel,e[:,t//8],optimize=True)/8
    return full*(2/len(y))


def subject_panel(root,bankpath,arm,speaker):
    if speaker is None:return get_panel(root,bankpath,arm)
    d=np.load(root/'panels.npz');ss=d['train_speaker'];active=ss!=speaker
    if not active.any() or active.all():raise ValueError(speaker)
    raw=np.log1p(d['train_counts'].astype(float));mu=raw[active].mean((0,1));sd=np.maximum(raw[active].std((0,1)),.05)
    x=(raw-mu)/sd;yy=d['train_label'].astype(int);Y=np.eye(20)[yy[active]]
    bank=json.loads(bankpath.read_text());table=np.array(bank['table']);obs=np.array(bank['features'][int(arm=='moments')])
    return x[active],x[~active],Y,yy[~active],ss[~active],bank,table,obs,np.c_[np.eye(20),np.zeros(20)]


def raw_control(root,speaker):
    d=np.load(root/'panels.npz');x=d['train_counts'];s=d['train_speaker'];y=d['train_label'].astype(int)
    train=s!=speaker
    f=np.stack([np.log1p(x.astype(float)),np.sqrt(x.astype(float)),(x>0).astype(float)],axis=-1).reshape(len(x),6,8,20,3).mean(2).reshape(len(x),360)
    mu=f[train].mean(0);sd=np.maximum(f[train].std(0),1e-5);v=(f-mu)/sd;M,N,S=suff(v[train],y[train],range(20))
    pred=scorers(M,N,covariance(S,N.sum()),v[~train])['lda'].argmax(1)
    return pred
