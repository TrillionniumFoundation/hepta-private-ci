"""Paired E6 feature calibration. No independent model or heldout seed use."""
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
import sys
import pairs as e
from pairs import check,NET,np,sha,pack
sys.path.insert(0,str(e.ROOT/'reproduction'))
from wsp4vla import protected_delta
from scipy.optimize import minimize

from margin import dyad,strict

def bound(c,x,w):
    a=np.vstack((x,c))
    y=np.vstack(((c-x)@w.T,np.zeros((len(x),len(w)))))
    fit=np.linalg.lstsq(a,y,rcond=1.e-9)[0]
    z=y-a@fit
    check(np.max(abs(z))<1.e4,'witness magnitude')
    grid=2**38
    z=np.rint(z*grid).astype('i8')
    pin=sha(z.astype('<i8').tobytes())
    z=z.astype(object)
    ai,sa=dyad(a)
    wi,sw=dyad(w)
    n=len(c)
    target=(ai[n:]-ai[:n])@wi.T
    inner=F(int((target*z[:n]).sum()),grid*sa*sw)
    energy=F(int((target*target).sum()),(sa*sw)**2)
    norm=F(int((z*z).sum()),grid*grid)
    cross=ai.T@z
    s=int((cross*cross).sum())
    top=isqrt(s)
    radius=F(top+int(top*top!=s),sa*grid)
    lower=2*inner-norm-128*radius
    check(energy>0 and 0<lower<=energy,'dual')
    return dict(dual=pin,max_norm=64,energy=float(energy),lower=float(lower),
                fraction=float(lower/energy),cross_upper=float(radius),
                fraction_floor=int(lower*10**8//energy),condition=float(np.linalg.cond(c)))

def score(out):
    p=1./(1+np.exp(-np.clip(out[:,3],-700,700)))
    t=2*p-1
    return np.column_stack((np.zeros(len(t)),out[:,:3],-t,t))

def forward(x,ind,delta):
    w=NET['w1'].copy()
    w[:,ind]+=delta
    return score(np.tanh(x@w.T+NET['b1'])@NET['w2'].T+NET['b2'])

def gradient(c,x,w):
    k=(len(x)-1)//2
    ridge=np.partition(np.linalg.norm(x,axis=1),k)[k]**2
    h=x.T@x+2*(c.T@c)+ridge*np.eye(x.shape[1])
    y=x.T@((c-x)@w.T)
    lo,hi=np.linalg.eigvalsh(h)[[0,-1]]
    beta=(np.sqrt(hi)-np.sqrt(lo))/(np.sqrt(hi)+np.sqrt(lo))
    a=b=np.zeros_like(y)
    for _ in range(4096):
        g=h@b-y
        t=b-g/hi
        b=t+beta*(t-a)
        a=t
    res=float(np.linalg.norm(h@a-y))
    check(res/lo<1.e-8,'quadratic optimization')
    return a.T,dict(steps=4096,residual=res,error_bound=float(res/lo),cond=float(hi/lo))

def distiller(d,tag):
    j=e.SLICES[tag]
    x=np.vstack((d[tag],d['x']))
    y=np.vstack((d['q'],d['q']))
    mask=np.vstack((d['mask'],d['mask']))
    factors=np.repeat([1.,2.],len(d['q']))[:,None]*mask/len(d['q'])
    base=x@NET['w1'].T+NET['b1']
    z=x[:,j]
    def objective(flat):
        delta=flat.reshape(48,len(j))
        h=np.tanh(base+z@delta.T)
        out=h@NET['w2'].T+NET['b2']
        q=score(out)
        r=q-y
        u=r*factors
        loss=.5*(np.sum(u*r)+2**-14*np.sum(flat*flat))
        last=(u[:,5]-u[:,4])*.5*(1-q[:,5]**2)
        go=np.column_stack((u[:,1:4],last))
        gh=(go@NET['w2'])*(1-h*h)
        return float(loss),(gh.T@z).ravel()+2**-14*flat
    return objective

def nonlinear(d,tag):
    fn=distiller(d,tag)
    x0=np.zeros(48*len(e.SLICES[tag]))
    initial=fn(x0)[0]
    fit=minimize(fn,x0,method='L-BFGS-B',jac=True,options=dict(gtol=1.e-9,ftol=1.e-15,maxiter=256))
    check(np.isfinite(fit.x).all() and fit.fun<initial,'nonlinear BP')
    return fit.x.reshape(48,-1),dict(initial=initial,final=float(fit.fun),
          gradient_inf=float(np.max(abs(fit.jac))),converged=bool(fit.success),steps=int(fit.nit))

def margins(d,c,delta):
    q=d['q']
    mask=d['mask']
    a=np.argmax(np.where(mask,q,-np.inf),axis=1)
    row=np.arange(len(a))
    shift=abs(c@delta.T)@abs(NET['w2']).T
    radius=np.column_stack((np.zeros(len(a)),shift[:,:3],.5*shift[:,3],.5*shift[:,3]))
    gap=q[row,a,None]-q
    total=radius[row,a,None]+radius
    use=mask.copy()
    use[row,a]=False
    check(np.min(gap[use])>0 and np.min(total[use])>=0,'positive clean margin')
    take=use&(total>0)
    scale=min(1.,float(.9*np.min(gap[take]/total[take]))) if take.any() else 1.
    return scale,float(np.min((gap-total)[use]))

def archive(delta,ind,target=None):
    m=e.deepcopy(e.MODEL)
    w=NET['w1'].copy()
    w[:,ind]+=delta
    if target is not None:
        w[:,ind]=target
    check(np.isfinite(w).all(),'weights')
    m['network']['w1']=w.tolist()
    old=pack(e.MODEL)
    raw=e.gzip.compress(pack(m),compresslevel=1,mtime=0)
    saved=e.json.loads(e.gzip.decompress(raw))
    now=np.array(saved['network']['w1'])
    check(np.array_equal(w.view('u8'),now.view('u8')),'reload')
    diff=now-NET['w1']
    change=diff[:,ind]
    check(sum((F(a)-F(b))**2 for a,b in zip(now[:,ind].flat,NET["w1"][:,ind].flat,strict=True))<=64**2,'dual scope')
    verify=now.copy()
    verify[:,ind]=NET['w1'][:,ind]
    saved['network']['w1']=verify.tolist()
    check(pack(saved)==old,'protected bytes')
    return raw,change,dict(sha=sha(raw),changed=int(np.count_nonzero(diff)),
                           norm=float(np.linalg.norm(change)))

def selected(d,tag):
    ind=e.SLICES[tag]
    c=d['x'][:,ind]
    x=d[tag][:,ind]
    w=NET['w1'][:,ind]
    return c,x,w,ind

def calibrate():
    data=e.collect()
    # Geometric check is run over all three tasks before fitting any candidate.
    diagnostics={}
    for name in e.SLICES:
        c,x,w,_=selected(data,name)
        diagnostics[name]=dict(e.geometry(c,x,w),**bound(c,x,w))
    plans={}
    report={}
    for name in e.SLICES:
        c,x,w,j=selected(data,name)
        zero=np.zeros_like(w)
        soft=protected_delta(w,x,c,precision='reference')
        paper=protected_delta(w,x,c).astype(float)
        free=protected_delta(w,x,c,precision='reference',protection=0)
        bp,linear=gradient(c,x,w)
        learn,nonlinear_fit=nonlinear(data,name)
        linear['distance']=float(np.linalg.norm(bp-soft))
        alpha,_=margins(data,c,soft)
        changes=dict(zero=zero,paper=paper,soft=soft,free=free,gradient=bp,
                     distill=learn,margin=alpha*soft)
        if name=='threshold':
            changes['permute']=w[:,e.ORDER]-w
        stats={}
        actors={}
        for method,delta in changes.items():
            raw,change,notes=archive(delta,j,w[:,e.ORDER] if method=="permute" else None)
            stored=e.Actor(e.json.loads(e.gzip.decompress(raw)))
            actors[method]=raw
            q0=data['q']
            clean=forward(data['x'],j,change)
            broken=forward(data[name],j,change)
            def flips(q):
                act=lambda s:np.argmax(np.where(data['mask'],s,-np.inf),axis=1)
                return int(sum(act(q)!=act(q0)))
            if method=='margin':
                notes["slack_floor_pico"]=strict(data,j,stored.network["w1"])
                _,slack=margins(data,c,change)
                check(slack>1.e-12 and flips(clean)==0,'action protection')
            a=np.sum((c@change.T)**2)
            b=np.sum((x@change.T-(c-x)@w.T)**2)
            check(a+b>=diagnostics[name]['lower']-1.e-9,'verified dual')
            for inputs,fast in ((data['x'],clean),(data[name],broken)):
                reread=np.stack([e.read(stored,None,None,xi) for xi in inputs])
                check(flips(reread)==flips(fast) and np.max(abs(fast-reread))<1.e-11,'reloaded predictions')
            stats[method]=dict(**notes,clean_flips=flips(clean),fault_flips=flips(broken),
                clean_squared=float(a),repair_squared=float(b))
        plans[name]=actors
        report[name]=dict(certificate=diagnostics[name],matched_gradient=linear,
                         score_gradient=nonlinear_fit,margin_factor=alpha,margin_slack=slack,
                         train_triggered=int(sum(data[name+'_seen'])),edits=stats)
    return plans,report
