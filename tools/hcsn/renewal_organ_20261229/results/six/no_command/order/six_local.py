"""Follow-up local-order and repeat checks. The earlier detector is unchanged."""
import numpy as np
import six_order as so
import six_front as front


def _repeat(x):
    # Max similarity between disjoint patches of nonlinear Mel motion, 180 ms long.
    # A pair must have at least 14 shared active frame centers. Silence cannot be a witness.
    f=x.astype(float)/512.
    d=f[4:,:24]-f[:-4,:24]
    norm=np.linalg.norm(d,axis=1)
    d=d/np.maximum(norm[:,None],1.e-7)
    level=f[2:-2,24]
    active=(level>np.quantile(level,.9)-5.)&(norm>=.75)
    c=(d@d.T)
    n=len(c)
    if n<44:return 0.
    # Diagonal prefix sums, vectorized by lag.
    lags=np.arange(26,n-17)[:,None]
    t=np.arange(n)[None,:]
    v=t+lags
    mask=v<n
    v=np.minimum(v,n-1)
    keep=mask&active[t]&active[v]
    def rolling(a):
        z=np.pad(np.cumsum(a,axis=1),((0,0),(1,0)))
        return z[:,18:]-z[:,:-18]
    cnt=rolling(keep)
    sim=rolling(c[t,v]*keep)/np.maximum(1,cnt)
    return float(np.max(np.where(cnt>=14,sim,0.),initial=0.))


def _local(w,z,lens):
    from six_curve import calc,project
    raw=calc(w['emit'],z)+calc(w['curve'],project(z,w))
    e=(.35*raw).reshape(len(lens),z.shape[1],51,9)
    cap=np.maximum(lens,(np.maximum(0.,e.max(axis=(2,3)))*(np.arange(z.shape[1])[None,:]<lens[:,None])).sum(1))
    f=so._path(e,lens,w)
    scores=[]
    for j in range(5):
        perm=list(range(6))
        perm[j],perm[j+1]=perm[j+1],perm[j]
        score=so._path(e,lens,w,tuple(perm))
        scores.append((f-score)/cap)
    s=np.stack(scores,axis=1)
    return s


def score_batch(model,frames,offset):
    x,o=np.asarray(frames),np.asarray(offset)
    score=so.score_batch(model,x,o)
    o=o.astype(np.int64)
    from six_encoding import batches
    from six_field import expand
    repeats=np.zeros(len(o)-1)
    delta=np.zeros((len(o)-1,5))
    for ids,lens,ix,live in batches(x,o,score['pass'],limit=12):
        flat=x[ix[live]]
        ends=np.cumsum(np.r_[0,lens])
        data=expand(model[0],flat,ends,('hdiff',))['hdiff']
        pos=ends[:-1,None]+np.minimum(np.arange(ix.shape[1])[None,:],lens[:,None]-1)
        delta[ids]=_local(model[1],data[pos],lens)
        for i in ids:repeats[i]=_repeat(x[o[i]:o[i+1]])
    score.update(repeat=repeats,weakest=delta.min(1),average=delta.mean(1),middle=delta[:,2],last=delta[:,-1])
    base=score['pass']
    score['ordered']=base&(score['weakest']>=-.01)&(score['average']>=.024)
    score['unique']=base&(repeats<.91)
    score['local_pass']=score['ordered']&score['unique']
    score['tight']=score['local_pass']&(score['weakest']>=0.)&(score['last']>=.012)
    score['physical_local']=score['local_pass']&score['physical']
    return score


def score_frames(model,frames):
    x=np.asarray(frames)
    if x.ndim!=2:raise ValueError('Q9')
    return {k:v[0].item()for k,v in score_batch(model,x,np.array([0,len(x)])).items()}


def score_wave(model,x,hz=16000):
    y=front.mono(x,hz)
    f=front._features(y)
    r=score_frames(model,f)
    r['raw_physical']=all(front.wave_report(y,hz,f).values())
    r['raw_local']=r['local_pass']and r['raw_physical']
    return r


load=so.load
