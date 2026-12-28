"""Two state-dependent mixture weights. Exact search over rounded action comparisons.
Only the integer action comparisons are exact. Settlement is binary64.
"""
import argparse
import hashlib
from itertools import combinations, product
from pathlib import Path
import json
import numpy as np
from joint import anchors, score_scalar
from mixtures import saddle
from sweep import action,load,fit,forward,softmax,crossings,settle,Fraction,SCALE,SCENARIOS,G


def library(pay):
    # Each hour is a base-3 code, earliest slot is the least significant trit.
    codes=np.arange(81)[:,None]//(3**np.arange(4))%3
    seq=np.array([0,1,-1])[codes]
    assert ((abs(seq).sum(1)<=2).sum()==33)
    values=[]
    for lag,fee in SCENARIOS:
        s=seq[:,None,:]
        data=pay[:,lag].reshape(30,4,2)
        x=np.where(s==0,0.,s*data[None,:,:,0]-data[None,:,:,1]-fee)
        lo=hi=0.
        for j in reversed(range(4)):
            lo=np.nan_to_num(np.clip(x[:,:,j]+G*lo,-4,4),nan=-4.)
            hi=np.nan_to_num(np.clip(x[:,:,j]+G*hi,-4,4),nan=4.)
        values.append(np.stack([np.nansum(x,2),lo,hi,np.isnan(x).sum(2)],axis=-1))
    return np.stack(values,axis=2).transpose(1,0,2,3),seq


