"""Recount aggregates and check conservative binomial limits by finite tail sums."""
import math,json,hashlib,sys
from pathlib import Path
from functools import lru_cache
def check(ok):
    if not ok:raise ValueError('audit')
def sha(b):return hashlib.sha256(b).hexdigest()
@lru_cache(None)
def low(k,n):
    if k==0:return 0.
    # Solve P(Bin(n,p)>=k) = .05/24 by bisection on [0,k/n].
    c=math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n+1-k)
    a,b=0.,k/n
    for _ in range(54):
        p=(a+b)/2
        value=math.exp(c+k*math.log(p)+(n-k)*math.log1p(-p))
        total=value
        for m in range(k+1,n+1):
            value*=(n-m+1)/m*p/(1-p)
            total+=value
            if value<1e-18*total:break
        if total<.05/24:a=p
        else:b=p
    return (a+b)/2
def check_panel(bundle,folder=None):
    n=bundle['pairs']
    check(n==8192 and len(bundle['rows'])==10 and bundle['full_steps']==26688)
    target=[.05,-.02,-.02,.05,-.02,-.02]
    nr=0
    if folder is not None:import numpy as np
    for j,z in enumerate(bundle['rows']):
        n=8192 if j<6 else 4096
        check(z['max_belief_difference']<1e-10 and z['n']==2*n)
        if folder is not None:
            with np.load(folder/(str(j)+'.npz'),allow_pickle=False) as cache:
                y=cache['y']
                x=cache['x']
                check(sha(x.tobytes())==z['symbols'] and sha(y.tobytes())==z['labels'])
                check(np.array_equal(y[::2],-y[1::2]) and np.array_equal(x[::2],-x[1::2]))
                for k,a in z['arms'].items():
                    v=cache[k]
                    check(sha(v.tobytes())==a['score'] and int((v==0).sum())==a['ties'])
                    b=cache[('ewma' if k.startswith('ewma_') else 'hcsn')+'_prior']
                    c=(np.where(v>0,1,-1)==y).astype('i1')
                    change=(c-(np.where(b>0,1,-1)==y)).reshape(n,2).sum(axis=1)
                    counts=[[int((change>=t).sum()),int((change<=-t).sum())] for t in (1,2)]
                    check(counts==a['counts'] and int(c.sum())==a['correct'])
        for k,a in z['arms'].items():
            count=a['counts']
            fix,lost=map(sum,zip(*count))
            check(fix==a['repaired'] and lost==a['lost'] and fix+lost==a['changes'])
            check(a['correct']==z['arms'][('ewma' if k.startswith('ewma_') else 'hcsn')+'_prior']['correct']+fix-lost)
            check(a['delta']==(fix-lost)/(2*n))
            val=sum(low(r,n)+low(n-l,n)-1 for r,l in count)/2
            check(abs(val-a['simultaneous_lower'])<2e-11)
            nr+=1
    for k,s in bundle['summary'].items():
        arms=[z['arms'][k] for z in bundle['rows'][:6]]
        check(s['shift']==[z['arms'][k]['delta'] for z in bundle['rows'][6:]])
        check(s['delta']==[a['delta'] for a in arms])
        for name,key in [('point','delta'),('lower','simultaneous_lower')]:
            check(s[name]==all(a[key]>=t for a,t in zip(arms,target)))
    return nr
if __name__=='__main__':
    raw=(Path(__file__).resolve().parent/'RESULTS.json').read_bytes()
    check(sha(raw)=='7444cea053e13d5b3aeb52901322802c27d554334d6043b0b61ecddb57de5b10')
    print(check_panel(json.loads(raw),Path(sys.argv[1]) if len(sys.argv)>1 else None))
