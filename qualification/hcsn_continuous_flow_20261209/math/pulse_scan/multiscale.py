"""Temporal restarts and dyadic readouts on a frozen trajectory dictionary."""
import sys,json,hashlib,os
import numpy as np
from pathlib import Path
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pulse_scan.run import raw_data,regress,metrics,sha,save,centers
def blocks(X,P,tab,n):
    nrow,ncol=len(X),len(P)
    d=h=p=0.
    for i in range(n):
        dx=X[:,None,i]-P[None,:,i]
        d=d+dx[:,:,0]**2+dx[:,:,1]**2
        dist=d/(2*(i+1))
        assert 0<=dist.min() and dist.max()<=4
        idx=dist*4096
        j=np.minimum(idx.astype(int),16383)
        v=tab[j]+(idx-j)[:,:,None]*(tab[j+1]-tab[j])
        y,f,u,a=np.moveaxis(v,2,0)
        if i==0:h=hn=g=p=q=0.
        p=f*(1-p)
        q=a*(1-q)
        h=h+p*(y-h)
        hn=hn+f*(y-hn)
        g=g+q*(u-g)
    if n==1:assert np.array_equal(h,hn)
    return np.stack([h,hn,g,y,np.exp(-1.5*dist)])
def main(root,bank,out):
    out.mkdir(exist_ok=False)
    A=np.load(bank)
    x,y,s=raw_data(root)
    X=x.reshape(-1,8,2)/50.-1.
    fit=s==0
    scores={}
    arrays={}
    worst=0.
    for seed in [123,456,789]:
        P=centers(x[fit]/50.-1.,y[fit],seed)
        assert np.array_equal(P,A[str(seed)+'_proto'])
        P=P.reshape(140,8,2)
        channels=['Flow','NoWait','Gate','LastHX','RBF']
        for n in (8,4,2,1):
            H=np.lib.format.open_memmap(out/f'matrix{n}.npy','w+',dtype='f8',shape=(5,len(X),8//n,140))
            for i in range(0,8,n):
                for k in range(0,len(X),256):
                    H[:,k:k+256,i//n]=blocks(X[k:k+256,i:i+n],P[:,i:i+n],A['table'],n)
            H.flush()
            del H
        for channel,name in enumerate(channels):
            parts=[]
            for n in (8,4,2,1,0):
                if n:
                    h=np.load(out/f'matrix{n}.npy',mmap_mode='r')[channel]
                    parts.append(h.reshape(len(X),-1))
                    experiments={f'{8//n}ordered':parts[-1]}
                    if n!=8:experiments[f'{8//n}mean']=h.mean(1)
                else:
                    # Concatenation by sample blocks using a dual matrix-free path is unnecessary at this scale.
                    experiments={'pyramid':np.hstack(parts)}
                for label,features in experiments.items():
                    z=name+'_'+str(seed)+'_'+label
                    W,b=regress(features[fit],2*np.eye(10)[y[fit]]-1.)
                    pred=features@W+b
                    if n==8:
                        err=abs(pred-A[name+'_'+str(seed)+'_score']).max()
                        assert err<1e-9,err
                        worst=max(worst,err)
                    arrays[z+'_pred']=pred.argmax(1).astype('u1')
                    arrays[z+'_W']=W
                    arrays[z+'_b']=b
                    r=dict(coeff=int(W.size+b.size+P.size),arm=name,seed=seed,variant=label)
                    for j,nm in enumerate(('fit','validation','public')):r[nm]=metrics(pred[s==j],y[s==j])
                    scores[z]=r
                del features,experiments
            print(seed,name,flush=True)
            del parts,h
        for n in (8,4,2,1):(out/f'matrix{n}.npy').unlink()
    np.savez_compressed(out/'multiscale.npz',**arrays)
    save(out/'RESULT.json',dict(scores=scores,replay=worst,source=sha(Path(__file__)),bank=sha(bank),weights=sha(out/'multiscale.npz')))
if __name__=='__main__':
    os.sched_setaffinity(0,{3})
    with threadpool_limits(limits=1): main(*map(Path,sys.argv[1:]))

