"""R17 all-fold manual derivatives, explicit Adam and QR readouts. CPU core 2."""
import os
if __name__=='__main__':os.sched_setaffinity(0,{2})
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']: os.environ[key]='1'
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
from scipy.linalg import lstsq
from scipy.special import expit
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info
HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]/'optical_study'
INPUT='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
sha=lambda b:sha256(b).hexdigest()
digest=lambda x:sha(x.tobytes())
peak=lambda x:float(np.max(abs(x)))

def centers(x,y,seed):
    r=np.random.default_rng(seed)
    result=[]
    for c in range(10):
        rows=x[y==c]
        p=rows[r.choice(len(rows),5,replace=False)]
        for _ in range(8):
            labels=np.add.accumulate((rows[:,None]-p)**2,axis=2)[:,:,-1].argmin(axis=1)
            for k in range(5):
                selected=rows[labels==k]
                if len(selected):p[k]=np.add.accumulate(selected,axis=0)[-1]/len(selected)
        result.append(p)
    return np.vstack(result)

def radial(x,p):
    # Mean of 64 squared differences, with bandwidth four.
    d=np.einsum('ij,ij->i',x,x)[:,None]+np.einsum('ij,ij->i',p,p)-2*x@p.T
    return np.exp(-d/16.)

def normalize(h):
    m=np.mean(h,axis=0)
    diff=h-m
    s=np.sqrt(np.mean(diff*diff,axis=0))
    assert min(s)>1e-13
    return diff/s,m,s

def optimal(z,t):
    # QR with rank-revealing column pivoting.
    A=np.vstack([z,np.sqrt(.001*len(z))*np.eye(z.shape[1])])
    b=np.vstack([t,np.zeros((z.shape[1],t.shape[1]))])
    w,_,rank,_=lstsq(A,b,lapack_driver='gelsy')
    assert rank==z.shape[1]
    return w

def objective(z,w,t):
    return float(np.sum((z@w-t)**2)/len(z)+.001*np.sum(w*w))

def gradients(x,p,h,z,s,w,t,chain=1.):
    q=2./len(x)*(z@w-t)
    dw=z.T@q+.002*w
    A=q@w.T
    g=(A-A.mean(axis=0)-z*(A*z).mean(axis=0))/s
    d=g*h*chain
    dp=(d.T@x-d.sum(axis=0)[:,None]*p)/8
    return dp,dw

def channel(a):
    # Group the harmonic into a single complex exponential and differentiate it.
    beta=-1.-np.log(np.cosh(1-a))
    mode=1.9409695228801614+7.427856749953129j
    coeff=np.cosh(.9)
    v=coeff*np.exp(1.5*beta)
    e=.008*coeff*mode*np.exp((1+mode)*beta)
    return 3*(v-e.real),3*np.tanh(1-a)*(1.5*v-((1+mode)*e).real)

def transmitter(h):
    # Fixed-point iteration is independent of the source's four Newton steps.
    lo=1./np.cosh(.8); scale=.9*(1./np.cosh(.5)-lo)
    c=lo+scale*(h+.05/.9)
    a=1.-np.arccosh(1./c)
    fa,ga=channel(a)
    raw=np.log(a-.2)-np.log(.5-a)-fa
    u=np.full_like(a,.35)
    for _ in range(20):
        y,gy=channel(u)
        u=.2+.3*expit(raw+y)
    y,gy=channel(u)
    sigmoid=expit(raw+y)
    slope=.3*sigmoid*(1.-sigmoid)
    residual=peak(u-.2-.3*sigmoid)
    b=1.-np.arccosh(np.e*np.cosh(1-u))
    recovered=(np.e/np.cosh(1-b)-lo)/scale-.05/.9
    da=scale/(c*np.sqrt(1.-c*c))
    dz=1./(a-.2)+1./(.5-a)-ga
    du=slope/(1-slope*gy)
    db=np.e*np.sinh(1-u)/np.sinh(1-b)
    dh=np.e*np.tanh(1-b)/np.cosh(1-b)/scale
    chain=da*dz*du*db*dh
    assert max(residual,peak(chain-1),peak(recovered-h))<1.e-10
    return recovered,chain,dict(residual=residual,derivative_identity_error=peak(chain-1),
                             observed_fixed_point_gain=peak(slope*gy),response_error=peak(recovered-h))

