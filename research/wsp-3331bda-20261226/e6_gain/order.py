"""Can the entire target be achieved by preserving every continuation ordering?"""
from exact import *
from replay import run,propose,exact
from scan import sep
from rounding import rounding
def centered(rows):
    mu=[sum(col)/3 for col in zip(*rows,strict=True)]
    return [x-y for row in rows for x,y in zip(row,mu,strict=True)]
def separator(f,weights,loc,scale):
    # Maximize the weighted necessary inequalities over the entire linear subspace.
    # The affine scale / common row need not be nonnegative, a superset of the claim.
    mult={int(i):round(float(weights[i])*2**54) for i in np.flatnonzero(weights>0)}
    total=sum(mult.values())
    assert min(mult.values())>=0 and total>0
    y=F(0)
    coeff=[[F(0)]*49 for _ in range(3)]
    for idx,a in mult.items():
        i,c=map(int,loc[idx])
        y-=a*upp(f,i,c,F(1),F(1),F(1,2**36))[0]
        for action,sign in ((int(f.A[i]),1),(c,-1)):
            if 1<=action<=3:
                for j,h in enumerate(f.h[i]):coeff[action-1][j]+=sign*a*h
    common=sum(sum(col)**2 for col in zip(*coeff,strict=True))/3
    v=centered(f.W[:3])
    crossed=sum(a*b for a,b in zip(v,sum(coeff,[]),strict=True))
    cap=common+(crossed**2/sum(x*x for x in v) if scale else 0)
    # Distance from stored update to the chosen subspace may be as large as 2^-36.
    # Frobenius norm of the discarded multiplier sum is bounded by 14*total.
    necessary=y-14*total*F(1,2**36)
    radius_sq=1-f.squares[1]
    assert cap>=0 and necessary>0
    bound=necessary**2-radius_sq*cap
    assert bound>0
    return dict(excluded=True,comparison_count=len(mult),certificate=sha(pack(mult)),
       relaxed_lower=float(necessary/total),squared_slack=float(bound/total**2),
       lower_norm=math.sqrt(float(necessary**2/cap)) if cap else None,
       strict_floor_100=math.floor(bound*2**100/total**2))
def go(f,w,A,r,L,loc,scale):
    # The 49 common directions are orthonormal. The optional centered scale is orthogonal.
    base=np.tile(np.eye(49),(3,1))/np.sqrt(3.)
    v=np.array(centered(f.W[:3]),float)
    if scale:base=np.column_stack((base,v/np.linalg.norm(v)))
    assert np.allclose(base.T@base,np.eye(base.shape[1]),rtol=0,atol=2e-14)
    # Reuse separation oracle by padding zero columns.
    n=base.shape[1]
    B=np.zeros_like(A)
    B[:,:n]=A@base
    u,d=sep(B,r,np.arange(n),L)
    if u is None:return separator(f,d,loc,scale)
    for margin in (2**-22,2**-26,2**-30):
        v1,d1=sep(B,r,np.arange(n),L,margin)
        if v1 is not None:break
    if v1 is None:return dict(excluded=False,unresolved=True)
    delta=base@v1[:n]
    factor=1+v1[n-1]/np.linalg.norm(v) if scale else 1
    model=propose(f,delta,f.b)
    verified=exact(f,model)
    ans=run(w,dict(E6=f.parent,candidate=model))['candidate']
    assert not ans['policy_mismatch'] and not ans['differs_goal']
    return dict(excluded=False,witness=verified,factor=factor,train=ans)
def main(base):
    f=Frozen(base)
    w=WorldBank(f)
    proof=rounding(f)
    b,A,r,t,loc,_,_=costs(f)
    assert all(w.kept[i] for i,c in loc)
    rec=dict(source=sha(Path(__file__).read_bytes()),arithmetic=proof,adopted=False)
    for scale,name in [(False,'common'),(True,'affine')]:
        rec[name]=a=go(f,w,A,r,1-b@b,loc,scale)
        print(name,{k:v for k,v in a.items() if k not in ('exact_signed_slack','train')},flush=True)
    print(dump(Path('order.json'),rec))
if __name__=='__main__':main(Path(sys.argv[1]))
