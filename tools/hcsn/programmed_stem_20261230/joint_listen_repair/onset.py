"""Intrinsic vowel and onset evidence without recording length or leading silence."""
import numpy as np
from edges import HZ


def longest(mask):
    padded=np.r_[False,mask,False]
    return int(np.diff(np.flatnonzero(padded[1:]!=padded[:-1]))[::2].max(initial=0))


def info(spec,cut=2600,edge=.08):
    p,_=spec
    high=p[:,HZ>=cut].sum(1)
    low=p[:,HZ<cut].sum(1)
    vowel=p[:,(HZ>=200)&(HZ<1400)].sum(1)
    peak=max(1.e-12,vowel.max())
    pos=np.flatnonzero(vowel>=edge*peak)
    if not len(pos):return np.zeros(19)
    first,last=pos[0],pos[-1]
    def side(h,l):
        ratio=h/(1.e-12+h+l)
        # Test both continuum and count features. Truncate to observed time only.
        return [longest((h>t)&(ratio>q))for t in (.00005,.0002)for q in (.35,.45,.55,.65)]
    v=vowel[first:last+1]/peak
    d=[np.minimum(v/.1,1).sum(), np.minimum(v/.25,1).sum(), v.sum()]
    left=slice(max(0,first-20),first)
    right=slice(last+1,last+21)
    return np.array(d+side(high[left],low[left])+side(high[right],low[right]))


def report(waves,y,z=None,variant=2600):
    from edges import analyse
    m=np.stack([info(analyse(w),variant)for w in waves])
    for k in (6,8):
        x=m[y==k]
        print(k,'rows',len(x),'q',np.round(np.quantile(x,[.1,.5,.9],axis=0),2).tolist(),flush=True)
        if z is not None:
            s=z[y==k]
            keep=s.argmax(1)==6
            idx=(-s).argsort(1).argsort(1)[keep,8]
            print('rank8 if top6',np.bincount(idx,minlength=10).tolist(),flush=True)
            print('left',np.bincount(x[keep,4].astype(int),minlength=11).tolist(),flush=True)
    return m


def test(m,y,z):
    rank=(-z).argsort(1).argsort(1)
    rows=(rank[:,6]==0)
    out=[]
    for d in (0,8,10,12,14):
        for k in [4,5,8,9]:
            for r in [1,2,4]:
                keep=rows&(m[:,k]<3)&(m[:,0]>=d)&(rank[:,8]<=r)
                win=int(np.count_nonzero(keep&(y==8)))
                loss=int(np.count_nonzero(keep&(y==6)))
                out.append([win-2*loss,win,loss,d,k,r])
    print('diagnostics',sorted(out,reverse=True)[:6],flush=True)
    for d,k,r in [(0,4,2),(0,5,2),(10,4,2),(12,4,2),(14,4,2),(0,5,1)]:
        keep=rows&(m[:,k]<3)&(m[:,0]>=d)&(rank[:,8]<=r)
        print('rule',d,k,r,np.bincount(y[keep],minlength=10).tolist(),flush=True)
