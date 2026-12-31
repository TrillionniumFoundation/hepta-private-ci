"""Bounds on a fixed delayed-pulse HIA pair score. No source media read."""
import argparse, hashlib, json, os, runpy
from pathlib import Path
from functools import lru_cache
os.environ.update(CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
import numpy as np

HERE=Path(__file__).resolve().parent
TOP=2**38
HIA_HASH="0352fd2e28c3ff1e21d3350c08e9d0b2e2a0528168d98ee747d9543144009c2d"

def need(value):
    if not value:raise ValueError("score-bound check failed")

def checked(x):
    need(x.dtype==np.int64 and x.ndim==2 and x.shape[1]==4 and 6<=len(x)<=24)
    need(np.all((x>=0)&(x<=TOP)))

def pulses(x):
    checked(x)
    s=sum(np.sign(x[3:]-x[3-j:len(x)-j]) for j in (1,2,3))
    return s[:,::2]-s[:,1::2]

def score(p):
    need(p.shape==(21,2))
    z=(p[3:]-p[:-3]).reshape(3,6,2)
    return 4*(6*int((z[:,:,0]*z[:,:,1]).sum())-int(z[:,:,0].sum(1)@z[:,:,1].sum(1)))

def intervals(r):
    for lo in range(0,1<<r,4096):
        vals=np.arange(lo,min(1<<r,lo+4096),dtype=np.int64)
        yield 12*((vals[:,None]>>np.arange(r))&1)-6

@lru_cache(None)
def basis(r):
    q=np.eye(21,dtype=np.int64)[:,21-r:]
    return q[3:]-q[:-3]

def bounds(x):
    """Computes exact extrema when future positive and negative record runs fit."""
    p=pulses(x)
    r=24-len(x)
    a=np.zeros((21,2),np.int64)
    a[:len(p)]=p
    b=basis(r)
    q=a[3:]-a[:-3]
    fits=bool(np.all((x[-3:]>=r)&(x[-3:]<=TOP-r)))
    lo,hi=10**9,-10**9
    for visual in intervals(r):
        v=q[:,0]+visual@b.T
        c=4*(6*v-np.repeat(v.reshape(-1,3,6).sum(2),6,axis=1))
        center=c@q[:,1]
        coeff=c@b
        radius=6*np.abs(coeff).sum(1)
        left,right=center-radius,center+radius
        i,j=int(left.argmin()),int(right.argmax())
        if left[i]<lo:
            lo=int(left[i])
            lower=np.column_stack([visual[i],np.where(coeff[i]>0,-6,6)])
        if right[j]>hi:
            hi=int(right[j])
            upper=np.column_stack([visual[j],np.where(coeff[j]>0,6,-6)])
    need(score(np.vstack([p,lower]))==lo and score(np.vstack([p,upper]))==hi and lo<=hi)
    return lo,hi,lower,upper,fits

def extend(x,diff):
    """Realize each desired corner with new maxima and minima in the four channels."""
    output=list(x.copy())
    for v,a in diff:
        window=np.array(output[-3:])
        high=np.array([v,-v,a,-a])>0
        row=np.where(high,window.max(0)+1,window.min(0)-1)
        need(np.all((row>=0)&(row<=TOP)))
        output.append(row)
    y=np.array(output)
    need(len(y)==24 and np.array_equal(pulses(y)[len(x)-3:],diff))
    return y

def verdict(lo,hi):
    if lo>0:return 1
    if hi<0:return -1
    if lo==hi==0:return 0
    return None

def brute(p,r):
    # Exhaustive independent cross product, using both visual and audio corner lists.
    x=next(intervals(r))
    v=np.column_stack([np.tile(p[:,0],(len(x),1)),x])
    a=np.column_stack([np.tile(p[:,1],(len(x),1)),x])
    z=v[:,3:]-v[:,:-3]
    y=a[:,3:]-a[:,:-3]
    full=4*(6*z@y.T-z.reshape(-1,3,6).sum(2)@y.reshape(-1,3,6).sum(2).T)
    return int(full.min()),int(full.max())

def check_hia(y,h,env,target):
    plant=env["Increment"](h)
    for row in y:plant.push(row)
    need(plant.score==target and score(pulses(y))==target)

def trial(root):
    f=HERE/"history_av_repeated.py"
    need(hashlib.sha256(f.read_bytes()).hexdigest()==HIA_HASH)
    env=runpy.run_path(str(f))
    h=env["Hia"](root)
    rng=np.random.default_rng(910277183)
    calls=0
    corners=0
    counter=0
    for r in range(19):
        x=rng.integers(25,1536,size=(24-r,4),dtype=np.int64)
        lo,hi,l,u,fits=bounds(x)
        need(fits)
        check_hia(extend(x,l),h,env,lo)
        check_hia(extend(x,u),h,env,hi)
        calls+=2
        if r<=8:
            need((lo,hi)==brute(pulses(x),r))
            corners+=4**r
    # A boundary case with only nonnegative values. Do not assert exact attainability.
    for k in (0,TOP):
        x=np.full((23,4),k,np.int64)
        lo,hi,l,u,fits=bounds(x)
        need(not fits and lo<=0<=hi)
    # Even with a positive naive score, a later extension may make the final score negative.
    result={}
    for name in ("unrelated","paired","swapped","ties"):
        hist={i:0 for i in range(18,25)}
        wrong=blind=halted_ambiguous=0
        N=384
        for i in range(N):
            x=rng.integers(24,256 if name!="ties" else 27,size=(24,4),dtype=np.int64)
            if name=="paired":x[:,2:]=x[:,:2]
            if name=="swapped":x[:,2:]=x[:,[1,0]]
            target=score(pulses(x))
            final=int(np.sign(target))
            stopped=None
            for end in range(18,25):
                v=x[:end]
                lo,hi,l,u,fits=bounds(v)
                need(fits and lo<=target<=hi)
                counter+=1
                vote=verdict(lo,hi)
                if i<2:
                    check_hia(extend(v,l),h,env,lo)
                    check_hia(extend(v,u),h,env,hi)
                    calls+=2
                if vote is not None:
                    need(final==vote)
                    if stopped is None:stopped=end
                else:
                    need(stopped is None)
                if end==18:
                    p=pulses(v)
                    q=p[3:]-p[:-3]
                    prior=4*(6*int(q[:,0]@q[:,1])-int(q[:,0].reshape(2,6).sum(1)@q[:,1].reshape(2,6).sum(1)))
                    if prior!=0:
                        blind+=1
                        wrong+=int(np.sign(prior)!=final)
                        halted_ambiguous+=int(vote is None)
            hist[stopped]+=1
        result[name]=dict(n=N,first_safe_bin_from_18=hist,
                          mean_saved_bins=sum((24-k)*v for k,v in hist.items())/N,
                          undecidable_at_18_despite_nonzero=halted_ambiguous,
                          nonzero_at_18=blind,naive_nonzero_disagreement=wrong)
    return dict(seed=910277183,range_lengths_checked=19,brute_corner_pairs=corners,
                synthetic_only=True,checked_prefixes=counter,observed_violations=0,edge_cases=2,
                endpoint_HIA_replays=calls,hia=h.receipt(),results=result)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("deps",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    b=(json.dumps(trial(args.deps),sort_keys=True,indent=1)+"\n").encode()
    args.out.open("xb").write(b)
    print(args.out.name,hashlib.sha256(b).hexdigest())
