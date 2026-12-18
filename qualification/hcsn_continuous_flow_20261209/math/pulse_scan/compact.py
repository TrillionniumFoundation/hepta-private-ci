"""Analytic sparse fitting of ordered, restarted trajectory dictionaries."""
from pathlib import Path
import sys,os
import numpy as np
from scipy.spatial.distance import cdist
from scipy.linalg import solve
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pulse_scan.run import raw_data,regress,metrics,save,sha
def design(X,P,tab):
    for n in [8,4,2,1]:
        for start in range(0,8,n):
            p=y=h=m=d=0.
            for j in range(start,start+n):
                dx=X[:,None,j]-P[None,:,j]
                d=d+dx[:,:,0]**2+dx[:,:,1]**2
                dist=d/(2*(j+1-start))
                idx=dist*4096.
                i=np.minimum(idx.astype(int),16383)
                s=tab[i,:2]+(idx-i)[:,:,None]*(tab[i+1,:2]-tab[i,:2])
                py=p*y
                y,f=s[:,:,0],s[:,:,1]
                p=f*(1-p)
                h=h+p*(y-h)
                m=m+f*(py-m)+p*y
            yield np.stack([h,y,np.exp(-1.5*dist),m])
def smallbank(X,y,seed):
    rng=np.random.default_rng(seed)
    centers=[]
    for j in range(10):
        M=X[y==j].reshape(-1,16)
        C=M[rng.choice(len(M),2,replace=False)].copy()
        for i in range(8):
            assign=cdist(M,C,'sqeuclidean').argmin(1)
            C=np.stack([M[assign==k].mean(0) if np.any(assign==k) else C[k] for k in range(2)])
        centers.append(C)
    return np.array(centers).reshape(20,8,2)
def greedy(H,Y,k=140):
    Z=(H-H.mean(0))/H.std(0)
    Y=Y-Y.mean(0)
    G=Z.T@Z+.001*len(Z)*np.eye(Z.shape[1])
    B=Z.T@Y
    U=np.empty((k,len(G)))
    D=G.diagonal().copy()
    E=B.copy()
    avail=np.ones(len(D),bool)
    pick=[]
    err=[]
    gain=0.
    for j in range(k):
        scores=np.full(len(G),-1.)
        scores[avail]=(E[avail]**2).sum(1)/D[avail]
        c=scores.argmax()
        gain+=scores[c]
        v=(G[c]-U[:j,c]@U[:j])/np.sqrt(D[c])
        U[j]=v
        E-=v[:,None]*(E[c]/np.sqrt(D[c]))[None,:]
        D-=v*v
        avail[c]=False
        pick.append(int(c))
        if j in (0,19,139):
            g=(B[pick]*solve(G[np.ix_(pick,pick)],B[pick],assume_a='pos')).sum()
            err.append(float(abs(gain-g)/g))
            assert err[-1]<1e-10
    return np.array(pick),err
def main(data,bank,out):
    out.mkdir(exist_ok=False)
    A=np.load(bank)
    x,y,s=raw_data(data)
    X=x.reshape(-1,8,2)/50.-1.
    fit=s==0
    Y=2*np.eye(10)[y[fit]]-1
    log={};arrays={}
    for seed in [123,456,789]:
        for kind,P in [('small',smallbank(X[fit],y[fit],seed)),('large',A[str(seed)+'_proto'].reshape(140,8,2))]:
            if kind=='small':arrays[f'prototype_{seed}']=P
            H=np.lib.format.open_memmap(out/'bank.tmp','w+',dtype='float64',shape=(4,len(X),15,len(P)))
            for j in range(0,len(X),512):
                for t,r in enumerate(design(X[j:j+512],P,A['table'])):H[:,j:j+512,t]=r
            for i,arm in enumerate(('Flow','LastHX','RBF','Exact')):
                Z=H[i].reshape(len(X),-1)
                def score(feature,method,pick=None,err=None):
                    key=f'{seed}_{arm}_{method}'
                    W,b=regress(feature[fit],Y)
                    scores=feature@W+b
                    row=dict(seed=seed,arm=arm,method=method,floats=int(W.size+b.size+P.size),subset_error=err)
                    if pick is not None:
                        row['selected_by_level']=np.bincount(np.floor(np.log2(1+pick//len(P))).astype(int),minlength=4).tolist()
                        arrays[key+'_pick']=pick.astype('u2')
                    for j,n in enumerate(['fit','validation','public']):row[n]=metrics(scores[s==j],y[s==j])
                    arrays[key+'_W']=W;arrays[key+'_b']=b;arrays[key+'_pred']=scores.argmax(1).astype('u1')
                    log[key]=row
                if kind=='small':score(Z,'small')
                else:
                    score(Z[:,:140],'whole')
                    score(Z,'pyramid')
                    pick,error=greedy(Z[fit],Y)
                    score(Z[:,pick],'greedy',pick,error)
                print(seed,arm,kind,flush=True)
            del H,Z
            (out/'bank.tmp').unlink()
    np.savez_compressed(out/'COMPACT.npz',**arrays)
    save(out/'RESULT.json',dict(scores=log,source=sha(Path(__file__)),bank=sha(bank),weights=sha(out/'COMPACT.npz')))
if __name__=='__main__':
    os.sched_setaffinity(0,{3})
    with threadpool_limits(1):main(*map(Path,sys.argv[1:]))
