"""Two-way time-causal benchmark on controlled equal-histogram examples."""
import sys,time,json,traceback
import numpy as np
from scipy.special import expit
from . import network as B
from .qualify import here,hashfile,error,norm


def check(channels):
    rng=np.random.default_rng(3312)
    x=B.dataset()[0][0][0]
    w=rng.normal(0,.12,size=B.SIZE)
    state=B.INIT.copy()
    state[:,:-2]=.98*state[:,:-2]+.02/(B.G.size-2)
    cfg=B.decode(w,channels=channels)
    a=B.forward(cfg,x,state)
    dw,dx,ds=rng.normal(size=w.shape),rng.normal(size=x.shape),rng.normal(size=state.shape)
    val,trajectory,delta=a.jvp(dw,dx,ds)
    obs=rng.normal(scale=.04,size=trajectory.shape)
    grad,gx,gs=a.vjp(observed=obs)
    pair=error(val+np.sum(obs*trajectory),grad@dw+gx@dx+(gs*ds).sum())
    cons=norm(delta[:,:,:-2].sum(2)-ds[:,:-2].sum(1))
    h=1e-6
    def fn(raw,x,init):
        z=B.forward(B.decode(raw,channels=channels),x,init)
        return z.score+np.sum(obs*z.signals)
    def central(raw_dir,input_dir,state_dir):
        return (fn(w+h*raw_dir,x+h*input_dir,state+h*state_dir)-
                fn(w-h*raw_dir,x-h*input_dir,state-h*state_dir))/(2*h)
    physical=np.array([central(d,x*0,ds*0) for d in np.eye(len(w))])
    drive=np.array([central(dw*0,d,ds*0) for d in np.eye(len(x))])
    fd=[error(physical,grad),error(gx,drive),error((gs*ds).sum(),central(dw*0,dx*0,ds))]
    # x[t0] changes sender at t0+1. Earliest receiver response follows
    # one intercell step and one subsequent controller update.
    t0=8
    v=x.copy()
    v[t0]+=.5
    changed=B.forward(cfg,v,state)
    exact=norm(changed.signals[:t0+3,1]-a.signals[:t0+3,1])
    earliest=norm(changed.signals[t0+3,1]-a.signals[t0+3,1])
    cut=B.decode(w,channels=channels,cut=True)
    isolated=norm(B.forward(cut,x,state).signals[:,1]-B.forward(cut,-x,state).signals[:,1])
    return dict(analytic=grad.tolist(),finite_difference=physical.tolist(),adjoint_error=pair,
          directional_mass=cons,max_fd=fd,early_difference=exact,first_permitted=earliest,
          relay_isolated=isolated,clock_gradients=grad[[5,17,32,33]].tolist(),
          passed=bool(max(fd)<2e-6 and pair<2e-9 and exact==0. and isolated==0. and
                      earliest>1e-12 and cons<5e-10))


def score(values,y):
    margin=np.asarray(values)*(2*y-1)
    return dict(correct=int(((np.asarray(values)>0)==y).sum()),n=len(y),
                bce=float(np.logaddexp(0,-margin).mean()),scores=values,mean_margin=float(margin.mean()))


def evaluate(w,channels,X,y,fit=False,cut=False):
    cfg=B.decode(w,channels=channels,cut=cut)
    maxmass=maxabs=0.
    minimum=1.
    derivative=np.zeros(len(w))
    initial_norms=[]
    drive_norms=[]
    values=[]
    for x,label in zip(X,y):
        t=B.forward(cfg,x)
        maxmass=max(maxmass,norm(t.states[:,:,:-2].sum(2)-1))
        minimum=min(minimum,float(np.min(t.states[:,:,:-2])))
        maxabs=max(maxabs,norm(t.states[:,:,-2]))
        values.append(t.score)
        if fit:
            grad,gx,gi=t.vjp()
            derivative+=(expit(t.score)-label)*grad/len(y)
            initial_norms.append(float(np.linalg.norm(gi)))
            drive_norms.append(float(np.linalg.norm(gx)))
    result=score(values,y)
    result.update(max_mass_error=maxmass,min_mass=minimum,max_abs_q=maxabs)
    if fit:
        derivative+=.0001*w
        result.update(gradient_norm=float(np.linalg.norm(derivative)),max_initial_sensitivity=max(initial_norms),
                      max_drive_sensitivity=max(drive_norms),penalized=result['bce']+.00005*float(w@w))
    return result,derivative


def run_arm(channels,A,y,X,t):
    w=np.zeros(B.SIZE)
    m,v=0.,0.
    hist=[]
    initial=evaluate(w,channels,X,t)[0]
    start=time.perf_counter()
    for j in range(21):
        row,grad=evaluate(w,channels,A,y,fit=True)
        row.update(step=j,raw=w.tolist(),gradient=grad.tolist())
        hist.append(row)
        if j==20:break
        m=.9*m+.1*grad
        v=.999*v+.001*grad**2
        w=w-.08*(m/(1-.9**(j+1)))/(np.sqrt(v/(1-.999**(j+1)))+1e-8)
    seconds=time.perf_counter()-start
    model=B.decode(w,channels=channels)
    end=evaluate(w,channels,X,t)[0]
    silent=evaluate(w,channels,X,t,cut=True)[0]
    clocks=[5,17,32,33]
    counts=np.max(abs(np.array([r['gradient'] for r in hist])),axis=0)
    return dict(channels=channels,history=hist,initial=initial,heldout=end,silent_receiver=silent,
             params=model.p.tolist(),relay=model.W.tolist(),lag=model.lag.tolist(),head=model.v.tolist(),
             nonzero_gradients=int((counts>1e-10).sum()),max_clock_gradients=counts[clocks].tolist(),
             fit_with_diagnostics_seconds=seconds,
             passed=bool(all(r['max_mass_error']<1e-10 and r['min_mass']>=0 and np.isfinite(r['bce'])
                             for r in [*hist,initial,end,silent]) and silent['correct']==len(t)//2))


def run():
    manifest=here/'NETWORK_MANIFEST.json'
    for f,h in json.loads(manifest.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    check1,check2=check(True),check(False)
    if not (check1['passed'] and check2['passed']):
        return dict(check1=check1,check2=check2,passed=False)
    (A,y),(X,t)=B.dataset()
    row=np.linalg.solve(A.T@A+.001*len(y)*np.eye(A.shape[1]),A.T@(2*y-1))
    linear=score((X@row).tolist(),t)
    fixed=score([0.]*len(X),t)
    results=[run_arm(flag,A,y,X,t) for flag in (True,False)]
    return dict(manifest=hashfile(manifest),check1=check1,check2=check2,
                fit_pairs=A[::2].tolist(),heldout_pairs=X[::2].tolist(),
                start=B.INIT.tolist(),base=B.BASE.tolist(),ordered_ridge=linear,unordered=fixed,arms=results,
                passed=bool(all(r['passed'] for r in results)))

if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'NETWORK_RESULT.json')
    if dst.parent!=here:raise ValueError('local file only')
    with dst.open('x') as f:
        try:q=run()
        except Exception:q=dict(passed=False,error=traceback.format_exc())
        q['total_seconds']=time.perf_counter()-start
        json.dump(q,f,allow_nan=False,indent=2)
    print(q['passed'],q['total_seconds'],q.get('error'))
    if not q['passed']:raise SystemExit(1)

