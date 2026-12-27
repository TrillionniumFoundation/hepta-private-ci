"""CPU cross-check without PyTorch, using rowwise QR and probability expectations."""
from pathlib import Path
import numpy as np,json,hashlib
from statistics import median
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
SOURCE='ee509044107a07be4849ec3938c878354ca65005369c2a03c1c91cab4f90b1ce'
PIN='384dc36315953a7ef66ef96980a14c98335dd8d38d420c8e8a865bc55f5a39b5'
def source():
    b=(ROOT/'result.json').read_bytes()
    assert sha(b)==PIN and sha((ROOT/'run.py').read_bytes())==SOURCE
    v=json.loads(b)
    assert v['device']=='Tesla T4' and v['backend']=='cuda'
    for z in v['fits'].values():
        assert z['word_mismatches']==0 and z['weights']['direct']['sha']==z['weights']['bp512']['sha']
        assert z['pre_max']<1.e-11
    return v
def projection(p):
    # Independent active-set elimination. No sorting or GPU primitives.
    a=np.ones_like(p,bool)
    for _ in range(7):
        tau=(((p-1/512)*a).sum(1,keepdims=True)+7/512-1)/a.sum(1,keepdims=True)
        ok=p-tau>1/512
        if np.array_equal(ok,a):break
        assert not (ok&~a).any()
        a=ok
    q=np.maximum(p-tau,1/512)
    assert np.max(abs(q.sum(1)-1))<2.e-14
    return q
def audit():
    v=source()
    b,n,s=128,64,512
    rng=np.random.default_rng(v['seed'])
    normal=lambda *d:rng.standard_normal((b,*d))
    x=normal(n+s,6);z=normal(n+s,6)
    main=x@(normal(6,7)/np.sqrt(6))
    extra=z@(normal(6,7)/np.sqrt(6))
    d=(x@(normal(6,6)/np.sqrt(6))+.2*z)/2048
    u=rng.random((b,n+s,1))
    def truth(slope):
        a=main+slope*extra
        p=np.exp(a-a.max(-1,keepdims=True))
        p/=p.sum(-1,keepdims=True)
        labels=np.eye(7)[(p.cumsum(2)<u).sum(2)]
        return p,labels
    base,zero=truth(0);positive,pos=truth(1);negative,neg=truth(-1)
    trials={'stable':(positive,pos),'vanish':(base,zero),'reverse':(negative,neg)}
    results={}
    for tag,train,tests in [('null',zero,{'null':(base,zero)}),('positive',pos,trials)]:
        for name,(p,y) in tests.items():
            assert sha(np.ascontiguousarray(y[:,n:]).tobytes())==v['results'][name]['truth']
        store={k:[] for k in tests};allw=[]
        for j in range(b):
            # No Gram equations to solve either fit.
            c=np.linalg.lstsq(x[j,:n],d[j,:n],rcond=None)[0]
            r=d[j]-x[j]@c
            live=r[:n]
            y0=train[j,:n]-base[j,:n]
            fit=np.vstack([live,np.eye(6)*np.linalg.norm(live)/np.sqrt(6)])
            answer=np.vstack([y0,np.zeros((6,7))])
            w=np.linalg.lstsq(fit,answer,rcond=None)[0].astype('f4')
            allw.append(w)
            parent=base[j,n:]
            pred=projection(parent+r[n:]@w.astype('d'))
            for name,(p,y) in tests.items():
                q=p[j,n:];actual=y[j,n:]
                def costs(t):
                    br=(((pred-t)**2).sum(1)-((parent-t)**2).sum(1)).mean()
                    ce=(t*np.log(parent/pred)).sum(1).mean()
                    top=(t[np.arange(s),pred.argmax(1)]-t[np.arange(s),parent.argmax(1)]).mean()
                    return [br,ce,top]
                store[name].append(costs(actual)+costs(q))
        assert sha(np.stack(allw).tobytes())==v['fits'][tag]['weights']['direct']['sha']
        for name,l in store.items():
            scores=np.asarray(l)
            rec=v['results'][name]['rows']['direct']
            for i,measure in enumerate(('brier','ce','top')):
                m=scores[:,i]
                se=1.96*np.std(m,ddof=1)/np.sqrt(b)
                assert np.allclose([m.mean(),m.mean()-se,m.mean()+se],rec[measure][:3],atol=1.e-12,rtol=0)
                assert int(np.sum(m<0))==rec[measure][3]
            results[name]=dict(expected=scores[:,3:].mean(0).tolist(),realized=scores[:,:3].mean(0).tolist(),
                expected_brier_improved=int((scores[:,3]<0).sum()))
    return dict(source=SOURCE,receipt=PIN,cpu_numpy=np.__version__,fp32_verified=2*b*42,results=results)
if __name__=='__main__':
    assert __debug__
    print(json.dumps(audit(),sort_keys=True,allow_nan=False,indent=2))
