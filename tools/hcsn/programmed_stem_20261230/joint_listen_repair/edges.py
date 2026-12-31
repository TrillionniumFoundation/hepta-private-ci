"""Physically motivated edge diagnostics. Input is one mono word, never metadata."""
import numpy as np

WIN=np.hanning(200)
HZ=np.arange(129)*8000./256

def analyse(w):
    u=w.astype('f8')
    u-=u.mean()
    u=np.pad(u,(0,(-(len(u)-200))%80))
    v=np.lib.stride_tricks.sliding_window_view(u,200)[::80]
    p=abs(np.fft.rfft(v*WIN,n=256))**2
    p[:,HZ<125]=0
    peak=np.maximum(1.e-12,p.sum(1).max())
    p/=peak
    floor=np.percentile(p,12,axis=0)
    return p,floor


def features(spec,edge=.08,band=2600,trim=.01,floor_factor=1.,on=.0004):
    p,f=spec
    q=np.maximum(p-floor_factor*f,0)
    high=q[:,HZ>=band].sum(1)
    low=q[:,HZ<band].sum(1)
    vo=q[:,(HZ>=200)&(HZ<1400)].sum(1)
    pre=vo>max(1.e-10,edge*vo.max())
    if not np.any(pre):return np.zeros(20)
    start,stop=np.flatnonzero(pre)[[0,-1]]
    def region(h,l,v):
        if len(h)<1:return np.zeros(10)
        eps=1.e-9
        h_floor=max(eps,f[HZ>=band].sum())
        active=(h>max(on,3*h_floor))
        ratio=h/(h+l+eps)
        freq=(ratio>.35)&active
        longest=0
        for i in np.flatnonzero(freq):
            n=1
            while i+n<len(freq) and freq[i+n]:n+=1
            longest=max(longest,n)
        return np.array([len(h),h.sum(),h.max(),h.sum()/(eps+l.sum()),
            active.sum(),(ratio*active).max(),freq.sum(),longest, (ratio*active).sum(),
            np.maximum(h-l*.25,0).sum()])
    left=region(high[max(0,start-20):start],low[max(0,start-20):start],vo[max(0,start-20):start])
    right=region(high[stop+1:stop+21],low[stop+1:stop+21],vo[stop+1:stop+21])
    return np.r_[left,right]
