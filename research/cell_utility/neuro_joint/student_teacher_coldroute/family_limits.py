"""A chosen family mask cannot affect later state. Collapse each visible class independently."""
from math import prod
import numpy as np
from .routes import SIZES,valid

MODES=("original","pooled","split","family")
Q=np.asarray(SIZES,dtype=np.int64)
TOTAL=Q.sum(axis=1)
RADIX=np.cumprod(np.column_stack([np.ones(len(Q),dtype=int),Q[:,:2]+1]),axis=1)
CARDS=np.prod(Q+1,axis=1)
N=len(Q)
COUNT=(Q>0).sum(axis=1)
IDS=np.arange(N*12).reshape(N,12)


def realized(groups,table):
    events=np.asarray([e for group in groups for e in group],dtype=np.int64)
    endpoints=np.cumsum([len(g) for g in groups])
    first=np.r_[0,endpoints[:-1]]
    unit=np.r_[0,np.nonzero(np.diff(events[:,2]))[0]+1]
    pointers=np.searchsorted(unit,first)
    valid(np.array_equal(unit[pointers],first) and len(unit)==len(set(events[:,2])))
    weight=(5*events[:,3]-1).astype(np.int16)
    gain=np.empty((N,12,len(groups)),dtype=np.int32)
    bad=np.zeros_like(gain,dtype=bool)
    for k in range(12):
        enabled=((table["mask"]>>k)&1).astype(np.int16)
        net=np.add.reduceat(enabled*weight,unit,axis=1,dtype=np.int32)
        gain[:,k,:]=np.add.reduceat(net,pointers,axis=1)
        bad[:,k,:]=np.logical_or.reduceat(net<0,pointers,axis=1)
    return gain,bad


def identifiers(stream):
    n=len(stream)
    active=np.array([bool(options) for options,_,_ in stream])
    positive=np.zeros((N,n,3),dtype=np.int16)
    for k,(options,_,_) in enumerate(stream):
        if options:
            for j in range(3):
                totals=[sum(raw[2::5]) for raw in options[j]]
                positive[:,k,j]=np.take(totals,Q[:,j])
    valid(np.all(positive>=0) and np.all(positive<=Q[:,None,:]))
    unit=np.ones(N,dtype=np.int64)
    yield "original",np.zeros((N,n),dtype=np.int64),unit*0,active
    yield "pooled",positive.sum(axis=2),(TOTAL+8)//8,active
    yield "split",(positive*RADIX[:,None,:]).sum(axis=2),(CARDS+7)//8,active
    yield "family",np.tile(np.arange(n),(N,1)),unit*((n+7)//8),active


def collapse(gain,bad,code,active):
    rows,k,b=gain.shape
    valid(bad.shape==gain.shape and code.shape==(rows,b))
    valid(not bad[:,:,~active].any() and not gain[:,:,~active].any())
    stride=int(code.max())+1
    index=code[:,None,:]+stride*np.arange(rows*k).reshape(rows,k,1)
    blocked=np.zeros(rows*k*stride,dtype=bool)
    blocked[index[bad]]=True
    ok=~blocked[index] & active
    safe=(gain*ok).sum(axis=2,dtype=np.int64)
    valid(safe.min()>=0)
    return safe


def choose(gross,fee,meta,count,width,storage):
    _,exact,col,unit,scale,*_=meta
    charge=fee[:,1:2] if col==2 else np.repeat(fee[:,10:16],2,axis=1)+storage[:,None]
    values=gross*scale-unit*charge
    allow=(COUNT==count)&((TOTAL==12) if exact else True)
    ids=IDS[allow,:width]
    best=int(ids.flat[np.argmax(values[allow,:width])])
    return best,int(values.flat[best])


def observe(q,stream):
    # Scalar reconstruction uses selected odd-offset records and full tuples.
    shares=SIZES[q]
    result=[]
    for sid,(options,_,_) in enumerate(stream):
        if not options:
            result.append(None)
            continue
        marker=tuple(sum(options[j][k][i] for i in range(2,k*5,5))
                     for j,k in enumerate(shares))
        result.append((0,sum(marker),marker,sid))
    return result


class Check:
    def __init__(self,verifier,blocks):
        self.v=verifier
        self.blocks=blocks
        self.cache={}

    def recompute(self,code,mode):
        if code not in self.cache:
            v=self.v
            v.validate(code)
            q,k=divmod(code,12)
            records,_=v.rebuild(q)
            entries=[]
            for selectors,group,values in zip(observe(q,v.stream),self.blocks,records,strict=True):
                rewards={}
                alerts=hits=0
                for (_,_,uid,truth),mask in zip(group,values,strict=True):
                    if (int(mask)>>k)&1:
                        rewards[uid]=rewards.get(uid,0)+5*truth-1
                        alerts+=1
                        hits+=truth
                if selectors is None:
                    valid(alerts==0)
                    continue
                entries.append((selectors,min(rewards.values(),default=0),alerts,hits))
            self.cache[code]=entries
        groups=self.cache[code]
        j=MODES.index(mode)
        forbidden={marker[j] for marker,loss,_,_ in groups if loss<0}
        used=[row for row in groups if row[0][j] not in forbidden]
        valid(all(loss>=0 for _,loss,_,_ in used))
        hits=sum(t for _,_,_,t in used)
        alerts=sum(t for _,_,t,_ in used)
        return len(used),5*hits-alerts,alerts,hits

    def row(self,mode,priced,meta,outcome):
        code,value=outcome
        q,k=divmod(code,12)
        _,_,column,rate,scale,*_=meta
        used,gain,alerts,hits=self.recompute(code,mode)
        shares=SIZES[q]
        counts=0,sum(shares)+1,prod(v+1 for v in shares),len(self.blocks)
        bytes_=(counts[MODES.index(mode)]+7)//8
        v=self.v.tab["fees"][q]
        reads,stored=int(v[1]),int(v[10+k//2])
        valid(reads==sum(shares)*int(v[0]))
        extra=bytes_ if priced else 0
        charged=reads if column==2 else stored+extra
        valid(gain*scale-rate*charged==value)
        return [code,value,gain,alerts,hits,used,reads,stored,extra]


def enumerate_all(blocks,table,stream,verifier,cases):
    gain,bad=realized(blocks,table)
    fee=table["fees"].astype(np.int64)
    valid(np.array_equal(gain.sum(axis=2),verifier.scores[:,:,0]))
    valid(np.array_equal(bad.any(axis=2),verifier.scores[:,:,1]>0))
    results={topic:{} for topic in cases}
    check=Check(verifier,blocks)
    last=None
    for mode,code,size,active in identifiers(stream):
        gross=collapse(gain,bad,code,active)
        if last is not None:
            valid(np.all(gross>=last))
        last=gross
        for name,meta in cases.items():
            output={}
            for binding,width in (("bound",12),("basic",4)):
                bysize=[]
                for count in (1,2,3):
                    if mode=="original":
                        # A head with a blocked family must close every family.
                        # Its reads still cost, so it cannot beat free silence.
                        valid(size.max()==0)
                    pair=[]
                    for priced in (False,True):
                        storage=size if priced else np.zeros_like(size)
                        outcome=choose(gross,fee,meta,count,width,storage)
                        pair.append(check.row(mode,priced,meta,outcome))
                    valid(pair[0][1]>=pair[1][1])
                    bysize.append(pair)
                output[binding]=bysize
            results[name][mode]=output
    return results,len(check.cache)
