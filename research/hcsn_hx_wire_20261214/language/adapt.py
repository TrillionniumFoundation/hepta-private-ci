"""Counted suffix keys and online mixtures. Use run_direct's audited sender."""
import hashlib
import json
import sys
import zlib
import struct
from time import perf_counter as now
import numpy as np
from run_direct import run

# Checkpoint format with separate little-endian count and delta streams.
def checkpoint(prior,tables):
    b=bytearray(struct.pack("<HH",len(prior),len(tables)))
    b.extend(prior.astype("<f8").tobytes())
    for keys,count,*_ in tables:
        b.extend(struct.pack("<I",len(keys)))
        b.extend(np.diff(keys,prepend=np.uint64(0)).astype("<u8").tobytes())
        b.extend(count.astype("<u4").tobytes())
    return zlib.compress(b,6)

def restore(blob):
    b=zlib.decompress(blob)
    v,k=struct.unpack_from("<HH",b)
    pos=4
    prior=np.frombuffer(b,"<f8",v,pos)
    pos+=8*v
    tables=[]
    for _ in range(k):
        n=struct.unpack_from("<I",b,pos)[0]
        pos+=4
        keys=np.cumsum(np.frombuffer(b,"<u8",n,pos))
        pos+=8*n
        count=np.frombuffer(b,"<u4",n,pos)
        pos+=4*n
        ctx,start,types=np.unique(keys>>7,return_index=True,return_counts=True)
        totals=np.add.reduceat(count,start)
        tables.append((keys,count,ctx,types,totals))
    assert pos==len(b)
    return prior,tables

def continuation(tables,i):
    nxt=tables[i+1][0]
    tail=nxt&((1<<(7*(i+2)))-1)
    key,count=np.unique(tail,return_counts=True)
    ctx,start,types=np.unique(key>>7,return_index=True,return_counts=True)
    return key,count,ctx,types,np.add.reduceat(count,start)

def fit(ns,data,v):
    """Select static interpolated continuation model by validation BPC only."""
    train,valid=data
    tabs=[ns['fit_level'](*train,k) for k in range(1,9)]
    # Unigram continuation counts, with full support.
    base=np.bincount((tabs[0][0]&127).astype(int),minlength=v)+.5
    base/=base.sum()
    vv=base[valid[1]]
    result=[]
    ds=(.5,.6,.7,.8,.9)
    post={d:vv.copy() for d in ds}
    for i in range(8):
        o=ns["lookup"](tabs[i],*valid,i+1)
        for d in ds:
            p=ns["advance"](post[d],o,1,d)
            result.append((float(-np.log2(p).mean()),i+1,d))
        if i!=7:
            alt=ns["lookup"](continuation(tabs,i),*valid,i+1)
            for d in ds:
                post[d]=ns["advance"](post[d],alt,1,d)
    best,k,d=min(result)
    packed=checkpoint(base,[continuation(tabs,i) for i in range(k-1)]+[tabs[k-1]])
    return (best,k,d),packed,[min(x for x in result if x[1]==j) for j in range(1,9)]

def frozen(ns,base,tables,d,z):
    p=base[z[1]]
    for k,tab in enumerate(tables,1):
        p=ns['advance'](p,ns['lookup'](tab,*z,k),1,d)
    return p

def adaptive(x,y,static,carry,length=128):
    # Factorized lazy update of conditional categorical probabilities.
    # Read all previous keys in the permitted window, then write once.
    coeff=(.5,2.,8.,32.,128.,512.)
    gain=np.array(coeff)
    ordered=np.empty((len(y),len(gain)+1))
    counts={}
    totals={}
    peak=0
    for j,(key,target) in enumerate(zip(map(int,x),map(int,y))):
        if not carry and j%length==0:
            counts.clear()
            totals.clear()
        p=static[j]
        ordered[j,0]=p
        # Prefix '1' marks order so leading zero symbols stay distinguishable.
        addresses=[]
        for k in range(min(j%length+1,8)+1):
            radix=1<<(7*k)
            idx=radix+(key&(radix-1))
            a=(idx<<7)|target
            c,n=counts.get(a,0),totals.get(idx,0)
            if n:
                p=(c+gain*p)/(n+gain)
            addresses.append((idx,a,c,n))
        ordered[j,1:]=p
        for idx,a,c,n in addresses:
            counts[a]=c+1
            totals[idx]=n+1
        peak=max(peak,len(counts))
    return ordered,peak

def mixture(probs):
    # Product of per-symbol Bayes factors via log-sum-exp.
    acc=np.cumsum(np.log(probs),0)
    loge=np.logaddexp.reduce(acc,axis=1)-np.log(acc.shape[1])
    nll=-np.diff(loge,prepend=0.)/np.log(2.)
    per=-np.log2(probs).mean(0)
    assert nll.min()>=-1.e-10
    assert nll.sum()<=len(nll)*per.min()+np.log2(len(per))+1e-6
    return nll,per

def main(path=None):
    ns=run(path)
    parts,v=ns["corpus"]()
    f=ns["make_coder"]()
    data=[]
    for i,x in enumerate(parts):
        n=len(x)-1 if i==0 else (len(x)-1)//128*128
        addr,_=ns["through"](f,x[:n])
        data.append((addr,x[1:n+1].astype(np.uint64)))
    at=now()
    (val,k,d),packed,trace=fit(ns,data[:2],v)
    result=dict(hash=ns["HASH"],val=val,k=k,d=d,trace=trace,fit_select_pack_s=now()-at,
                payload=len(packed),sha256=hashlib.sha256(packed).hexdigest())
    base,tables=restore(packed)
    assert checkpoint(base,tables)==packed
    test=data[2]
    static=frozen(ns,base,tables,d,test)
    assert abs(-np.log2(frozen(ns,base,tables,d,data[1])).mean()-val)<1.e-12
    result['frozen_bpc']=float(-np.log2(static).mean())
    for carry in (False,True):
        t=now()
        pred,peak=adaptive(*test,static,carry)
        if carry:
            loss,experts=mixture(pred)
        else:
            loss=np.concatenate([mixture(z)[0] for z in np.split(pred,len(pred)//128)])
            experts=-np.log2(pred).mean(0)
        result["carry" if carry else "reset"]=dict(
            mixture_bpc=float(loss.mean()),experts=experts.tolist(),peak_pair_keys=peak,
            score_s=now()-t,chunks=[float(g.mean()) for g in np.array_split(loss,15)])
        # Changing an unseen suffix must not change any earlier predictions.
        end=1000
        half,_=adaptive(test[0][:end],test[1][:end],static[:end],carry)
        assert np.array_equal(pred[:end],half)
    return result

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),allow_nan=False,indent=2))
