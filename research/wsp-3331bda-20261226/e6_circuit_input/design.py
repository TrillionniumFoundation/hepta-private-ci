"""Legal hidden-layer probe designs; no neural scores for selection."""
from pathlib import Path
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
sys.dont_write_bytecode=True
HERE_I=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE_I.parent/'e6_circuit_trace'))
from fixtures import *
from collections import Counter
from math import gcd

SEED=517381559
RATIOS=np.array([(a,b)for a in range(1,9)for b in range(-8,9)
                 if b and gcd(a,b)==1],dtype=float)


def admissible(cols,v,idx,n):
    tol=2.**-27
    if n==8 and sum(abs(v)>=tol)<4:return False
    # The known legal alias is handled by the quotient of the dose lattice.
    rows=[z for k,z in cols.items()if not (n==8 and {idx,k}=={5,6})]
    if not rows:return True
    X=np.asarray(rows)
    if n==7:return np.all((abs(X-v)<tol).sum(1)<=n-4)
    a,b=RATIOS.T
    equal=abs(v[None,None,:]*a[None,:,None]-X[:,None,:]*b[None,:,None])<tol
    return not np.any(equal.sum(2)>n-4)


def check(cols,n):
    seen={}
    for j,v in cols.items():
        if not admissible(seen,v,j,n):return j
        seen[j]=v


def make_history(public,t,pending,prior,symbol):
    act=([2]+[1]*(t-2) if prior else [1]*(t-1))+[2]
    s=CTX.initial(public)
    for step,a in enumerate(act,1):
        due=CTX.due_request(public,s,a)
        response=None
        if due is not None:
            if step<t:response=dict(observation_tick=due,observation=int(symbol>0))
            else:response=dict(observation_tick=due,failure=True)
        s=CTX.successor(public,s,a,response)
    assert s['tick']==t and s['broken']!=pending and (s['pending']is not None)==pending
    return s


def draw(n,rng,worlds0):
    # Nonconstant characters of F_2^3 have Hamming distance four.
    vec=np.arange(1,8)
    rows=rng.permutation(np.arange(8)if n==8 else vec)
    cols=rng.permutation(vec)[:6]
    binary=np.array([[int(i&j).bit_count()%2 for j in cols]for i in rows])
    if n==8:binary^=rng.integers(2,size=6)
    prior=np.zeros(n,dtype=int);prior[rng.choice(n,4,replace=False)]=1
    symbol=prior*rng.choice([-1,1],size=n)
    pending=(np.arange(n)<4).astype(int)
    times=[]
    for row in range(n):
        legal=[t for t in range(1,6)if binary[row,t-1]==pending[row]and
               (not prior[row]or t>=2+binary[row,0])]
        if not legal:return 'timeline'
        times.append(int(rng.choice(legal)))
    if sum(t<=3 for t in times)<4:return 'horizon'
    selected={0:np.array(times)/6,1:(2-prior)/3,4:1.-pending,5:pending,
              6:pending*.5,7:symbol}
    selected.update({15+4*j:(binary[:,j]+1)/2 for j in range(6)})
    if n==8:selected[85]=np.ones(n)
    failure=check(selected,n)
    if failure is not None:return 'fixed'+str(failure)
    labels={'reliability':13,'duration':12,'drive':36,'read_price':14,'latency_price':9,
            'repair_price':10,'failure_probability':11,'prior_distance':42}
    for field,base in labels.items():
        for col in (range(6)if field in ('drive','duration','read_price','reliability')else range(1)):
            idx=base+col*(1 if field=='drive'else 4)
            for _ in range(100):
                val=rng.choice(worlds.DOMAIN[field],size=n)
                if field=='failure_probability'and np.any(val[4:]==0):continue
                scaled=val/2 if field=='duration'else val
                if admissible(selected,scaled,idx,n):break
            else:return 'draw'+str(idx)
            selected[idx]=scaled
    plans=[]
    for i,p in enumerate(worlds0):
        for field,base in labels.items():
            if field in ('drive','duration','read_price','reliability'):
                p[field]=[selected[base+k*(1 if field=='drive'else 4)][i].item()
                          *(2 if field=='duration'else 1)for k in range(6)]
            else:p[field]=selected[base][i].item()
        p['read_delay']=(1+binary[i]).tolist()
        CTX.validate_public(p)
        s=make_history(p,times[i],bool(pending[i]),bool(prior[i]),int(symbol[i]))
        plans.append((p,s))
    return plans


def choose(cfg,n):
    rng=np.random.default_rng(SEED+n)
    stats=Counter()
    worlds0=worlds.sample(SEED+n,n,'input')
    for trial in range(10000):
        q=draw(n,rng,worlds0)
        if isinstance(q,str):
            stats[q]+=1
            continue
        x=inputs(cfg,[q])[0]
        ext=np.column_stack((x,np.ones(n)))
        bad=check({j:ext[:,j]for j in range(85+(n==8))},n)
        if bad is not None:
            stats['final'+str(bad)]+=1
            continue
        assert np.array_equal(x[:,5],2*x[:,6])
        return q,ext,dict(count=trial+1,failures=dict(stats),
                  digest=sha256(canonical(q)).hexdigest(),pending=int(x[:,5].sum()),
                  times=[s['tick']for p,s in q])
    raise ValueError(stats)


if __name__=='__main__':
    cfg=make_parent(0)[0]
    for n in (7,8):print(n,choose(cfg,n)[2],flush=True)
