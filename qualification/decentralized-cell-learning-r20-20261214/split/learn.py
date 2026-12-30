"""Split a local ridge readout by residual benefit. Public simulated messages only."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
V=D.parent/'views'
if not V.exists():V=D.parent/'r20/views'
sys.path.insert(0,str(V))
from words import (d, sha, np, json, Corpus, endpoints, isolate, converge,
                   ALL, N, metrics, bootstrap, DOMAIN, DOMAINS)
from scipy.sparse import csr_matrix, hstack
from scipy.linalg import cho_factor,cho_solve

P=574
K=27

def plus(a,l):
    x=a.copy()
    x.flat[::len(a)+1]+=l
    return x

def factor(a):
    return cho_factor(a,check_finite=False)

def apply(h,r):
    return cho_solve(h,r,check_finite=False)

def norm(a):
    return np.square(a).sum()

def stats(x,y):
    return (x.T@x).toarray(),x.T@y

def block(x,y,mask):
    a,b=stats(x[mask],y[mask])
    return a,b

def feasible(x,owner):
    bits=(x[:,np.r_[0:61,62:P]]>0).toarray()
    assert len(np.unique(owner))>=8
    sz=bits.sum(0)
    own=np.stack([np.any(bits[owner==u],axis=0) for u in np.unique(owner)]).sum(0)
    other=np.stack([np.any(~bits[owner==u],axis=0) for u in np.unique(owner)]).sum(0)
    ok=np.flatnonzero((sz>=128)&(len(bits)-sz>=128)&(own>=8)&(other>=8))
    assert 47 in ok and np.any(ok>=61)
    return bits[:,ok],ok,sz[ok]

def score(x,err,bits,g):
    # For each j compute X' diag(z_j) (Y-XW), and whiten with the same Hessian.
    # Exploit sparse feature and gate support and subtract the common statistic.
    b=csr_matrix(bits,dtype=float)
    common=x.T@err
    a=np.stack([2*(b.T@x.multiply(y[:,None])).toarray() for y in err.T],axis=-1)
    a-=common[None,:,:]
    p=x.shape[1]
    rhs=a.transpose(1,0,2).reshape(p,-1)
    sol=apply(factor(plus(g,32)),rhs)
    gains=(rhs*sol).sum(0).reshape(len(a),K).sum(1)
    assert np.all(gains>=0)
    return gains

def gates(b,ok,sz,s,f,n):
    def best(good):
        idx=np.flatnonzero(good)
        return idx[s[idx].argmax()]
    return {
        'learned': s.argmax(),
        'fixed_47':best(ok==47),
        'without_47':best(ok!=47),
        'lex_only':best(ok>=61),
        'balance':np.abs(2*sz-n).argmin(),
        'random':np.random.default_rng((20261214,f)).integers(len(ok))
    }

def solve_gate(x,y,b,g,c,a,w,recheck=False):
    high,cy=block(x,y,b)
    t=2*high-g
    u=2*cy-c
    # A and B are the Hessians on W and D, C the cross term.
    j=u-t@w
    dw=apply(factor(plus(g,32)),j)
    v=apply(a,t)
    schur=plus(g,32)-t@v
    change=apply(factor(schur),j)
    common=w-v@change
    gain0=float((j*dw).sum())
    gain=float((j*change).sum())
    assert gain>=gain0-1e-7
    if recheck:
        z=x.multiply((2*b.astype(float)-1)[:,None])
        xx=hstack((x,z),format='csr')
        h,r=stats(xx,y)
        h[:P,:P]=plus(h[:P,:P],2)
        h[P:,P:]=plus(h[P:,P:],32)
        flat=apply(factor(h),r)
        assert np.max(abs(flat-np.vstack((common,change))))<1e-8
        base=norm(y-x@w)+2*norm(w)
        assert abs(base-norm(y-xx@flat)-2*norm(common)-32*norm(change)-gain)<1e-7
        assert abs(base-norm(y-x@w-z@dw)-2*norm(w)-32*norm(dw)-gain0)<1e-7
    return common,change,dw,gain0,gain,high,cy

def service(x,b,w,diff):
    # Materialize only the selected path per event after compiling the two heads.
    heads=w-diff,w+diff
    out=np.empty((len(b),K))
    for j,mask in enumerate((~b,b)):out[mask]=x[mask]@heads[j]
    assert np.max(abs(out-(x@w+(2*b.astype(float)-1)[:,None]*(x@diff))))<1e-8
    return out

def gate_type(k):
    return 'confirm' if k==47 else 'state' if k<61 else 'word'

def fold(tr,te,f,L):
    def inputs(rows):
        return csr_matrix(np.column_stack((d.X[rows],np.ones(len(rows)),L[rows,:512])))
    x=inputs(tr);q=inputs(te);y=d.Y[tr]
    shard=[d.source[tr]==u for u in sorted(set(d.source[tr]))]
    assert len(shard)==3
    g,c=stats(x,y)
    shard_g,shard_c=zip(*(block(x,y,m) for m in shard))
    assert np.max(abs(sum(shard_g)-g))<1e-8 and np.max(abs(sum(shard_c)-c))<1e-8
    a=factor(plus(g,2))
    w=apply(a,c)
    bits,ok,sz=feasible(x,d.owner[tr])
    s=score(x,y-x@w,bits,g)
    chosen=gates(bits,ok,sz,s,f,len(tr))
    info=dict(fold=f,train=len(tr),candidates=len(ok),state=int((ok<61).sum()),
              selector={k:gate_type(ok[i]) for k,i in chosen.items()})
    packed={}
    out={'shared':q@w,'single_4':q@apply(factor(plus(g,4)),c)}
    route=None
    for name,h in chosen.items():
        col=ok[h]+int(ok[h]>=61)
        b=bits[:,h]
        bit=q[:,col].toarray().ravel()>0
        if h not in packed:packed[h]=solve_gate(x,y,b,g,c,a,w,name=='learned')
        shared,diff,frozen,gain0,gain,high,cy=packed[h]
        assert abs(s[h]-gain0)<1e-7
        out[name]=service(q,bit,shared,diff)
        if name!='learned':continue
        route=bit
        h0,h1=zip(*(block(x,y,m&b) for m in shard))
        assert np.max(abs(sum(h0)-high))<1e-8 and np.max(abs(sum(h1)-cy))<1e-8
        info.update(split_train=int(sz[h]),split_test=int(bit.sum()),
                    frozen_gain=round(gain0,6),joint_gain=round(gain,6))
        out['freeze']=service(q,bit,w,frozen)
        out['swap']=service(q,~bit,shared,diff)
        out['remove']=q@shared
        assert np.array_equal(out[name],service(q,~bit,shared,-diff))
        out['independent_4']=service(q,bit,
            (apply(factor(plus(g-high,4)),c-cy)+apply(factor(plus(high,4)),cy))/2,
            (apply(factor(plus(high,4)),cy)-apply(factor(plus(g-high,4)),c-cy))/2)
        lo=apply(factor(plus(g-high,1)),c-cy)
        hi=apply(factor(plus(high,1)),cy)
        out['independent']=service(q,bit,(lo+hi)/2,(hi-lo)/2)
        # Solve the alternative jointly with D penalty 2 to verify its identity.
        cross=2*high-g
        v=apply(a,cross)
        h2=apply(factor(plus(g,2)-cross@v),2*cy-c-cross@w)
        assert np.max(abs(h2-(hi-lo)/2))<1e-8
        assert np.max(abs(w-v@h2-(hi+lo)/2))<1e-8
    assert route is not None
    assert all(np.isfinite(v).all() for v in out.values())
    return info,out,route

def run(tau):
    prior=json.loads((V/'words.json').read_bytes())
    pins={p.name:sha(p.read_bytes()) for p in [D/'design.md',D/'learn.py',V/'words.json',
          V/'words.py',V/'prefix.py',V/'sweeps.py',V/'evaluate.py',V/'solve.py']}
    starts=endpoints(tau);corpus=Corpus(tau)
    logs=[];pred={};branch=np.full(N,-1)
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        tr,sizes,L=converge(corpus,starts,tr,te)
        assert sizes==prior['sizes'][f]
        info,out,b=fold(tr,te,f,L)
        assert (branch[te]<0).all()
        branch[te]=b
        for name,v in out.items():
            p=pred.setdefault(name,np.full(N,-1))
            p[te]=v.argmax(1)
        info['metrics']={name:metrics(p,te) for name,p in pred.items()}
        logs.append(info)
        print(f,len(tr),info['candidates'],info['selector']['learned'],file=sys.stderr,flush=True)
    assert (branch>=0).all() and all((v>=0).all() for v in pred.values())
    groups={'all':ALL,**{k:ALL[DOMAIN==i] for i,k in enumerate(DOMAINS)}}
    for j in (0,1):
        groups[f'branch_{j}']=ALL[branch==j]
        for i,k in enumerate(DOMAINS):groups[f'{k}_{j}']=ALL[(branch==j)&(DOMAIN==i)]
    return dict(pins=pins,panel=corpus.audit,folds=logs,
        metrics={g:{k:metrics(p,r) for k,p in pred.items()} for g,r in groups.items()},
        vs={k:bootstrap(p,pred['learned'],ALL) for k,p in pred.items() if k!='learned'},
        weights=dict(active=P*K,compiled=2*P*K),
        first_pass_dense_upload_bytes=[3*8*row['candidates']*P*K for row in logs])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
