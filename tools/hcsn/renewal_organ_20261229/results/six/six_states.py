"""Direct solution for tied-covariance emission weights and geometric dwell times."""
import numpy as np
SIZES=(4,4,4,25,10,4)
BASE=np.cumsum((0,)+SIZES[:-1])
SLOT=np.repeat(np.arange(6),SIZES)
W=sum(SIZES)
def marks(z,mask,h):
    fit=np.asarray(mask)
    if fit.dtype!=bool or fit.shape!=(len(z['meta']),):raise ValueError('mask')
    tags=np.full(len(z['frames']),-1,dtype='i4')
    count=np.zeros(W)
    duration=np.zeros(W)
    silence=[]
    for i in np.flatnonzero(fit):
        a=z['alignment'][i]
        if a.min()<0:continue
        s,e=z['offset'][i:i+2]
        y=z['meta'][i,2:]
        l,r=a.T
        if not (np.all((y>=0)&(y<SIZES)) and np.all(l<r) and np.all(r[:-1]<=l[1:]) and r[-1]<=e-s):
            raise ValueError('alignment')
        tags[s:e]=W*h
        silence.append(np.r_[l[0],l[1:]-r[:-1],(e-s)-r[-1]])
        for (u,v),k in zip(a,y+BASE):
            ticks=np.arange(v-u)
            tags[s+u:s+v]=k*h+((2*ticks+1)*h)//(2*(v-u))
            count[k]+=1
            duration[k]+=v-u
    if count.min()==0:raise ValueError('missing word')
    gaps=np.stack(silence)
    # A word emits at least h frames. Clamp stop probability for very short words.
    leave=np.clip(h*(count+1)/(duration+2*h),.001,.95)
    present=(np.count_nonzero(gaps,axis=0)+1)/(len(gaps)+2)
    end=(np.count_nonzero(gaps,axis=0)+1)/(gaps.sum(0)+4)
    # Marginalize initial and final optional silence with the same two-way convention.
    return tags,dict(leave=leave,gaps=np.stack([present,end]))
def statistics(x,tags,h):
    f=x.shape[1]
    totals=np.zeros((W*h+1,f))
    moments=np.zeros((f,f))
    counts=np.bincount(tags[tags>=0],minlength=len(totals)).astype(float)
    if min(counts)<1:raise ValueError('insufficient observations')
    # Accumulate in double, disjoint chunks. Do not use validation clips even for normalization.
    for i in range(0,len(x),32768):
        k=tags[i:i+32768]
        used=k>=0
        feat=x[i:i+32768][used].astype(float)
        if not len(feat):continue
        moments+=feat.T@feat
        order=np.argsort(k[used],kind='stable')
        ids=k[used][order]
        starts=np.r_[0,np.flatnonzero(np.diff(ids))+1]
        totals[ids[starts]]+=np.add.reduceat(feat[order],starts,axis=0)
    means=totals/counts[:,None]
    cov=(moments-means.T@totals)/counts.sum()
    return means,.5*(cov+cov.T),counts
def weights(means,cov,counts,reg):
    # Common background is subtracted at each tick. This is an affine likelihood ratio.
    if not 0<reg<=1:raise ValueError('regularization')
    diag=np.maximum(1.e-14,np.diag(cov))
    cov=(1-reg)*cov+reg*np.diag(diag)
    if not np.isfinite(cov).all():raise ValueError('bad covariance')
    np.linalg.cholesky(cov)
    bias_center=means[-1]
    w=np.linalg.solve(cov,(means[:-1]-bias_center).T).T
    b=-.5*np.sum(w*(means[:-1]+bias_center),axis=1)
    return np.column_stack([w,b]).astype('<f4')
def fit(x,z,mask,h,reg):
    tags,prior=marks(z,mask,h)
    return dict(prior,emit=weights(*statistics(x,tags,h),reg))