def scores(book,codes):
    out=np.zeros((len(codes),12,3,4))
    for h in range(30):
        out[:,:,h//10]+=book[h,codes[:,h]]
    return out


def moves(ids,a,b,grid):
    n=np.array([x.numerator for x in grid],np.int64)[:,None,None]
    d=np.array([x.denominator for x in grid],np.int64)[:,None,None]
    assert max(abs(a).max(),abs(b).max())<=9*SCALE and d.max()<=8*9*SCALE
    z=(a[None]*(d-n)+b[None]*n).argmax(2)
    out=np.zeros((len(n),120),np.uint8)
    out[:,ids]=z
    return out.reshape(-1,30,4)


def compress(x):
    # First non-WAIT proposal from each starting slot. Fill zero if no such action.
    val=x*(3**np.arange(4)).astype(np.uint8)
    ret=np.zeros((*x.shape[:2],5),np.uint8)
    for j in reversed(range(4)):
        ret[:,:,j]=np.where(x[:,:,j]!=0,val[:,:,j],ret[:,:,j+1])
    return ret


def policy(ids,a,b,two,one,extra=None):
    first=moves(ids,a[:,1],b[:,1],two)
    second=moves(ids,a[:,0],b[:,0],one)
    if extra:
        ii,aa,bb=extra
        first=np.concatenate([first,moves(ii,aa[:,1],bb[:,1],two)],1)
        second=np.concatenate([second,moves(ii,aa[:,0],bb[:,0],one)],1)
    first=compress(first)[:,:,0]
    second=compress(second)
    def distinct(x):
        y=np.ascontiguousarray(x.reshape(len(x),-1))
        return np.sort(np.unique(y.view('V'+str(y.shape[1])).ravel(),return_index=True)[1])
    ii,jj=distinct(first),distinct(second)
    p,q=np.repeat(ii,len(jj)),np.tile(jj,len(ii))
    first=first[p]
    # If no first action, start after the last slot. A trit encodes slot and direction.
    nxt=np.full(55,4,int)
    for j in range(4):
        for t in (1,2):
            nxt[(3**j)*t]=j+1
    assert all(nxt[(3**j)*t]==j+1 for j in range(4) for t in (1,2))
    code=first+second[q[:,None],np.arange(first.shape[1])[None],nxt[first]]
    unique=distinct(code)
    return code[unique],p[unique],q[unique]


def test():
    rng=np.random.default_rng(20261214)
    n=0
    for _ in range(5):
        i=np.arange(90)
        a,b=rng.integers(-12,13,(2,len(i),2,3))
        a[:,:,0]=b[:,:,0]=0
        pa=rng.normal(size=(120,3,2))
        pa[4::11]=np.nan
        book,seq=library(pa)
        g=[Fraction(x,10) for x in range(11)]
        sets,p,q=policy(i,a,b,g,g)
        refs=set()
        for u,v in product(g,g):
            r=2
            xs=[]
            for j in range(120):
                if j%4==0: r=2
                use=u if r==2 else v
                step=0
                if r and j<len(i):
                    row=[int(x)*(1-use)+int(y)*use for x,y in zip(a[j,r-1],b[j,r-1])]
                    step=(0,1,-1)[row.index(max(row))]
                xs.append(step)
                r-=abs(step)
            refs.add(tuple(xs))
            n+=1
        assert {tuple(seq[c].ravel()) for c in sets}==refs
        actions=seq[sets].reshape(-1,120)
        np.testing.assert_allclose(scores(book,sets),settle(actions,pa),rtol=0,atol=1e-10)
        for k in range(min(2,len(sets))):
            np.testing.assert_allclose(scores(book,sets[k:k+1])[0],score_scalar(actions[k],pa),rtol=0,atol=1e-10)
    return n


def grids(a,b):
    return (crossings(a[:,1:],b[:,1:]),crossings(a[:,:1],b[:,:1]))


def good(s):
    return (s[:,:,3]==0).all(1)&(s[:,:,:2]>0).all((1,2))


def describe(book,seq,codes):
    sums=scores(book,codes).sum(2)
    complete=(sums[:,:,3]==0).all(1)
    gc=(sums[:,:,0]>0).all(1)
    gu=(sums[:,:,1]>0).all(1)
    eligible=np.flatnonzero(complete)
    v=dict(total=len(codes),nominal_complete=int((sums[:,5,3]==0).sum()),
           complete=int(complete.sum()),cash=int((complete&gc).sum()),
           ndu=int((complete&gu).sum()),joint=int(good(sums).sum()))
    v.update(min_nominal_missing=int(sums[:,5,3].min()),
           nominal_lower_positive=int((sums[:,5,1]>0).sum()),
           nominal_upper_positive=int((sums[:,5,2]>0).sum()),
           worst_case_positive_lower=int((sums[:,:,1]>0).all(1).sum()),
           worst_case_positive_upper=int((sums[:,:,2]>0).all(1).sum()),
           best_min_lower=float(sums[:,:,1].min(1).max()),
           best_min_upper=float(sums[:,:,2].min(1).max()))
    if len(eligible):
        z=sums[eligible]
        i=np.argmax(z[:,:,1].min(1))
        v.update(best_worst_ndu=float(z[i,:,1].min()),worst_cash_there=float(z[i,:,0].min()))
        v['daily_joint']=int((scores(book,codes[eligible])[:,:,:,:2]>0).all((1,2,3)).sum())
        joint=z[(z[:,:,:2]>0).all((1,2))]
        if len(joint):
            v['best_worst_ndu_positive_cash']=float(joint[:,:,1].min(1).max())
        d=saddle(scores(book,codes[eligible])[:,:,:,:2].reshape(len(z),-1))
        v['random_daywise']={k:d[k] for k in ('verified_lower','verified_upper','lower','upper')}
    if len(codes)==1:
        x=seq[codes[0]]
        v.update(nominal=sums[0,5].tolist(),calls=int((x==1).sum()),puts=int((x==-1).sum()))
    return v


def evaluate(path):
    validation_checks=test()
    m=load(path)
    prior,models=fit(m)
    probs={k:softmax(forward(m,x),axis=1) for k,(x,_) in models.items()}
    probs['prior']=np.broadcast_to(prior,m['z'].shape)
    ci,cp,cy=anchors(m,probs,1)
    cb,seq=library(cy)
    best=None
    cseen=set()
    complete_C={}
    edges=0
    for l,r in combinations(cp,2):
        x,y=grids(cp[l],cp[r])
        cc,p,q=policy(ci,cp[l],cp[r],x,y)
        sums=scores(cb,cc).sum(2)
        for j in np.flatnonzero((sums[:,:,3]==0).all(1)):
            complete_C.setdefault(cc[j].tobytes(),(l,r,x[p[j]],y[q[j]]))
        goodix=np.flatnonzero(good(sums))
        edges+=int(bool(len(goodix)))
        for j in goodix:
            u,v=x[p[j]],y[q[j]]
            cseen.add(cc[j].tobytes())
            key=(sums[j,:,1].min(),sums[j,:,0].min(),-abs(u-v),-u,-v)
            if best is None or key>best[0]:
                best=(key,l,r,u,v)
    assert best
    key,l,r,u,v=best
    # A mixture of individually complete C paths need not require individual positivity.
    ordered=sorted(complete_C)
    co=np.frombuffer(b''.join(ordered),dtype=np.uint8).reshape(-1,30)
    dist=saddle(scores(cb,co)[:,:,:,:2].reshape(len(co),-1))
    fi,fp,fy=anchors(m,probs,2)
    fb,seq=library(fy)
    out=dict(test_checks=validation_checks,selection=dict(left=l,right=r,two=str(u),one=str(v),
             C_worst_ndu=key[0],C_worst_cash=key[1],
             F=describe(fb,seq,policy(fi,fp[l],fp[r],[u],[v])[0])),
             C_edges=edges,C_distinct_pass=len(cseen))
    bad=0
    eff=np.zeros((12,3,4))
    for i,w in dist['support']:
        a,b,s,t=complete_C[ordered[i]]
        act=policy(fi,fp[a],fp[b],[s],[t])[0]
        val=scores(fb,act)[0]
        bad+=int(val[:,:,3].max()>0)
        eff+=float(Fraction(w))*val
    out['C_randomized']=dict(C_count=len(co),C_daywise=[dist['lower'],dist['upper']],
          support=len(dist['support']),incomplete_support_F=bad,
          F_expected_nominal=eff.sum(1)[5].tolist(),F_worst_daily_ndu_upper=float(eff[:,:,2].min()))
    # Only after the frozen selection, use C/F union for set identification.
    joint_complete=set()
    both=set()
    fseen=set()
    paired=set()
    ccheck=set()
    diagonal=[set(),set()]
    # The diagonal is the previous one-weight model. Check inclusion path by path.
    def as_arr(s):
        return np.frombuffer(b''.join(sorted(s)),dtype=np.uint8).reshape(-1,30)
    for l,r in combinations(cp,2):
        a=np.concatenate([cp[l],fp[l]])
        b=np.concatenate([cp[r],fp[r]])
        x,y=grids(a,b)
        cf,p,q=policy(ci,cp[l],cp[r],x,y,(fi,fp[l],fp[r]))
        cvalid=np.array([v[:30].tobytes() in cseen for v in cf])
        fseen.update(v[30:].tobytes() for v in cf)
        maybe=cf[[v[:30].tobytes() in complete_C for v in cf]]
        if len(maybe):
            pair_known=(scores(fb,maybe[:,30:])[:,:,:,3]==0).all((1,2))
            joint_complete.update(v.tobytes() for v in maybe[pair_known])
        for v in cf[cvalid]:
            ccheck.add(v[:30].tobytes())
            both.add(v.tobytes())
            paired.add(v[30:].tobytes())
        for i,(ids,values) in enumerate([(ci,cp),(fi,fp)]):
            uniform=action(ids,values[l],values[r],crossings(values[l],values[r]))
            cv=np.where(uniform==-1,2,uniform).reshape(-1,30,4)
            cv=(cv*(3**np.arange(4))).sum(-1).astype(np.uint8)
            if i==0: cv=cv[good(scores(cb,cv).sum(2))]
            diagonal[i].update(v.tobytes() for v in cv)
    assert cseen==ccheck
    assert diagonal[0]<=cseen and diagonal[1]<=fseen
    assert [len(a) for a in diagonal]==[59,5901]
    out['shared_subset_sizes']=[len(a) for a in diagonal]
    out.update(CF_distinct=len(both),F_from_C=describe(fb,seq,as_arr(paired)),
               F_oracle=describe(fb,seq,as_arr(fseen)))
    out['complete_CF']=dict(pairs=len(joint_complete))
    if joint_complete:
        paths=np.frombuffer(b''.join(sorted(joint_complete)),dtype=np.uint8).reshape(-1,60)
        data=np.concatenate([scores(cb,paths[:,:30]),scores(fb,paths[:,30:])],axis=2)[:,:,:,:2]
        for name,mat in [('six_days',data),('two_segments',data.reshape(len(data),12,2,3,2).sum(3))]:
            d=saddle(mat.reshape(len(data),-1))
            out['complete_CF'][name]=[d['lower'],d['upper']]
            i,b,k=np.unravel_index(mat.max(axis=0).argmin(),mat.shape[1:])
            maximum=float(mat[:,i,b,k].max())
            out['complete_CF'][name+'_one_column']=dict(
                lag_ms=(1,250,1000)[SCENARIOS[i][0]],fee=SCENARIOS[i][1],
                block_index=int(b),metric=('cash','NDU')[k],upper=maximum)
            out['complete_CF'][name+'_dual']=d['stress']
        out['complete_CF']['digest']=hashlib.sha256(paths.tobytes()).hexdigest()
        for saved,ps,book in [(cy,paths[:,:30],cb),(fy,paths[:,30:],fb)]:
            actual=np.array([score_scalar(seq[c].ravel(),saved) for c in ps])
            np.testing.assert_allclose(scores(book,ps),actual,rtol=0,atol=1e-10)
    return out


if __name__=='__main__':
    if not __debug__: raise SystemExit('Use normal Python')
    parser=argparse.ArgumentParser()
    parser.add_argument('R13',type=Path,nargs='?')
    args=parser.parse_args()
    print(json.dumps(evaluate(args.R13) if args.R13 else dict(checks=test()),indent=2,allow_nan=False))
