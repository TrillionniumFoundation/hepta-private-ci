"""Construct only from the frozen synthetic law and the old guard. No latent labels."""
from pathlib import Path
import sys,json,hashlib
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(sys.argv[1]).resolve()),str(Path(sys.argv[1]).resolve().parent)]
import numpy as np
import clock_conditional as cc
import clock_bayes as by
from clock_fast import vectors
from clock_draw import draw,rows

def frame(x):
    f=vectors(x,bayes=False)
    old=np.where(f['hcsn_mix']>0,1,-1)
    lead=2*f['margins']-2*(f['memory'][:,:,0]-f['memory'][:,:,1])
    fee=8+8*np.all(old[:,None]*lead>0,axis=1)
    u,v=by._masses(x)
    P=u.sum(1);N=v.sum(1)
    yes=np.where(old>0,P,N)
    fix=(64*(P+N-2*yes)>fee*yes)&(old*x.sum(1)<=0)
    base=np.where(fix,-old,old)
    yes=np.where(base>0,P,N)
    can=(64*(P+N-2*yes)>fee*yes)&(base*x.sum(1)>0)
    return old,base,fee,can,u,v

import cc_field as ct

def allocate(row,k,budget,rng,reps=8):
    row=[x for x in row if x[1]<=budget]
    if not row:return []
    counts=np.repeat(np.array([x[0] for x in row]),reps,axis=0)
    parts=[]
    for j in range(3):
        rank=rng.random((len(counts),8)).argsort(axis=1)
        parts.append((1-2*(rank<counts[:,j,None])).astype('i1'))
    parts.append((1-2*(counts[:,3,None]>>np.arange(8)&1)).astype('i1'))
    sample=np.column_stack(parts)
    proxy=[]
    for start in range(0,len(sample),1024):
        old,base,fee,can,u,v=frame(sample[start:start+1024])
        a=u.sum(1);b=v.sum(1)
        proxy.append((b-a)/(b+a)*can)
    predicted=np.concatenate(proxy).reshape(len(row),reps).mean(1)
    scores=predicted*np.array([z[2]//z[1] for z in row],dtype='f8')
    chosen=[]
    for i in np.argsort(-scores,kind='stable'):
        if scores[i]<=0:break
        key,c,s,g=row[i]
        if budget>=c:
            chosen.append(ct.order32(key));budget-=c
    return chosen

def freeze(out):
    rng=np.random.default_rng(142)
    ids=[];levels=[]
    for n in (32,96):
        for k,row in enumerate(ct.partition(n)):
            part=ct.summary(n,k,row)
            if n==32:ids+=allocate(row,k,part['cap'],rng)
            else:levels.append(part['t'])
        print(n,len(ids),levels,flush=True)
    data=(json.dumps(dict(code32=sorted(ids),t96=levels),sort_keys=True,separators=(',',':'))+'\n').encode()
    (out/'cc_rules.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())
if __name__=='__main__':freeze(Path(sys.argv[2]))
