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
    # Solve P(Bin(n,p)>=k) = .05/48 by bisection on [0,k/n].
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
        if total<.05/48:a=p
        else:b=p
    return (a+b)/2
def audit(folder=None):
    doc=Path(__file__).resolve().parent
    data=(doc/'RESULTS.json').read_bytes()
    check(sha(data)=='604f4ec7be23bca644b94787e28cb83a8636ab3594c811f4617ca96fe70d43e9')
    pack=json.loads(data)
    fields=(doc/'FIELDS.json').read_bytes()
    check(sha(fields)==pack['weights'])
    train=json.loads(fields)['readouts']['hcsn']['cases']['history']['certificate']
    checks={'prior':[.05,-.02,-.02,.05,-.02,-.02],'pst2':[.01,-.02,-.02,.01,-.02,-.02]}
    accepted={name:{k:True for k in checks} for name in pack['rows'][0]['arms']}
    cases=0
    for j,r in enumerate(pack['rows']):
        n=r['n']
        check(n==(16384 if j<6 else 4096))
        if folder is not None:
            import numpy as np
            with np.load(folder/(str(j)+'.npz'),allow_pickle=False) as q:
                x=q['x'];y=q['y'];vote=q['vote']
                check(sha(x.tobytes())==r['x'] and sha(y.tobytes())==r['y'])
                check(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
                check(x.shape==(2*n,r['horizon']))
                check(int((vote!=0).sum())==r['hits']['history'])
                outcomes={}
                for name,t in r['arms'].items():
                    u=q[name]
                    check(sha(u.tobytes())==t['digest'] and int((u==0).sum())==t['ties'])
                    outcomes[name]=(np.where(u>0,1,-1)==y).astype('i1')
                    check(int(outcomes[name].sum())==t['correct'])
                    if name.endswith('_history'):
                        old=q[name.split('_')[0]+'_pst2']
                        check(np.array_equal(u[vote==0],old[vote==0]))
                        check(np.allclose(u[vote!=0],vote[vote!=0]/4,atol=1e-13,rtol=0.))
        for name,t in r['arms'].items():
            k='ewma' if name.startswith('ewma_') else 'hcsn'
            for base,gates in checks.items():
                b=k+'_'+base
                a=t[base]
                if folder is not None:
                    d=outcomes[name]-outcomes[b]
                    check(int((d==1).sum())==a['gain'] and int((d==-1).sum())==a['loss'])
                    pair=d[::2]+d[1::2]
                    check(a['counts']==[[int((pair>=i).sum()),int((pair<=-i).sum())] for i in (1,2)])
                delta=(a['gain']-a['loss'])/(2*n)
                check(t['correct']==r['arms'][b]['correct']+a['gain']-a['loss'] and a['delta']==delta)
                check(sum(g-l for g,l in a['counts'])==a['gain']-a['loss'])
                lower=sum(low(g,n)+low(n-l,n)-1 for g,l in a['counts'])/2
                check(abs(lower-a['lower'])<2e-11)
                if j<6 and lower<gates[j]:accepted[name][base]=False
                cases+=1
    check(len(pack['rows'])==14 and sum(r['steps'] for r in pack['rows'])==pack['steps']==40640)
    check(accepted==pack['accept'])
    check(pack['gate']==(train['cost']<=4 and train['certified']==354 and all(accepted['hcsn_history'].values())))
    return cases,pack['gate']
if __name__=='__main__':print(audit(Path(sys.argv[1]) if len(sys.argv)>1 else None))
