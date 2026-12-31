"""Transcript-constrained substate assignment used only inside the fitting partition."""
import numpy as np
from six_states import BASE,W,marks,weights,statistics
from six_curve import derive,correction,calc,project
from six_encoding import batches
def assign(e,lens,word,leave,gaps):
    # Exhaustive Viterbi for one known six-word transcript per utterance.
    n,t,_,h=e.shape
    assert e.shape[2]==6 and np.all(lens>=6*h) and word.shape==(n,6)
    m=6*(h+1)+1
    g=np.arange(7)*(h+1)
    a=(g[:-1,None]+1+np.arange(h)).ravel()
    yes,stop=np.log(gaps);no,keep=np.log1p(-gaps)
    adv=np.log(leave[word])
    hold=np.empty((n,m))
    step=np.full((n,m),-np.inf)
    jump=np.full((n,m),-np.inf)
    hold[:,g]=keep
    hold[:,a]=np.repeat(np.log1p(-leave[word]),h,axis=1)
    step[:,g[1:]]=adv+yes[1:]
    step[:,a]=np.repeat(adv,h,axis=1)
    step[:,g[:-1]+1]=stop[:-1]
    jump[:,g[1:-1]+1]=adv[:,:-1]+no[1:-1]
    f=np.full((n,m),-np.inf)
    f[:,0]=yes[0];f[:,1]=no[0]
    emb=e.reshape(n,t,-1)
    back=np.zeros((t,n,m),dtype='u1')
    ids=np.arange(n)
    last=np.zeros(n,dtype='i4')
    totals=np.full(n,-np.inf)
    for p in range(t):
        if p:
            one=np.roll(f,1,axis=1)+step
            two=np.roll(f,2,axis=1)+jump
            f=f+hold
            back[p]=(one>f)
            f=np.maximum(one,f)
            back[p][two>f]=2
            f=np.maximum(two,f)
        f[:,a]+=emb[:,p]
        end=lens==p+1
        if end.any():
            direct=f[:,-2]+adv[:,-1]+no[-1]
            gap=f[:,-1]+stop[-1]
            last[end]=m-2+(gap>direct)[end]
            totals[end]=np.maximum(direct,gap)[end]
    assert np.isfinite(totals).all()
    mapping=np.full((n,m),W*h,dtype='i4')
    mapping[:,a]=(word[:,:,None]*h+np.arange(h)).reshape(n,-1)
    tags=np.full((n,t),-1,dtype='i4')
    for p in range(t-1,-1,-1):
        active=p<lens
        tags[active,p]=mapping[ids,last][active]
        last-=back[p,ids,last]*active
    assert np.all((last==0)|(last==1))
    return tags,totals

def select_emissions(w,features,words,h):
    # Compute only scores allowed by each known transcript, grouped by candidate word.
    u=project(features,w)
    n,t,d=features.shape
    out=np.empty((n,t,6,h))
    for y in np.unique(words):
        slides,slot=np.nonzero(words==y)
        k=slice(y*h,(y+1)*h)
        raw=calc(w['emit'][k],features[slides])+calc(w['curve'][k],u[slides])
        out[slides,:,slot,:]=raw
    return out
def relabel(w,x,z,mask,h,temp,penalty):
    ok=mask&(z['alignment'][:,0,0]>=0)
    out=np.full(len(x),-1,dtype='i4')
    for ids,lens,ix,keep in batches(x,z['offset'],ok,limit=64):
        word=z['meta'][ids,2:]+BASE
        raw=select_emissions(w,x[ix],word,h)
        t=np.arange(raw.shape[1])[None,:,None]
        mark=z['alignment'][ids]
        dist=np.maximum(0,np.maximum(mark[:,None,:,0]-t,t+1-mark[:,None,:,1]))
        e=raw*temp-penalty*np.maximum(dist-2,0)[:,:,:,None]
        tags,_=assign(e,lens,word,w['leave'],w['gaps'])
        out[ix[keep]]=tags[keep]
    return out
def refit(x,tags,prior,h,reg,rank,shrink):
    stats=statistics(x,tags,h)
    profile,u,m,n=derive(x,tags,stats,reg,rank)
    return dict(prior,**profile,emit=weights(*stats,reg),curve=correction(u,m,n,shrink))
