"""Check greedy gains by brute force, selections, fitted weights and prefix causality."""
from .fit import HERE, fit, readout, load, pursuit, assess, forward, GAIN, DYNAMIC, csv, np, hashlib
import sys


def slow(s,y,k):
    n,_,d=s.shape
    z=readout(s,'stats')[:,:-1].reshape(n,3,d).transpose(0,2,1)
    z=(z-z.mean(0))/z.std(0)
    y=y-y.mean(0)
    def objective(a):
        x=z[:,a].reshape(n,-1)
        w=np.linalg.solve(x.T@x+n*.01*np.eye(x.shape[1]),x.T@y)
        return ((x@w-y)**2).sum()/n+.01*(w*w).sum()
    chosen=[]
    for _ in range(k):
        new=min([i for i in range(d) if i not in chosen],key=lambda i:objective(chosen+[i]))
        chosen.append(new)
    return chosen


def check(root,task):
    x,y,who,n,t=load(root,task,13)
    def rows(name):
        with (HERE/(task+'_'+name+'.csv')).open() as f:
            return list(csv.DictReader(f))
    selected={}
    for rec in rows('lock'):
        mode=rec['mode']
        best=min([v for v in rows('grid') if v['mode']==mode],key=lambda r:float(r['val_mse']))
        assert best['amplitude']==rec['amplitude'] and best['pen']==rec['pen']
        state,w=fit(x[:t],y[:t],n,mode,float(rec['amplitude']))
        np.testing.assert_allclose(state['val_mse'],float(rec['val_mse']),atol=1e-9)
        checksum=hashlib.sha256(b''.join(a.astype('<f8').tobytes()for a in w)).hexdigest()
        print(task,mode,'same weights',checksum==rec['weight_sha256'])
        selected[mode]=(rec,w)
        if mode in DYNAMIC:
            a=x[:32]
            k=a.shape[1]//2
            b=a.copy()
            b[:,k:]=0.
            def prefix(u):
                return forward(u,w,mode,GAIN,'stats')[1][0][-1][2][:,:k]
            np.testing.assert_array_equal(prefix(a),prefix(b))
    for name,new in zip(('results','persons','paired'),assess(x[t:],y[t:],who[t:],selected)):
        ref=rows(name)
        assert len(new)==len(ref)
        for r,a in zip(new,ref):
            for key,value in r.items():
                if isinstance(value,str):
                    assert value==a[key]
                else:
                    np.testing.assert_allclose(value,float(a[key]),atol=1e-8)


if __name__=='__main__':
    rng=np.random.default_rng(234)
    s,y=rng.normal(size=(170,8,32)),rng.normal(size=(170,6))
    np.testing.assert_array_equal(pursuit(s,y,12),slow(s,y,12))
    for task in ('har','av'):
        check(sys.argv[1],task)
    print('Replayed greedy search, locked fits, temporal causality and paired results.')
