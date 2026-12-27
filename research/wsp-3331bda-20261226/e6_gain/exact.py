"""Exact support lower bound for a fixed Belief row and positive-flow target actions."""
import itertools,math
from gain import *
from columns import costs
def exact_upper(f,left,right,bank,err,divisor=2**90):
    # Cauchy-Schwarz cut. All multipliers are nonnegative, normalized exactly.
    mass=sum(left.values())
    assert mass>0 and min(left.values())>=0
    r=F(0)
    g=[F(0) for _ in range(147)]
    for idx,a in left.items():
        i,c=map(int,bank[idx])
        t=int(f.A[i])
        # The constant contains the unchanged parent Q and the final B17 value.
        assert f.targets[f.keys[i]]==t
        k,unused=upp(f,i,c,F(1),F(1),err)
        r-=a*k
        h=f.h[i]
        for action,sign in [(t,1),(c,-1)]:
            if 1<=action<=3:
                base=(action-1)*49
                for j,x in enumerate(h):g[base+j]+=a*sign*x
    # max possible storage of error is taken against the proposed exclusion
    if r<=0:return None
    rem=1-f.squares[1]
    assert rem>0
    scale=F(divisor,mass**2)
    threshold=math.floor(r*r*scale/rem)
    mags=[math.ceil(x*x*scale) for x in g]
    must=threshold-sum(mags[j] for j in right)
    if must<=0:return None
    return must,mags
def cover(f,worlds,root):
    b,A,r,t,loc,mask,new=costs(f)
    assert all(worlds.kept[i] for i,c in loc)
    orig=[i for i,x in enumerate(sum(f.D[:3],[])) if x!=0]
    free=sorted(set(range(147))-set(orig))
    assert len(free)==101 and new.tolist()==free and mask.tolist()==orig
    raw=(root/'cuts.bin').read_bytes()
    z=np.frombuffer(raw,dtype='<f8').reshape(-1,len(r))
    assert np.isfinite(z).all() and (z>=0).all()
    total=math.comb(len(free),3)
    sup=list(itertools.combinations(free,3))
    assert total==len(sup)
    def verify(err):
        todo=sup
        records=[]
        for row,d in enumerate(z):
            ix=np.flatnonzero(d>0)
            left={int(i):round(float(d[i])*2**54) for i in ix}
            test=exact_upper(f,left,orig,loc,err)
            if test is None:continue
            rr,q=test
            after=[(i,j,k) for i,j,k in todo if q[i]+q[j]+q[k]>=rr]
            if len(after)<len(todo):
                records.append([row,len(todo)-len(after),len(left),sha(pack([rr,q]))])
            todo=after
            if not todo:break
        return dict(covered=total-len(todo),total=total,used=len(records),inequalities=sum(x[2] for x in records),
                    check=sha(pack(records)),pair_slack=str(err),excluded=not todo)
    for err in (F(1,2**36),F(1,2**46),F()):
        res=verify(err)
        if res['excluded']:break
    result=dict(lower=res,raw=sha(raw),available=len(z),old=len(orig),outside=len(free),
        reachable_inequalities=len(loc),source=sha(Path(__file__).read_bytes()))
    print(result,flush=True)
    return result
if __name__=='__main__':
    f=Frozen(Path(sys.argv[1]))
    w=WorldBank(f)
    out=cover(f,w,Path(sys.argv[2]))
    print(dump(Path('exact.json'),out))
