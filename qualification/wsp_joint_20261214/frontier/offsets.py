"""Complete two-intercept intervention for a fixed research controller.
Acts after the seven-category expectation and before the WAIT comparison.
"""
from pathlib import Path
import json
import sys
import numpy as np
from itertools import combinations
from rights import scores, library, good, compress, saddle, score_scalar
from sweep import load, fit, forward, softmax, advantage, SCALE


def pack(m,p,block):
    mask=m['ids']//120==block
    ids=m['ids'][mask]%120
    q=np.rint(advantage(m,p[mask],mask)*SCALE).astype('int64')
    assert np.all(q[:,:,0]==0)
    return ids,q


def grid(batches,r):
    maxes=np.concatenate([q[:,r,1:].max(-1) for _,q in batches])
    # For every two adjacent thresholds, keep a point in the open interval.
    # Integer representatives suffice since only the strict sign matters.
    return np.unique(np.r_[0,-maxes,-maxes+1])


def table(batches,r,shifts):
    out=[]
    for ids,q in batches:
        x=q[:,r,1:]
        active=(shifts[:,None]+x.max(-1))>0
        moves=np.zeros((len(shifts),120),np.uint8)
        moves[:,ids]=active*(1+x.argmax(-1))
        out.append(moves.reshape(-1,30,4))
    return compress(np.concatenate(out,axis=1))


def unique(x):
    u=np.ascontiguousarray(x.reshape(len(x),-1))
    return np.sort(np.unique(u.view('V'+str(u.shape[1])).ravel(),return_index=True)[1])


def enumerate_codes(batches,offset=None):
    x,y=[grid(batches,r) for r in (1,0)] if offset is None else [[t] for t in offset]
    x,y=[np.array(sorted(a,key=lambda w:(abs(w),w))) for a in (x,y)]
    a,b=table(batches,1,x)[:,:,0],table(batches,0,y)
    i,j=unique(a),unique(b)
    i,j=np.repeat(i,len(j)),np.tile(j,len(i))
    first=a[i]
    follow=np.full(55,4,int)
    for r in range(4):
        follow[3**r]=follow[2*3**r]=r+1
    codes=first+b[j[:,None],np.arange(a.shape[1]),follow[first]]
    # Two full action paths may coincide even when the planned but unreached
    # one-right decisions differ. Retain the minimum L1 integer representative.
    order=np.lexsort((y[j],x[i],abs(y[j])+abs(x[i])))
    keep=order[unique(codes[order])]
    return codes[keep],np.stack([x[i[keep]],y[j[keep]]],1)


def scalar(batch,offset):
    ids,rows=batch
    q=dict(zip(ids,rows))
    path=[]
    for t in range(120):
        if t%4==0: r=2
        s=0
        if t in q and r:
            v=q[t][r-1].copy()
            v[1:]+=offset[2-r]
            s=(0,1,-1)[v.argmax()]
        path.append(s)
        r-=abs(s)
    return np.array(path)


def test():
    rng=np.random.default_rng(1999)
    checks=0
    for _ in range(3):
        batches=[]
        for n in [113,118]:
            q=rng.integers(-4,5,(n,2,3))
            q[:,:,0]=0
            batches.append((np.sort(rng.choice(120,n,replace=False)),q))
        paths,delta=enumerate_codes(batches)
        seen=set()
        refs={}
        for i in range(-6,7):
            for j in range(-6,7):
                key=np.concatenate([scalar(b,(i,j)) for b in batches]).astype('int8').tobytes()
                refs.setdefault(key,[]).append(abs(i)+abs(j))
                checks+=1
        _,seq=library(rng.normal(size=(120,3,2)))
        for path,offset in zip(paths,delta):
            x=seq[path].ravel()
            key=x.astype('int8').tobytes()
            assert key not in seen and min(refs[key])==abs(offset).sum()
            seen.add(key)
            assert np.array_equal(x,np.concatenate([scalar(b,offset) for b in batches]))
        assert seen==refs.keys()
    return checks


