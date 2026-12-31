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
    # Solve P(Bin(n,p)>=k) = .05/60 by bisection on [0,k/n].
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
        if total<.05/60:a=p
        else:b=p
    return (a+b)/2
def audit(folder=None):
    doc=Path(__file__).resolve().parent
    data=(doc/'RESULTS.json').read_bytes()
    check(sha(data)=='11120e0a18d44dc6eea56ebcad76f9ecc57197010576c130ac083a958acdb958')
    pack=json.loads(data)
    fields=(doc/'FIELDS.json').read_bytes()
    check(sha(fields)==pack['weights'])
    train=json.loads(fields)['readouts']['hcsn']['cases']['guard']['certificate']
    checks={'prior':[.05,-.02,-.02,.05]+[-.02]*10,'pst2':[],'history':[]}
    accepted={name:{'primary':True,'last':True} for name in pack['rows'][0]['arms']}
    cases=0
    for j,r in enumerate(pack['rows']):
        n=r['n']
        check(n==16384)
        if folder is not None:
            import numpy as np
            with np.load(folder/(str(j)+'.npz'),allow_pickle=False) as q:
                x=q['x'];y=q['y'];vote=q['vote']
                check(sha(x.tobytes())==r['x'] and sha(y.tobytes())==r['y'])
                check(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
                check(x.shape==(2*n,r['horizon']))
                check(int((vote!=0).sum())==r['hits']['guard'])
                outcomes={}
                for name,t in r['arms'].items():
                    u=q[name]
                    check(sha(u.tobytes())==t['digest'] and int((u==0).sum())==t['ties'])
                    outcomes[name]=(np.where(u>0,1,-1)==y).astype('i1')
                    check(int(outcomes[name].sum())==t['correct'])
                    if name.endswith('_guard'):
                        old=q[name.split('_')[0]+'_prior']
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
                if base=='prior' and lower<gates[j]:accepted[name]['primary']=False
                if j==13 and base=='history' and lower<.10:accepted[name]['last']=False
                cases+=1
    check(len(pack['rows'])==14 and sum(r['steps'] for r in pack['rows'])==pack['steps']==40640)
    check(accepted==pack['accept'])
    check(pack['gate']==(train['cost']<=4 and train['certified']==354 and all(accepted['hcsn_guard'].values())))
    check(len(pack['counter'])==3)
    paired=0
    for j,r in enumerate(pack['counter'],14):
        check(r['n']==4096 and r['reliability']==[.6,.7,.8][j-14])
        if folder is not None:
            with np.load(folder/(str(j)+'.npz'),allow_pickle=False) as q:
                obj={k:q[k] for k in q}
            check(sha(b''.join(v.tobytes() for _,v in sorted(obj.items())))==r['forecast'])
            y=obj['y']
            check(sha(y.tobytes())==r['y'] and sha(obj['x'].tobytes())==r['x'])
        for name,o in r['arms'].items():
            v=o['static']
            if folder is not None:
                kept=obj[name+'_0']==y
                check(v==int(kept.sum()))
            for k in ['1','4','8','16']:
                w=o[k]
                a=w['reversed']
                check(w['balanced']==(v+a)/16384)
                check(max(0,v+a-8192)<=w['joint']<=min(v,a))
                if folder is not None:
                    alt=obj[name+'_'+k]!=y
                    check(a==int(alt.sum()) and w['joint']==int((kept&alt).sum()))
                paired+=1
    return cases,paired,pack['gate']
if __name__=='__main__':print(audit(Path(sys.argv[1]) if len(sys.argv)>1 else None))
