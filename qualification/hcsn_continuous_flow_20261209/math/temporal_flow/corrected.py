"""Matched-zero two-way rerun, logistic controls and silent continuation."""
from . import network as B
from .network_qualify import evaluate,score,hashfile,here
import json,time,sys,traceback
import numpy as np
from scipy.optimize import minimize,brentq
from scipy.special import expit

reg=.0001

def calibrated(a,X,y,v):
    a=np.asarray(a)
    X=np.asarray(X)
    def d(k):return float(a@(expit(a*k)-y)/len(y)+reg*k)
    k=0. if d(0.)>=0 else brentq(d,0.,1.e6)
    return dict(factor=k,derivative=d(k),train=score((k*a).tolist(),y),held=score((k*X).tolist(),v))

def logistic(A,y,X,t):
    U=np.c_[A,np.ones(len(y))]
    V=np.c_[X,np.ones(len(t))]
    def fun(q):
        l=U@q
        return float((np.logaddexp(0.,l)-l*y).mean()+reg*(q@q)/2),U.T@(expit(l)-y)/len(y)+reg*q
    fit=minimize(fun,np.zeros(U.shape[1]),jac=True,method='L-BFGS-B',options=dict(gtol=1e-10,ftol=1e-15,maxiter=400))
    train=(U@fit.x).tolist()
    held=(V@fit.x).tolist()
    return dict(weights=fit.x.tolist(),train=score(train,y),held=score(held,t),
                calibrated=calibrated(train,held,y,t),gradient=float(np.max(abs(fit.jac))),success=bool(fit.success))


def stability(w,channels,X):
    rows=[]
    config=B.decode(w,channels=channels)
    for u in (0,1,len(X)-2,len(X)-1):
        a=B.forward(config,np.r_[X[u],np.zeros(640)])
        grad,x,s=a.vjp()
        s[:,:-2]-=s[:,:-2].mean(1,keepdims=True)
        q=a.states[:,:,-2]
        rate=a.states[:,:,-1]
        rb=a.signals[:,:,0]
        assert np.isfinite(a.signals).all() and np.isfinite(a.states).all()
        rows.append(dict(row=u,final_score=a.score,final_q=q[-1].tolist(),
          final_drift_per_step=((q[-1]-q[-101])/100).tolist(),
          final_boundary=rb[-1].tolist(),final_rate=rate[-1].tolist(),
          max_q=float(abs(q).max()),min_mobility=float(B.G.wall(q)[1].min()),
          initial_projected=float(np.linalg.norm(s)),drive=float(np.linalg.norm(x)),
          first_twenty=float(np.linalg.norm(x[:20])),parameter=float(np.linalg.norm(grad)),
          initial_heard=a.signals[20,1].tolist(),delayed_heard=a.signals[-1,1].tolist(),
          max_mass_error=float(abs(a.states[:,:,:-2].sum(2)-1.).max()),min_mass=float(a.states[:,:,:-2].min())))
    return dict(rows=rows,pair_diff=[rows[i]['final_score']-rows[i+1]['final_score'] for i in (0,2)])


def fit(ch,A,y,X,t):
    w=np.zeros(B.SIZE)
    w[-5:]=-B.HEAD
    seed=evaluate(w,ch,X,t)[0]
    logs=[]
    m,v=0.,0.
    for step in range(21):
        r,g=evaluate(w,ch,A,y,True)
        r.update(raw=w.tolist(),gradient=g.tolist())
        logs.append(r)
        if step==20:break
        m=.9*m+.1*g
        v=.999*v+.001*g*g
        w=w-.08*m/(1-.9**(step+1))/(np.sqrt(v/(1-.999**(step+1)))+1e-8)
    test=evaluate(w,ch,X,t)[0]
    silent=evaluate(w,ch,X,t,cut=True)[0]
    zero=bool(max(abs(np.array(seed['scores']))+0.)==0. and max(abs(np.array(logs[0]['scores'])))==0.)
    stress=stability(w,ch,X)
    diag=all(v['min_mass']>=-1e-13 and v['max_mass_error']<2e-10 for v in [*stress['rows'],seed,test,silent,*logs])
    net=B.decode(w,channels=ch)
    return dict(channels=ch,initial=seed,history=logs,held=test,silent=silent,stress=stress,
                lag=net.lag.tolist(),params=net.p.tolist(),relay=net.W.tolist(),head=net.v.tolist(),
                calibrated=calibrated(logs[-1]['scores'],test['scores'],y,t),
                exact_zero=zero,passed=bool(zero and diag and silent['correct']==len(t)//2))


def run():
    pin=here/'CORRECTED_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    (A,y),(X,t)=B.dataset()
    log=logistic(A,y,X,t)
    arms=[fit(channel,A,y,X,t) for channel in (True,False)]
    return dict(manifest=hashfile(pin),logistic=log,arms=arms,
                passed=bool(all(a['passed'] for a in arms) and log['gradient']<1e-7))

if __name__=='__main__':
    started=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'CORRECTED_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-started
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

