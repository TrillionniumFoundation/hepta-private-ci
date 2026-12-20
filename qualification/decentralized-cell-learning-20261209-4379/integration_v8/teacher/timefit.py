"""Randomized paired CPU timings, including formation of equations but excluding shared featurization."""
from smallio import *
import sys,platform,scipy,sklearn
def bench(d,reg,ce):
    X,Y,w=d.batch(d.train())
    _,T,score=d.judge('test')
    def one(name):
        t=perf_counter()
        if name=='direct':F=direct(*mass(X,Y,w),reg)
        else:F,q=empirical(X,Y,w,ce if name=='logistic' else reg,kind=name,niter=1200)
        y=T@F;step=perf_counter()-t
        return step,y.argmax(1),F,{} if name=='direct'else q
    a=one('direct')
    rng=np.random.default_rng(4479)
    records=[];scores={};metrics={}
    for i in range(7):
        order=list(rng.permutation(['direct','ridge','logistic']))
        v={}
        for method in order:
            dt,pred,F,report=one(method)
            v[method]=dt
            if method!='logistic':assert np.array_equal(pred,a[1])
            if method!='direct':assert report['converged']
            if i==0:
                metrics[method]=dict(report=report,decision_sha=sha(pred.astype('<i8').tobytes()),
                accuracy=score(pred)['score'],relative_distance_from_mse_solution=float(la.norm(F-a[2])/la.norm(a[2])))
        records.append(dict(order=order,times=v))
        print(d.dm,i,v,flush=True)
    sec={s:np.median([r['times'][s]for r in records])for s in v}
    ratio=[r['times']['ridge']/r['times']['direct']for r in records]
    return dict(methods=metrics,median_seconds=sec,trials=records,paired_speedup=np.median(ratio),paired_range=[min(ratio),max(ratio)])
if __name__=='__main__':
    test,_=dataset('test')
    c=json.loads((D/'dev.json').read_text())['selection']
    out={dm:bench(d,c[dm]['gs'],c[dm]['logistic'])for dm,d in test.items()}
    out['environment']=dict(numpy=np.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__,machine=platform.machine(),python=sys.version)
    (D/'timefit.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
