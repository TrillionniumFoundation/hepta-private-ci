"""Development features only. No qualification sample is used to choose parameters."""
import numpy as np
from clock_draw import save,draw,rows,sha
from clock_fast import vectors
def summarize(z):
    return {k:int(np.sum((z[k]>0)==(z['truth']>0)))for k in ('hcsn_mix','ewma_mix','unknown_bayes','last','majority')}
def make(rng,count):
    data=draw(rng,count)
    z={}
    for n in [32,96]:
        ids,x=rows(data,n)
        if not len(ids):continue
        loc=(2*ids[:,None]+np.arange(2)).ravel()
        p=vectors(x,history=True)
        trace=p.pop('trace')
        for lag in (1,2,4,8,16,24):
            p['old'+str(lag)]=trace[:,n-lag]
        p['length']=np.full(len(x),n,'i4')
        p['truth']=np.stack([data[3][ids],-data[3][ids]],1).reshape(-1)
        for k,v in p.items():
            if k not in z:z[k]=np.zeros((2*count,*v.shape[1:]),v.dtype)
            z[k][loc]=v
    return z
def build(d):
    rng=np.random.default_rng(3248102758619)
    agg=[]
    for i in range(16):
        z=make(rng,1024)
        print(i,summarize(z),flush=True)
        agg.append(z)
    allz={k:np.concatenate([z[k]for z in agg])for k in agg[0]}
    p=d/'dev.npz'
    with p.open('xb')as f:np.savez(f,**allz)
    save(d,'dev.json',dict(count=len(allz['truth']),hit=summarize(allz),file=sha(p.read_bytes()),
         arrays={k:sha(v.tobytes())for k,v in allz.items()}))
