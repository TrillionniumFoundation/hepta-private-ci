"""Ordinary CPU segmental baseline. Training sees only masked rows with complete alignment.
At inference, the only observation is one T x 31 signed Q9 utterance.
"""
import numpy as np

SIZES=(4,4,4,25,10,4)
B=6
C=31
D=47
DELTA=np.zeros((C,D-C))
DELTA[:24,:12]=np.cos((np.arange(24)[:,None]+.5)*np.arange(1,13)*np.pi/24)/np.sqrt(12)
DELTA[24:28,12:]=np.eye(4)
# Fixed log-score temperatures for overlapping frames and correlated phase means.
FRAME=.11
SEGMENT=.375
def _features(raw):
    x=raw.astype(np.float64)/512.
    t=np.arange(len(x))
    delta=(x[np.minimum(t+2,t[-1])]-x[np.maximum(t-2,0)])+.5*(
           x[np.minimum(t+1,t[-1])]-x[np.maximum(t-1,0)])
    return np.concatenate([x,delta@DELTA],axis=1)

def _precision(cov,shrink):
    d=np.diag(cov)
    diag=np.maximum(d,1.e-3)
    shr=(1.-shrink)*cov+np.diag(shrink*diag+1.e-4)
    return np.linalg.solve(shr,np.eye(len(cov)))

def _length_fit(labels,durations,lengths,k):
    y=labels;t=np.log(lengths);t0=t.mean()
    x=np.log(durations);counts=np.bincount(y,minlength=k)
    mx=np.bincount(y,weights=x,minlength=k)/np.maximum(counts,1)
    mt=np.bincount(y,weights=t,minlength=k)/np.maximum(counts,1)
    residual_t=t-mt[y]
    slope=np.clip(residual_t@(x-mx[y])/(.35+residual_t@residual_t),0.,1.5)
    centered=x-slope*(t-t0)
    mu=(np.bincount(y,weights=centered,minlength=k)+4*centered.mean())/(counts+4)
    err=(centered-mu[y])**2
    sigma=np.sqrt(np.maximum(.19**2,(np.bincount(y,weights=err,minlength=k)+25*err.mean())/(counts+25)))
    # Last row indicates supported labels, without assigning class-count priors.
    return np.stack((mu,sigma,np.full(k,slope),np.full(k,t0),(counts>0).astype(float)))

def _silence(lens):
    z=np.log1p(lens)
    return [float(z.mean()),max(.35,float(z.std()))]

def _gaps(lens):
    positive=lens[lens>0];p=(len(positive)+1)/(len(lens)+2)
    stop=(len(positive)+1)/(positive.sum()+4.)
    return [np.log1p(-p),np.log(p*stop),np.log1p(-stop)]

