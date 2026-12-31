from pathlib import Path
import sys,hashlib,math,json,time
import numpy as np
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(ROOT),str(ROOT.parent),str(Path(__file__).parent)]
import clock_tail as tail, clock_guard as guard, clock_draw as cd, clock_bayes as cb
SEAL='34aa74876e4bc8ab6e509e35d8c91562c06621b14dd91294eaf993f6d8ea9a21'
cells,c=tail.reopen(ROOT.parent/'clock34write2',tail.SEAL2)
bank=tail.load(ROOT/'proposal3.json',SEAL)

def stats(x,verify=0):
    n=x.shape[1]
    scores,act,v=guard.batch(x,cells,c)
    prev=scores['edited'].astype('i1')
    parent=np.where(scores['parent']>0,1,-1)
    fee=8+8*np.all(parent[:,None]*act[:,:,1]>0,axis=1)
    p,m=cb._masses(x)
    P=p.sum(1);N=m.sum(1)
    yes=np.where(prev>0,P,N)
    T=P+N
    vote=prev*x.sum(1)
    neg=((n-abs(vote))//2).astype(int)
    diff=(T-2*yes)/T
    minor=np.where(prev[:,None]>0,m,p)[:,tail.DYNAMIC].sum(1)
    cuts=np.array([*bank[n],0],float)[neg]
    cash=64*(T-2*yes)-fee*yes
    mask=(vote>0)&(cash>0)&(minor>cuts)
    near=(vote>0)&((abs(cash)<1e-8*T)|(abs(minor-cuts)<1e-8*cuts))
    for i in np.flatnonzero(near):
        a,b=cb._integer(x[i])
        mask[i]=prev[i]!=tail.terminal(int(prev[i]),int(fee[i]),a,b,n,bank)
    if verify:
        actual=tail.select(x[:verify],cells,c,bank)[0]
        assert np.all(actual[:,0]==prev[:verify]) and np.all(actual[:,1]==np.where(mask,-prev,prev)[:verify])
    rho=T/(24.*640**n)*np.array([math.comb(n,k) for k in range(n//2+1)],float)[neg]
    return np.column_stack((neg,np.sign(vote),rho,diff,mask,prev,parent,fee))

def draws(seed,batches,size=1024,verify=256):
    rng=np.random.default_rng(seed)
    for j in range(batches):
        data=cd.draw(rng,size)
        for n in (32,96):
            ix,x=cd.rows(data,n)
            a=stats(x,verify if j==0 else 0)
            yield n,a

def grouped(a,n):
    k,side,rho,diff,old,*_=a.T
    delta=diff.clip(min=0)
    gain=delta-old*diff
    score=rho*delta
    classN=np.where(2*k==n,1,2)
    group=(3*k+side+1).astype(int)
    k2=(3*k).astype(int)
    alpha=np.array([(math.comb(n,int(i))//512)/math.comb(n,int(i)) for i in range(n//2+1)])
    def count(s,mode):
        if mode=='total':
            return classN[s]*alpha[int(k[s])]
        if mode=='weak':
            return classN[s]*alpha[int(k[s])]*(2 if 2*k[s]==n else 1)
    def dual(mode):
        h=k2 if mode=='total' else group
        ret=0
        cap=0
        cuts={}
        for g in np.unique(h):
            v=(h==g)&(delta>0)
            if not v.any():continue
            selected=np.flatnonzero(v)
            cost=count(selected[0],mode)
            if mode=='free' and side[selected[0]]<=0:
                ret+=delta[selected].sum()/len(a);continue
            if mode=='free':cost=count(selected[0],'weak')
            ix=selected[np.argsort(-score[selected])]
            scale=np.cumsum(1/rho[ix])/len(a)
            br=np.searchsorted(scale,cost)
            level=score[ix[br]] if br<len(ix)else 0
            ret+=cost*level+np.maximum(0,delta[ix]-level/rho[ix]).sum()/len(a)
            cap+=cost*level
            cuts[int(g)]=level
        return ret-np.mean(diff*old),cap,cuts
    return dict(two=delta.mean(),three=np.mean(gain),incr=np.mean(diff*old),
                majority=np.mean(gain*(side>0)),other=np.mean(gain*(side<0)),tie=np.mean(gain*(side==0)),
                best=dual('total')[:2],weak=dual('weak')[:2],free=dual('free')[:2])
