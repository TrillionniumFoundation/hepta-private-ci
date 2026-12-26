"""Sensitivity diagnostic of the frozen continuous-response solver."""
from study import *
import solver_c
def one(pair):
    i,kind=pair
    seed=840303530+5237*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,faults=inject(rng,p,kind)
    x=data(seed+57)[0][0]
    y=net(p,x)
    result={}
    for precision in (np.float64,np.float32,np.float16):
        ref=y.astype(precision).astype(float)
        t,k=apply(q,solver_c.solve(q,x,ref))
        restored=max(np.max(abs(t[m]-p[m])) for m in KEYS)<=1.e-9
        result[precision.__name__]=dict(writes=int(k is not None),wrong=int(k is not None and k not in faults),
            restored=int(restored),calibration_max_abs=float(np.max(abs(ref-y))))
    return kind,result

if __name__=='__main__':
    import multiprocessing as mp
    with mp.get_context('fork').Pool(3) as pool:
        trials=pool.map(one,[(i,k) for i in range(8) for k in CLASSES])
    aggregates={}
    for k in ('single','double','clean'):
        rows=[r for kind,r in trials if k==kind or k=='single' and kind in KEYS]
        result={'n':len(rows)}
        for prec in rows[0]:
            result[prec]={m:(max if 'max' in m else sum)(r[prec][m] for r in rows) for m in rows[0][prec]}
        aggregates[k]=result
    print(json.dumps(dict(seed=840303530,results=aggregates),indent=2))
