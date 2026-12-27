"""Training-only integer bit allocation for the same scalar packet budgets."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,shape,kernel,krr,PREFIX
from joint.study import reports,summarize,save
from joint.inference import comparisons
from .compare import HERE,readout
from .feedback import feedback,encode
from .codec import roundtrip,closed,restore,recover

MODES=('hx','leak','innovation')
BUDGETS=(1,2,4)
STRATEGIES=('uniform','motion','weighted')
PAIRS=tuple((f'{method}/hx{b}',f'{alt}/{baseline}{b}')
            for b in BUDGETS for method in STRATEGIES[1:]
            for alt,baseline in (('uniform','hx'),(method,'leak'),(method,'innovation')))


def weights(x,y,who):
    """Class sensitivity of each source channel using other-actor development scores."""
    fold=(np.random.default_rng(915613).permutation(64)%4)[who]
    scores=np.empty((20,len(x),4))
    for i in range(20):
        z=shape(x[:,:,i:i+1])
        for f in range(4):
            hide=fold==f
            order=np.r_[np.where(~hide)[0],np.where(hide)[0]]
            scores[i,hide]=krr(kernel(z[order],np.sum(~hide)),y[~hide],1.)
    losses=np.sum((y-scores)**2,axis=2).mean(1)
    return .01+np.maximum(.75-losses,0.)


def allocate(cost,budget):
    """Minimum sum subject to integer per-channel bits summing exactly to budget."""
    m,maxbit=cost.shape
    v=np.full((m+1,budget+1),np.inf)
    v[0,0]=0.
    parent=np.zeros_like(v,dtype=int)
    for i in range(m):
        for j in range(budget+1):
            b=np.arange(min(maxbit,j+1))
            obj=v[i,j-b]+cost[i,b]
            h=int(np.argmin(obj))
            parent[i+1,j]=h
            v[i+1,j]=obj[h]
    if not np.isfinite(v[m,budget]):
        raise ValueError('Infeasible budget')
    j=budget
    rates=np.zeros(m,dtype=int)
    for i in range(m-1,-1,-1):
        rates[i]=parent[i+1,j]
        j-=rates[i]
    assert j==0
    assert abs(cost[np.arange(m),rates].sum()-v[m,budget])<1.e-10
    return rates


def table(train,mode):
    metric=np.maximum(np.var(train,axis=1).mean(0),1.)
    cost=np.empty((20,9))
    spans=np.empty_like(cost)
    cost[:,0]=((train[:,:1]-train[:,1:])**2).mean((0,1))/metric
    spans[:,0]=0.
    for b in range(1,9):
        if mode=='innovation':
            z,_,span=roundtrip(train,mode,b,len(train),False)
        else:
            z,_,span=feedback(train,mode,b,len(train))
        cost[:,b]=((z[:,1:]-train[:,1:])**2).mean((0,1))/metric
        spans[:,b]=span
    return cost,spans


def variable_packet(x,mode,k,rates,spans):
    """Channel-major packing. Zero bits means a constant first-frame reconstruction."""
    assert len(rates)==20 and min(rates)>=0 and max(rates)<=8
    seq=[]; want=np.repeat(x[:,:1],11,axis=1)
    for i,b in enumerate(rates):
        if b==0:
            continue
        z=x[:,:,i:i+1]
        w=spans[i,b]
        if mode=='innovation':
            code=closed(z,k[i],w,b)
            expected=recover(z[:,0],restore(code,w,b),mode,k[i],None)[:,1:]
        else:
            code,expected,*_=encode(z,mode,k[i],w,b,True)
        want[:,:,i]=expected[:,:,0]
        bits=((code>>np.arange(b-1,-1,-1,dtype='u1'))&1).reshape(len(x),-1)
        seq.append(bits)
    packet=np.column_stack((x[:,0].astype('u1'),np.packbits(np.column_stack(seq),axis=1)))
    assert packet.shape==(len(x),20+(11*rates.sum()+7)//8)
    cursor=0
    bits=np.unpackbits(packet[:,20:],axis=1)
    s=np.zeros_like(want)
    for i,b in enumerate(rates):
        if b==0:
            continue
        block=bits[:,cursor:cursor+11*b].reshape(len(x),11,b)
        q=block@2**np.arange(b-1,-1,-1)
        s[:,:,i]=restore(q,spans[i,b],b)
        cursor+=11*b
    assert cursor==11*rates.sum() and not bits[:,cursor:].any()
    rx=recover(packet[:,:20].astype(float),s,mode,k,None)
    err=float(np.max(abs(want-rx[:,1:])))
    assert err<1e-10
    return rx,packet.shape[1],err


def lock(train,y,who,out):
    w=weights(train,y,who)
    designs=[]; archive=[]; choices=[]
    for m in MODES:
        C,W=table(train,m)
        for i in range(20):
            for r in range(9):
                archive.append(dict(mode=m,channel=i,bits=r,weight=w[i],cost=C[i,r],width=W[i,r]))
        for b in BUDGETS:
            for method in STRATEGIES:
                Z=C*(w[:,None] if method=='weighted' else 1.)
                rates=np.full(20,b)if method=='uniform' else allocate(Z,20*b)
                value=Z[np.arange(20),rates].sum()
                assert value<=Z[:,b].sum()+1e-10
                designs.append((method,m,b,rates,W))
                choices.append(dict(method=method,mode=m,budget=b,cost=value,
                                    audio_bits=rates[:10].sum(),video_bits=rates[10:].sum(),
                                    **{f'b{i:02}':r for i,r in enumerate(rates)}))
        print('calibrated',m,flush=True)
    save(out/'allocation_train.csv',archive)
    save(out/'allocation_lock.csv',choices)
    return designs


def run(root,out,release):
    x,y,who=data(root)
    n=PREFIX
    designs=lock(x[:n],y[:n],who[:n],out)
    if not release:
        return
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    pred={};details=[]
    for method,m,b,rates,W in designs:
        z,num,err=variable_packet(x,m,k,rates,W)
        key=f'{method}/{m}{b}'
        pred[key]=readout(z,y[:n])
        correct=(pred[key].argmax(1)==y[n:].argmax(1)).sum()
        details.append(dict(model=key,bytes=num,check=err,correct=correct))
        print(key,correct,flush=True)
    save(out/'allocation.csv',details)
    results,actors=reports('all',pred,y[n:],who[n:])
    save(out/'allocation_actors.csv',actors)
    save(out/'allocation_summary.csv',results)
    save(out/'allocation_paired.csv',comparisons('all',summarize(pred,y[n:],who[n:]),PAIRS))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.release)