def audit(x,p,t,xv,w0,intercept):
    h=radial(x,p)
    z,m,s=normalize(h); loss=objective(z,w0,t)
    q0,dw=gradients(x,p,h,z,s,w0,t)
    wall,jac,meta=transmitter(h)
    a,b,c=normalize(wall)
    w=optimal(a,t)
    q1,_=gradients(x,p,h,a,c,w0,t,jac)
    q2,d2=gradients(x,p,h,a,c,w,t,jac)
    hv=radial(xv,p)
    H,_,held=transmitter(hv)
    direct=(hv-m)/s@w0+intercept
    pred=(H-b)/c@w+intercept
    assert np.array_equal(pred.argmax(axis=1),direct.argmax(axis=1))
    info=dict(**meta,held_response_error=held['response_error'],held_logit_error=peak(pred-direct),
              fixed_readout_gradient_error=peak(q1-q0),projected_gradient_error=peak(q2-q0),
              readout_stationarity=max(peak(dw),peak(d2)),radial_identity_error=peak(h-np.exp(-cdist(x,p,'sqeuclidean')/16)),
              objective_error=max(abs(loss-objective(a,w0,t)),abs(loss-objective(a,w,t))),
              min_deviation=float(np.min(s)),center_grad_norm=float(np.linalg.norm(q0)))
    assert max(v for k,v in info.items() if k.endswith('error') or k=='readout_stationarity')<1.e-9
    info['physical_pred_sha']=digest(pred.argmax(axis=1).astype('u1'))
    return info

def finite_difference(x,p,t,w0):
    rng=np.random.default_rng(20261210)
    out=[]
    def val(P,W,proj=False,physical=False):
        r=np.exp(-cdist(x,P,'sqeuclidean')/16)
        if physical:r=transmitter(r)[0]
        z,_,_=normalize(r)
        return objective(z,optimal(z,t) if proj else W,t)
    for k in range(4):
        U=rng.standard_normal(p.shape); V=rng.standard_normal(w0.shape)
        U/=np.linalg.norm(U); V/=np.linalg.norm(V)
        perturb=w0+.025*rng.standard_normal(w0.shape)
        h=radial(x,p); z,_,s=normalize(h)
        for which in ['joint','project','head']+(['physical'] if k==0 else []):
            a,b=(U,V) if which=='joint' else (U*0,V) if which=='head' else (U,V*0)
            W=w0 if which in ('project','physical') else perturb
            dp,dw=gradients(x,p,h,z,s,W,t)
            deriv=float(np.sum(a*dp)+np.sum(b*dw))
            f=lambda t0:val(p+a*t0,W+b*t0,which in ('project','physical'),which=='physical')
            h0=.0001
            ref=(f(-2*h0)-8*f(-h0)+8*f(h0)-f(2*h0))/(12*h0)
            assert abs(deriv-ref)<1.e-8
            out.append(dict(direction=k,case=which,analytic=deriv,finite=ref,abs_error=abs(deriv-ref)))
    return out

class Adam:
    def __init__(self,param,lr):
        self.lr=lr; self.m=np.zeros_like(param); self.v=np.zeros_like(param)
    def move(self,param,g,t):
        self.m=.9*self.m+.1*g
        self.v=.999*self.v+.001*g*g
        mhat=self.m/(1-.9**t)
        vhat=self.v/(1-.999**t)
        param-=self.lr*mhat/(np.sqrt(vhat)+1.e-8)