def report(z):
    return dict(positive=int(good(z.sum(2)).sum()),
                complete=int((z[:,:,:,3]==0).all((1,2)).sum()),count=len(z),
                daily_positive=int(((z[:,:,:,:2]>0).all((1,2,3))&(z[:,:,:,3]==0).all((1,2))).sum()))


def experiment(m,p):
    ci=pack(m,p,1)
    cpay=m['pay'][120:240]
    cb,seq=library(cpay)
    C,weights=enumerate_codes([ci])
    c=scores(cb,C)
    sums=c.sum(2)
    selected=np.flatnonzero(good(sums))
    sel=None
    if len(selected):
        best=max(selected,key=lambda i:(sums[i,:,1].min(),sums[i,:,0].min(),-abs(weights[i]).sum(),-i))
        sel=weights[best]
    out={'C':report(c)}
    fi=pack(m,p,2)
    fpay=m['pay'][240:]
    fb,_=library(fpay)
    if sel is not None:
        # Write a pair of integer decision offsets to a private research buffer.
        buf=bytearray(16)
        try:
            buf[:]=np.asarray(sel,'<i8').tobytes()
            w=np.frombuffer(buf,'<i8').copy()
            paths,_=enumerate_codes([ci,fi],w)
            assert np.array_equal(paths[0,:30],C[best])
            for batch,offset in [(ci,0),(fi,30)]:
                assert np.array_equal(seq[paths[0,offset:offset+30]].ravel(),scalar(batch,w))
            x=scores(fb,paths[:,30:])
            np.testing.assert_allclose(x[0],score_scalar(scalar(fi,w),fpay),rtol=0,atol=1e-10)
            out['C_pick']=dict(two=int(w[0]),one=int(w[1]),c_ndu=float(sums[best,:,1].min()),
                c_cash=float(sums[best,:,0].min()),F=report(x),nominal=x.sum(2)[0,5].tolist())
        finally:
            buf[:]=bytes(16)
            assert bytes(buf)==bytes(16)
    shared,_=enumerate_codes([ci,fi])
    cf=scores(cb,shared[:,:30])
    ff=scores(fb,shared[:,30:])
    full=(cf[:,:,:,3]==0).all((1,2))&(ff[:,:,:,3]==0).all((1,2))
    assert full.any()
    ev=ff[unique(shared[:,30:])]
    cgood=good(cf.sum(2))
    eligible=shared[cgood,30:]
    out['C_to_F']=report(scores(fb,eligible[unique(eligible)])) if len(eligible) else None
    out['F_oracle']=report(ev)
    both=np.concatenate([cf[full],ff[full]],2)[:,:,:,:2]
    out['complete_two_segments']=len(both)
    out['same_parameters_both_positive']=int((good(cf.sum(2))&good(ff.sum(2))).sum())
    assert (both==0).all((1,2,3)).any()
    for name,x in [('two_segments',both.reshape(len(both),12,2,3,2).sum(3)),('six_days',both)]:
        g=saddle(x.reshape(len(both),-1))
        out[name+'_random']=[g['lower'],g['upper']]
    return out


def main(path):
    checks=test()
    m=load(path)
    prior,models=fit(m)
    raw=softmax(m['logits'],axis=1)
    p={'source':raw,'affine':m['beta']+m['alpha']*raw,
       'prior':np.broadcast_to(prior,raw.shape)}
    for k in ['direct_label_0.125','adam_ce_0.125','direct_gross_0.125','adam_gross_0.125']:
        p[k]=softmax(forward(m,models[k][0]),axis=1)
    return dict(scale=SCALE,tests=checks,arms={k:experiment(m,v) for k,v in p.items()})


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1])) if len(sys.argv)>1 else {'tests':test()},indent=2,allow_nan=False))
