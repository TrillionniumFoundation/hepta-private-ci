"""Retain exactly the first teacher's observed scores when adding a second teacher, in a fixed linear head."""
from smallio import *
def go(d,first,next_,choice):
    X,Y,w=d.batch(d.train(first))
    U,V,q=d.batch(d.train(next_))
    A,B=mass(X,Y,w);C,E=mass(U,V,q)
    base=direct(A,B,choice[first])
    l,Q=la.eigh(A)
    gate=(l<=max(l)*1.e-12)
    N=Q[:,gate];assert np.max(np.abs(X@N),initial=0.)<1.e-6
    reg=choice['gs']
    residual=E-C@base
    if N.shape[1]:edit=N@direct(N.T@C@N,N.T@residual,reg)
    else:edit=np.zeros_like(base)
    unconstrained=direct(C,residual,reg)
    log=dict(null_dim=N.shape[1],largest=np.max(l),first_nonzero=np.min(l[~gate]),
        protection_design_max=float(np.max(abs(X@N),initial=0.)),methods={})
    ids,T,score=d.judge('test')
    for label,F in [('base',base),('protect',base+edit),('free',base+unconstrained),('second_only',direct(C,E,choice[next_]))]:
        dz=F-base
        metrics=score((T@F).argmax(1))
        log['methods'][label]=dict(test=metrics['teacher'],balanced=metrics['score'],squared_on_new=float(q@(((U@F-V)**2).sum(1))),
            protected_changed=int(((X@base).argmax(1)!=(X@F).argmax(1)).sum()),
            protected_max_error=float(np.max(np.abs(X@dz))),delta_norm=float(la.norm(dz)))
    assert log['methods']['protect']['protected_max_error']<1.e-5
    return log
if __name__=='__main__':
    test,_=dataset('test')
    choices=json.loads((D/'dev.json').read_text())['selection']
    out={dm:{f+n:go(d,f,n,choices[dm])for f,n in [('g','s'),('s','g')]}for dm,d in test.items()}
    for dm,x in out.items():
        for k,v in x.items():
            print(dm,k,v['null_dim'],[(t,y['protected_changed'],{b:round(m,5)for b,m in y['test'].items()})for t,y in v['methods'].items()])
    (D/'preserve.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