def train(z,fit_mask):
    """Return only numeric numpy arrays (safe for np.savez without object arrays)."""
    raw=z['frames'];offset=z['offset'];meta=z['meta'];alignment=z['alignment']
    mask=np.asarray(fit_mask)
    if (raw.ndim!=2 or raw.shape[1]!=C or raw.dtype!=np.dtype('<i2')or mask.ndim!=1
        or mask.dtype!=np.dtype(bool)or meta.shape!=(len(mask),8)or offset.shape!=(len(mask)+1,)
        or alignment.shape!=(len(mask),6,2)):raise ValueError('input arrays')
    M=sum(SIZES);base=np.cumsum((0,)+SIZES[:-1])
    moments=np.zeros((D,D));sums=np.zeros((M*B+1,D));weights=np.zeros(M*B+1)
    kept=[];boundaries=[];durations=[];lengths=[];spans=[];labels=[]
    for i in np.flatnonzero(mask):
        mark=np.asarray(alignment[i],dtype=np.int64)
        y=np.asarray(meta[i,2:],dtype=np.int64)
        start,stop=int(offset[i]),int(offset[i+1]);n=stop-start
        if np.any(mark<0)or n<6 or np.any(y<0):continue
        if not (0<=start<stop<=len(raw))or any(a>=b for a,b in zip(y,SIZES)):
            raise ValueError('invalid fitting row')
        a,b=mark.T;d=b-a
        if b[-1]>n or min(d)<1 or (a[1:]<b[:-1]).any():raise ValueError('overlapping alignment')
        x=_features(raw[start:stop])
        moments+=x.T@x
        prefix=np.vstack((np.zeros((1,D)),x.cumsum(0)))
        edges=a[:,None]+(d[:,None]*np.arange(B+1)+B//2)//B
        phase=np.diff(prefix[edges],axis=1)
        pos=(base+y)[:,None]*B+np.arange(B)
        sums[pos]+=phase;weights[pos]+=np.diff(edges,axis=1)
        sums[-1]+=prefix[-1]-phase.sum((0,1));weights[-1]+=n-d.sum()
        kept.append((phase[:,:,:C]*(B/d[:,None,None])).reshape(6,-1))
        labels.append(y);durations.append(d);lengths.append(n)
        boundaries.append([a[0],n-b[-1]]);spans.append(a[1:]-b[:-1])
    if not kept:raise ValueError('no eligible aligned fitting rows')
    if weights[-1]==0:
        # A legal synthetic bank may have no exterior silence. Use the pooled center.
        sums[-1]=sums.sum(0)/weights.sum();weights[-1]=1;moments+=np.outer(sums[-1],sums[-1])
    labels=np.array(labels);duration=np.array(durations);length=np.array(lengths)
    means=sums/np.maximum(weights[:,None],1)
    cov=(moments-means.T@sums)/weights.sum()
    # Smooth unobserved or scarce class phases toward the slot phase mean.
    mu=means[:-1].copy().reshape(M,B,D)
    for slot,k in zip(base,SIZES):
        sl=slice(slot,slot+k)
        m=sums[:-1].reshape(M,B,D)[sl];n=weights[:-1].reshape(M,B,1)[sl]
        avg=m.sum(0)/np.maximum(n.sum(0),1)
        mu[sl]=(m+3*avg)/(n+3)
    w_f=(mu-means[-1])@_precision(cov,.18)
    b_f=-.5*(w_f*(mu+means[-1])).sum(-1)
    frame=np.concatenate((w_f,b_f[:,:,None]),axis=-1)*FRAME
    segment=np.zeros_like(frame);intercept=np.zeros(M)
    lengths_by=[];limits=[]
    profile=np.asarray(kept)
    for j,(start,k)in enumerate(zip(base,SIZES)):
        sl=slice(start,start+k)
        u=profile[:,j,:];y=labels[:,j]
        count=np.bincount(y,minlength=k)
        sums_k=np.zeros((k,u.shape[1]));np.add.at(sums_k,y,u)
        center=u.mean(0)
        m=(sums_k+2*center)/(count[:,None]+2)
        residual=u-m[y]
        precision=_precision((residual.T@residual)/len(u),.28)
        w=(m-center)@precision
        bias=-.5*(w*(m+center)).sum(1)
        segment[sl,:,:C]=w.reshape(k,B,C)*SEGMENT
        intercept[sl]=bias*SEGMENT
        d=duration[:,j];limits.append((max(1,int(d.min()*.55)),max(10,int(np.ceil(d.max()*1.2))+2)))
        lengths_by.append(_length_fit(y,d,length,k))
    # Prefix channels are stored by slot-class, phase and feature. No recordings retained.
    return dict(frame=frame,segment=segment,bias=intercept,lengths=np.hstack(lengths_by),
        silence=np.asarray([_silence(x)for x in np.asarray(boundaries).T]),
        gaps=np.asarray([_gaps(x)for x in np.asarray(spans).T]),
        limits=np.array(limits,'i4'),aligned=np.array(len(kept),dtype='i4'))

def _sil_score(length,param):
    # Explicit duration of leading/trailing silence, with support at zero.
    m,std=param
    r=np.log1p(length)
    return -.5*((r-m)/std)**2-r

def _gap_step(prev,gap):
    # For a positive gap of g frames: gap[1] + (g-1)*gap[2].
    # A rolling max evaluates all g>=1, with a separate no-gap branch.
    t=np.arange(len(prev));q=prev-t*gap[2];z=np.maximum.accumulate(q)
    p=np.maximum.accumulate(np.where(q==z,t,0))
    skip=prev+gap[0]
    insert=np.r_[-np.inf,z[:-1]+t[:-1]*gap[2]+gap[1]]
    use=insert>skip
    return np.maximum(skip,insert),np.where(use,np.r_[0,p[:-1]],t)

def _edges(prefix,d,start):
    # Telescoping sum of contributions at B segment edges.
    d=np.asarray(d)
    work=prefix[0].take(start,axis=0)
    for h in range(1,B):
        work+=prefix[h].take(start+(h*d+B//2)//B,axis=0)
    work+=prefix[B].take(start+d,axis=0)
    return work

def _prefix(u,basis):
    # u: T x (D+1); basis: classes x B x (D+1)
    k=len(basis)
    v=(u@basis.reshape(k*B,D+1).T).reshape(len(u),k,B)
    v=np.concatenate((np.zeros((1,k,B)),v.cumsum(axis=0)),axis=0)
    ret=np.empty((B+1,len(u)+1,k))
    ret[0]=-v[:,:,0]
    ret[1:B]=(v[:,:,:-1]-v[:,:,1:]).transpose(2,0,1)
    ret[B]=v[:,:,-1]
    return ret

def _duration(d,length,params):
    mu,sigma,slope,t0,supported=params
    log_d=np.log(d)[:,None]
    residual=(log_d-mu-slope*(np.log(length)-t0))/sigma
    score=-.5*residual**2-np.log(sigma)-log_d
    score[:,supported==0]=-np.inf
    return score

def _step(ready,u,model,slot,lo,hi):
    # Search all lattice arcs [s,t) inside declared integer duration bounds.
    n=len(u);left=sum(SIZES[:slot]);k=SIZES[slot];span=slice(left,left+k)
    times=np.arange(lo,hi+1)
    low,high=model['limits'][slot]
    widths=np.arange(low,min(high,hi)+1)
    start=times[:,None]-widths
    active=(start>=0)&np.isfinite(ready[start.clip(min=0)])
    ti,wi=np.nonzero(active)
    s=start[ti,wi];d=widths[wi]
    pf=_prefix(u,model['frame'][span])
    pp=_prefix(u,model['segment'][span])
    duration=_duration(widths,n,model['lengths'][:,span])
    best=np.empty(len(s),dtype=np.intp)
    tops=np.empty(len(s))
    # Bound each temporary score matrix to <= 100000 doubles without pruning.
    batch=100000//k
    for i in range(0,len(s),batch):
        sl=slice(i,i+batch)
        score=_edges(pf,d[sl],s[sl])
        words=_edges(pp,d[sl],s[sl])
        words*=B/d[sl,None]
        score+=words
        del words
        score+=model['bias'][span]
        score+=duration.take(wi[sl],axis=0)
        score+=ready[s[sl],None]
        best[sl]=np.argmax(score,axis=1)
        tops[sl]=score[np.arange(len(score)),best[sl]]
    total=np.full(start.shape,-np.inf)
    total[ti,wi]=tops
    label=np.full(start.shape,-1)
    label[ti,wi]=best
    take=np.argmax(total,axis=1)
    ans=np.full(n+1,-np.inf);from_s=np.full(n+1,-1);hyp=np.full(n+1,-1)
    idx=np.arange(len(take))
    ans[times]=total[idx,take]
    from_s[times]=start[idx,take]
    hyp[times]=label[idx,take]
    return ans,from_s,hyp

def predict_detail(model,frames_int16):
    x=np.asarray(frames_int16)
    if x.dtype!=np.dtype('<i2')or x.ndim!=2 or x.shape[1]!=31:raise ValueError('expected signed Q9 frames')
    n=len(x)
    minimum=np.asarray(model['limits'][:,0],dtype=int)
    if n<minimum.sum():return [-1]*6,[],None
    u=np.column_stack((_features(x),np.ones(n)))
    track=[];steps=np.arange(n+1)
    ready=_sil_score(steps,model['silence'][0]);link=np.zeros_like(steps)
    for j in range(6):
        lo=int(minimum[:j+1].sum());hi=n-int(minimum[j+1:].sum())
        prev,start,token=_step(ready,u,model,j,lo,hi)
        track.append((link,start,token))
        if j<5:ready,link=_gap_step(prev,model['gaps'][j])
    values=prev+_sil_score(n-steps,model['silence'][1])
    end=int(values.argmax());score=float(values[end])
    if not np.isfinite(score):return [-1]*6,[],None
    ids=[];words=[]
    for link,st,token in reversed(track):
        s=int(st[end]);ids.append(int(token[end]));words.append((s,end));end=int(link[s])
    return ids[::-1],words[::-1],score

def predict(model,frames_int16):
    return predict_detail(model,frames_int16)[0]
