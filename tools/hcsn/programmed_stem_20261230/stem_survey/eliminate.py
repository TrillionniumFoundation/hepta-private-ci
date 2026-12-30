"""Post-release direct algebra and integral ambiguity. No input records or target labels."""
from fractions import Fraction as F
from task import *
from scipy.optimize import milp,LinearConstraint,Bounds
def projection(n,obs):
    # For a pattern, an empty marginal cell on any observed projection rules it out.
    allowed=[]
    for full in range(M):
        for scope in (x for x in PROBES if x.bit_count()==3):
            need=full&scope
            absent=scope^need
            cells=sum((-1)**r.bit_count()*(n-obs.get(absent|r,0)) for r in range(need+1) if r&need==r)
            if cells==0:break
        else:allowed.append(full)
    return allowed
def direct(n,obs):
    allowed=projection(n,obs)
    basis={}
    def reduce(row,value):
        row=list(map(F,map(int,row)))
        value=F(int(value))
        for j in sorted(basis):
            if row[j]:
                u,v=basis[j]
                coeff=row[j]
                row=[x-coeff*b for x,b in zip(row,u)]
                value-=coeff*v
        return row,value
    for q in [0]+PROBES:
        row=np.ones(len(allowed),int) if q==0 else INC[q,allowed]
        u,v=reduce(row,obs[q] if q else n)
        if not any(u):
            assert v==0
            continue
        pivot=next(j for j,x in enumerate(u) if x)
        den=u[pivot]
        basis[pivot]=[x/den for x in u],v/den
    exact=[]
    for j in HOLD:
        u,v=reduce(INC[j,allowed],0)
        if not any(u):
            assert (-v).denominator==1
            exact.append(int(-v))
        else:exact.append(None)
    hist={}
    for k,j in enumerate(allowed):
        unit=np.zeros(len(allowed),int)
        unit[k]=1
        u,v=reduce(unit,0)
        if not any(u):
            assert (-v).denominator==1 and -v>=0
            hist[j]=int(-v)
    if len(basis)==len(allowed):
        assert sum(hist.values())==n
        assert all(sum(v for i,v in hist.items() if q&i)==obs[q] for q in PROBES)
    return dict(allowed=len(allowed),rank=len(basis),identified=sum(x is not None for x in exact),
        identified_modes=len(hist),positive=sum(x>0 for x in hist.values()),predictions=exact)
def alternative(x,y,n,eta,q,target):
    # Integer histogram and nonnegative residual auxiliaries. Verify rounded histograms exactly.
    m=len(y)
    eq=np.vstack([np.ones(M,int),INC[q]])
    mat=np.block([[eq,np.zeros((2,m))],[x,-np.eye(m)],[-x,-np.eye(m)],
                  [np.zeros((1,M)),np.ones((1,m))]])
    hi=np.r_[n,target,y,-y,eta]
    lo=np.r_[n,target,np.full(m*2+1,-np.inf)]
    trial=milp(np.zeros(M+m),bounds=Bounds(0,np.inf),integrality=np.r_[np.ones(M),np.zeros(m)],
          constraints=LinearConstraint(mat,lo,hi),options=dict(time_limit=3.))
    if trial.x is None:return None
    w=np.rint(trial.x[:M]).astype(np.int64)
    assert w.min()>=0 and w.sum()==n and (INC[q]@w)==target and abs(x@w-y).sum()<=eta
    return {str(k):int(v) for k,v in enumerate(w) if v}
def ambiguities(n,row):
    x=INC[row['queries']]
    y=np.array(row['values'])
    z={}
    for q,(low,high) in zip(HOLD,row['limits']):
        if low==high:continue
        z[str(q)]=[alternative(x,y,n,row['eta'],q,l) for l in [low,high]]
    return dict(uncertain=len(z),both=sum(all(a is not None for a in pair) for pair in z.values()),pairs=z)
def run():
    verify()
    d=json.loads(Path('DECISIONS.json').read_bytes())['years']
    out={}
    for y,entry in d.items():
        n=entry['n']
        row=entry['arms']['degree3']
        info=direct(n,dict(zip(row['queries'],row['values'])))
        for i,v in enumerate(info['predictions']):
            if v is not None:assert row['limits'][i]==[v,v]
        out[y]=dict(exact=info,**{arm:ambiguities(n,entry['arms'][arm]) for arm in ['missing','one_unknown']})
    return out
if __name__=='__main__':
    report=run()
    save('EXTRA.json',report)
    for y,r in report.items():
        print(y,{k:v for k,v in r['exact'].items() if k!='predictions'})
        for a in ('missing','one_unknown'):print(a,r[a]['both'],r[a]['uncertain'])