def trial(X,Y,ids,seed,saved):
    train=np.delete(np.arange(len(X)),ids)
    x,y=X[train],Y[train]
    test=X[ids]
    T=2*np.eye(10)[y]-1.
    c=T.mean(axis=0); t=T-c
    p0=centers(x,y,seed)
    H=radial(x,p0); Z,_,_=normalize(H)
    w0=optimal(Z,t)
    rec=dict(start=int(ids[0]),seed=seed,n=len(ids),center_sha=digest(p0),
            audit=audit(x,p0,t,test,w0,c),models={})
    if seed==271 and ids[0]==0:rec['differences']=finite_difference(x,p0,t,w0)
    def checkpoint(name,p,w):
        h=radial(x,p); z,m,s=normalize(h)
        wstar=optimal(z,t)
        if w is None:w=wstar
        J=objective(z,w,t); JP=objective(z,wstar,t)
        delta=w-wstar
        gap=float(np.sum((z@delta)**2)/len(z)+.001*np.sum(delta**2))
        assert abs((J-JP)-gap)<1.e-10
        pred=((radial(test,p)-m)/s@w+c).argmax(axis=1).astype('u1')
        alt=((radial(test,p)-m)/s@wstar+c).argmax(axis=1).astype('u1')
        dp,dw=gradients(x,p,h,z,s,w,t)
        row=dict(correct=int(sum(pred==Y[ids])),loss=J,sha=digest(pred),projected_loss=JP,
                 gap=gap,drift=0 if name=='direct' else int(sum(pred!=baseline)),
                 center_displacement=float(np.linalg.norm(p-p0)),clamped=int(sum((abs(p)==1).ravel())),
                 readout_gradient=float(np.linalg.norm(dw)),center_gradient=float(np.linalg.norm(dp)),
                 refit_correct=int(sum(alt==Y[ids])),refit_changed=int(sum(alt!=pred)))
        if name.startswith('head'):assert np.array_equal(alt,baseline)
        rec['models'][name]=row
        saved[f'{seed}_{ids[0]}_{name}']=np.stack([pred,alt])
        return pred
    baseline=checkpoint('direct',p0,w0)
    for method in ('head','joint','warm','project'):
        p=p0.copy()
        w=w0.copy() if method=='warm' else np.zeros_like(w0)
        opt_p=Adam(p,.01); opt_w=Adam(w,.002)
        for it in range(1,201):
            if method=='head':
                dw=(2./len(x))*(Z.T@(Z@w-t))+.002*w
            else:
                h=radial(x,p); z,_,s=normalize(h)
                if method=='project': w=optimal(z,t)
                dp,dw=gradients(x,p,h,z,s,w,t)
                opt_p.move(p,dp,it)
                np.clip(p,-1.,1.,out=p)
                if it==1 and method=='joint':assert np.array_equal(p,p0)
            if method!='project':opt_w.move(w,dw,it)
            if it in (10,50,200):
                checkpoint(method+str(it),p,None if method=='project' else w)
    return rec

def archive(result,saved):
    order=list(result['folds'][0]['models'])
    table=[]
    for row in result['folds']:
        prefix=f"{row['seed']}_{row['start']}_"
        table.append(np.stack([saved[prefix+k].T for k in order],axis=1))
    pred=np.concatenate(table,axis=0)
    assert pred.shape==(5391,13,2)
    np.savez_compressed(HERE/'HELD.npz',labels=saved['labels'],predictions=pred)
    result['held_sha']=sha((HERE/'HELD.npz').read_bytes())
    result['order']=order
    (HERE/'CPU.json').write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')

def main():
    assert os.sched_getaffinity(0)=={2} and all(t['num_threads']==1 for t in threadpool_info())
    X,Y=load_digits(return_X_y=True)
    assert sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==INPUT
    X=X/8.-1.
    ref=json.loads((STUDY/'CLOCK_CPU.json').read_bytes())['folds']
    result=dict(input_sha=INPUT,folds=[])
    saved={'labels':Y.astype('u1')}
    for seed in (271,577,911):
        for idx in np.array_split(np.arange(len(X)),5):
            r=trial(X,Y,idx,seed,saved)
            old=ref[len(result['folds'])]
            assert r['center_sha']==old['center_sha']
            assert r['models']['direct']['sha']==old['models']['G4'][1]
            assert r['audit']['physical_pred_sha']==r['models']['direct']['sha']
            result['folds'].append(r)
            print(seed,int(idx[0]),{k:q['correct'] for k,q in r['models'].items()},flush=True)
    archive(result,saved)
if __name__=='__main__':main()

