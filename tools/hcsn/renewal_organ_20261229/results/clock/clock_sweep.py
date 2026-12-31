"""Development-only exact target fit and selection by old-decision risk."""
from pathlib import Path
import numpy as np
from clock_draw import draw,rows,save,sha
from clock_chip import design,prepare,LAGS
from clock_fast import table
DEV='fd97d641da37f862ddb51e09698d83b9ee1d259080f9e5b0e755f3b7e1e44845'
def dev(p):
    if sha(p.read_bytes())!=DEV:raise ValueError('development identity')
    with np.load(p,allow_pickle=False)as f:z=dict(f)
    rng=np.random.default_rng(3248102758619)
    alpha=table()[1,:,0,0]
    for key in ['et']+['tap'+str(i)for i in LAGS]:z[key]=np.zeros_like(z['ewma'])
    for k in range(16):
        data=draw(rng,1024)
        for t in (32,96):
            ix,x=rows(data,t)
            j=(2*ix[:,None]+np.arange(2)).ravel()+2048*k
            e=np.zeros((len(x),2));mem=e.copy()
            for i in range(t+1):
                e=alpha*e+(1-alpha)*(x[:,i,None]if i<t else 0.)
                mem=np.exp(-1.)*mem-np.expm1(-1.)*e
                if t-i in LAGS:z['tap'+str(t-i)][j]=e
            if not np.array_equal(e,z['ewma'][j]):raise ValueError('dev replay')
            z['et'][j]=mem
    return z
def directions(x,y,reg):
    """Penalize RMS contribution at fixed development signal scale."""
    rms=np.maximum(np.mean(x*x,0)**.5,1.e-6)
    u=x/rms
    a=u.T@u/len(u);b=u.T@y/len(u)
    return [np.asarray(np.linalg.solve(a+r*np.eye(len(a)),b)/rms,dtype='<f4')for r in reg]
def metrics(t,old,new):
    y=t>0;a=(old>0)==y;b=(new>0)==y
    return dict(n=len(t),hit=int(b.sum()),gain=int((b&~a).sum()),loss=int((a&~b).sum()),net=int(b.sum()-a.sum()))
def sweep(p,d):
    z=dev(p)
    y=z['truth'];cut=20480
    result={}
    reg=(.0001,.003,.03,.3)
    scales=(0.,.125,.25,.5,1.,2.,4.)
    for arm in ('H','E'):
        u=prepare(z,arm)
        base=u['old']
        for mode in ('four','gate','field','trace','wide'):
            x=design(u,mode)
            test={}
            for r,w in zip(reg,directions(x[:cut],y[:cut],reg)):
                alt=x[cut:]@w.astype(float)
                for s in scales:
                    v=metrics(y[cut:],base[cut:],alt+s*base[cut:])
                    test['%g/%g'%(r,s)]=v
            result[arm+'/'+mode]=dict(dim=x.shape[1],diagnostics=test)
            print(arm,mode,x.shape[1],max(test.items(),key=lambda p:p[1]['net']),flush=True)
    for k in ('hcsn_mix','ewma_mix','unknown_bayes'):
        result[k]=metrics(y[cut:],z['hcsn_mix'][cut:],z[k][cut:])
    save(d,'sweep.json',result)
