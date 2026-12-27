"""Prove per-support single-network impossibility or sufficiency without fitting on labels."""
from pool import (F,np,check,BASE,CTX,Graph,tag,serial,singleton,record,sys,Counter,
                  incidents,RADIUS,HERE,json,attempt,clock)
from ordered import Ordered
from cascade import M
from matrix import Constraints,integer
from scalar import permits
from bisect import bisect_right

def verify_negative(s,j,ev,target):
    if ev['kind']=='one':
        pairs=[(F(1),ev['scenario'])]
    else:
        assert ev['kind']=='two'
        v=F(ev['weight'])
        assert 0<v<1
        pairs=[(v,ev['left']),(1-v,ev['right'])]
    num=1 if len(pairs)==1 else pairs[0][0].denominator
    old=integer([0]*s.g.T)
    changed=old.copy()
    for prob,(w,flags) in pairs:
        assert 0<=w<len(s.g.words) and 0<=flags<1<<(2*len(s.g.branch))
        counts=integer(s.proc.masses(w,flags))*int(prob*num)
        b=s.g.signs[w]
        old+=s.origin[b]@counts
        changed+=(s.origin[b]+s.A[b,:,:,j])@counts
    offset=integer(s.knots)*num*s.proc.d
    low=4*old-offset
    high=4*changed-offset
    difference=F(max(high)-max(low),4*s.d*num)
    assert difference<=F(ev['upper'])<target
    return difference

def verify_positive(s,diff,scale,ev,target):
    kappa=s.knots
    moved=dict(ev.get('moves',[]))
    assert ev['kind'] in ('ordered','shared')
    packed=np.empty_like(s.origin)
    den=[]
    for k,t in enumerate(kappa):
        t2=F(moved.get(k,t))
        j=min(s.g.T-2,bisect_right(kappa,t2)-1)
        b=(t2-kappa[j])/(kappa[j+1]-kappa[j])
        assert 0<=b<=1
        n,d=b.numerator,b.denominator
        right=scale*s.origin[:,j+1]+diff[:,j+1]
        left=scale*s.origin[:,j]+diff[:,j]
        difference=n*right+(d-n)*left-d*scale*s.origin[:,k]
        packed[:,k]=4*difference-int(scale*d*(t2-t))
        den.append(d)
    minimized=s.proc.worst(packed)[0]
    actual=min(F(min(minimized[:,k]),4*s.d*d*scale) for k,d in enumerate(den))
    assert actual>=target
    return actual

def expose(s,index):
    """Exact trace functional equal to 1 on one original tree and 0 on all others."""
    keys=list(s.flow.table)
    A=[[F(r in t) for r in keys]+[F(i==index)] for i,(w,t) in enumerate(s.batch)]
    pivots=[]
    for j in range(len(keys)):
        r=len(pivots)
        i=next((i for i in range(r,len(A)) if A[i][j]),None)
        if i is None:
            continue
        A[i],A[r]=A[r],A[i]
        A[r]=[v/A[r][j] for v in A[r]]
        for k in range(len(A)):
            if k!=r and A[k][j]:
                A[k]=[a-A[k][j]*b for a,b in zip(A[k],A[r],strict=True)]
        pivots.append(j)
    assert len(pivots)==len(A)
    price={keys[j]:row[-1] for row,j in zip(A,pivots,strict=True) if row[-1]}
    for j,(w,t) in enumerate(s.batch):
        assert sum(price.get(a,F(0)) for a in t)==int(index==j)
    mass=sum(s.flow.table[r]*v for r,v in price.items())
    assert mass==s.batch[index][0] and mass>0
    rank=sum(sum(price.get(r,F(0)) for r in t)>0 for t in s.trees)
    return dict(rank=len(A),terms=len(price),positive_columns=int(rank),
                price=[[keys.index(r),str(v)] for r,v in price.items()],mass=str(mass))

def analyze():
    output=[]
    for group,i,p,old,batch,goal,item in incidents():
        s=Constraints(p,old,batch)
        test=Ordered(s)
        active={s.idx[t] for j,(w,t) in enumerate(batch) if j not in item['bad']}
        count=Counter()
        detail=[]
        pure=[]
        for j,t in enumerate(s.trees):
            ok,ev=test.fixed(s.A[:,:,:,j],goal)
            count[ev['kind']]+=1
            detail.append(ev)
            if ok:
                lo=verify_positive(s,s.A[:,:,:,j],1,ev,goal)
                loaded=bool(j in active or attempt(p,t,'edit')[-1]['ok'])
                pure.append(dict(i=j,available=j in active,verified=loaded,lower=str(lo)))
            else:
                verify_negative(s,j,ev,goal)
        scalar=[]
        for j in item['bad']:
            t=batch[j][1]
            aa=permits(p,t)
            single=Graph(p,t)
            eq=int(len(single.x)-len(set(map(tuple,single.x))))
            scalar.append(dict(j=j,coincident=eq,one=aa,dual=expose(s,j)))
        row=dict(group=group,i=i,total=s.n,atoms=len(s.flow.table),
                 full_trace_min=s.flow.count(),original=len(batch),target=str(goal),
                 pure=pure,decisions=tag(detail),counts=count,misses=scalar)
        output.append(row)
        print(group,i,s.n,s.flow.count(),count,[(k['i'],k['verified']) for k in pure],
              [(r['one']['remaining'],r['one']['head'],r['coincident']) for r in scalar],flush=True)
    return output

if __name__=='__main__':
    print(record('witness.json',analyze(),sys.argv[1]))
