"""Word loop with optional inter-word gaps and ordered emitting microstates.
Ties prefer lower local word, no pause, and remaining in the same word state.
"""
import numpy as np
from six_states import SLOT,BASE,SIZES,W
def search(emissions,lens,leave,gaps):
    n,tmax,w,h=emissions.shape
    if w!=W or h<1 or lens.shape!=(n,) or min(lens)<1 or max(lens)>tmax:raise ValueError('length')
    if leave.shape!=(W,) or gaps.shape!=(2,7) or not (0<min(leave) and max(leave)<1 and 0<gaps.min() and gaps.max()<1):raise ValueError('transitions')
    advance=np.log(leave)[None,:,None]
    stay=np.log1p(-leave)[None,:,None]
    yes,stop=np.log(gaps);no,keep=np.log1p(-gaps)
    F=np.full((n,W,h),-np.inf)
    H=np.zeros(F.shape,dtype='i4')
    gap=np.full((n,7),-np.inf);G=np.zeros(gap.shape,dtype='i4')
    cut=np.full((n,7),-np.inf);C=np.zeros(cut.shape,dtype='i4')
    cut[:,0]=0.
    end=np.full(n,-np.inf);answer=np.zeros(n,dtype='i4')
    rows=np.arange(n)
    local=(np.arange(W)-BASE[SLOT]).astype('i4')
    for j in range(tmax):
        # All predecessor arrays still refer to tick j-1.
        enter=cut+no; resume=gap+stop
        ready=np.maximum(enter,resume)
        words=np.where(resume>enter,G,C)
        start=cut+yes; persist=gap+keep
        gap=np.maximum(start,persist)
        G=np.where(start>persist,C,G)
        left=np.empty_like(F)
        left[:,:,0]=ready[:,SLOT]
        left[:,:,1:]=F[:,:,:-1]+advance
        past=np.empty_like(H)
        past[:,:,0]=(words[:,SLOT]<<5)+local
        past[:,:,1:]=H[:,:,:-1]
        held=F+stay
        H=np.where(left>held,past,H)
        F=np.maximum(held,left)+emissions[:,j]
        cut[:,0]=-np.inf
        terminal=F[:,:,-1]+advance[:,:,0]
        for g,(b,k) in enumerate(zip(BASE,SIZES),1):
            select=b+np.argmax(terminal[:,b:b+k],axis=1)
            cut[:,g]=terminal[rows,select]
            C[:,g]=H[rows,select,-1]
        done=lens==j+1
        if done.any():
            direct=cut[:,-1]+no[-1]; via=gap[:,-1]+stop[-1]
            end[done]=np.maximum(direct,via)[done]
            answer[done]=np.where(via>direct,G[:,-1],C[:,-1])[done]
    out=(answer[:,None]>>(5*np.arange(5,-1,-1)))&31
    out[~np.isfinite(end)]=-1
    return out,end

def predict(w,features,lens,temp):
    n,t,d=features.shape
    weight=w['emit']
    if not (0<temp<=8 and weight.shape[1]==d+1 and np.isfinite(features).all()):raise ValueError('input')
    raw=features.astype(float)@weight[:,:-1].astype(float).T+weight[:,-1]
    return search((raw*temp).reshape(n,t,W,-1),lens,w['leave'],w['gaps'])
def decode(w,x,offset,mask,temp):
    from six_encoding import batches
    out=np.full((len(mask),6),-1,dtype='<i4')
    for ids,lens,ix,_ in batches(x,offset,mask,limit=128):
        out[ids]=predict(w,x[ix],lens,temp)[0]
    return out
