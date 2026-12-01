"""Train an affine serial network on three differences of terminal log-Laplace observations."""
import json
from time import perf_counter
import platform
import numpy as np
from scipy.optimize import least_squares
from serial import DX,ETA,S,discounted_samples,exponent,f,interventions,terminal_times

def coords(X,B):
    z=np.einsum('np,pjk->njk',X,B)
    return np.exp(z[:,:,0]),z[:,:,1],np.exp(z[:,:,2])

def difference(X,B,differential=False):
    u,w,sig=coords(X,B)
    a=DX/sig
    h=ETA/sig
    fw=f(w[:,:,None],S)
    df=1+w[:,:,None]/np.sqrt(w[:,:,None]**2+2*S)
    wu=w+h
    plus=f(wu,S[0])
    dp=1+wu/np.sqrt(wu**2+2*S[0])
    change=plus-fw[:,:,0]
    D=np.concatenate([a[:,:,None]*fw,(u*change)[:,:,None]],axis=2)
    if not differential:return D
    # Local backpropagation Jacobian: observations × hidden coordinates per key and unit.
    J=np.zeros(D.shape+(3,))
    J[:,:,:2,1]=a[:,:,None]*df
    J[:,:,:2,2]=-D[:,:,:2]
    J[:,:,2,0]=D[:,:,2]
    J[:,:,2,1]=u*(dp-df[:,:,0])
    J[:,:,2,2]=-u*dp*h
    I=np.eye(D.shape[1])
    return np.einsum('np,njvr,jl->njvplr',X,J,I).reshape(D.size,B.size)

def fit_gradient(X,observed):
    initial=np.zeros((X.shape[1],observed.shape[1],3))
    initial[0,:,0]=np.log(.75);initial[0,:,2]=np.log(.3)
    def residual(v):return (difference(X,v.reshape(initial.shape))-observed).ravel()
    def jac(v):return difference(X,v.reshape(initial.shape),True)
    out=least_squares(residual,initial.ravel(),jac=jac,method='trf',ftol=1e-12,xtol=1e-12,gtol=1e-12,max_nfev=500)
    assert out.success
    return out.x.reshape(initial.shape),dict(calls=out.nfev,optimality=out.optimality)

def fit_direct(X,observed):
    shape=(X.shape[1],observed.shape[1],3)
    B=np.empty(shape)
    total=[]
    for j in range(observed.shape[1]):
        k1,k2,h=observed[:,j].T
        with np.errstate(divide='ignore',invalid='ignore'):
            c=(S[1]/k2-S[0]/k1)/(k2-k1)
            a=np.sqrt(.5/c)
            sigma=DX/a
            w=a*(c*k1-S[0]/k1)
            u=h/(f(w+ETA/sigma,S[0])-f(w,S[0]))
        good=(k1>0)&(k2>k1)&(c>0)&(u>0)&np.isfinite(w)&np.isfinite(sigma)
        assert np.linalg.matrix_rank(X[good])==X.shape[1]
        Y=np.column_stack([np.log(u[good]),w[good],np.log(sigma[good])])
        B[:,j]=np.linalg.lstsq(X[good],Y,rcond=None)[0]
        total.append(int(len(X)-sum(good)))
    return B,dict(rejected_keys_by_stage=total)

def observed_sample(rng,X,B,n):
    u,w,s=coords(X,B)
    out=[]
    for a,b,c in zip(u,w,s):
        means=np.array([discounted_samples(terminal_times(rng,xx,yy,n),np.inf).mean(0)
                for xx,yy in interventions(a,b,c,np.eye(len(b)))])
        assert np.min(means)>0
        h=-np.log(means)
        out.append(np.column_stack([h[1:4]-h[0],h[4:,0]-h[0,0]]))
    return np.array(out)

def score(X,actual,fit):
    u,w,s=coords(X,actual)
    a,b,c=coords(X,fit)
    physical=np.array([u*s,w*s,s]);pred=np.array([a*c,b*c,c])
    errors=np.sqrt(np.mean((pred-physical)**2,axis=(1,2)))
    baseline=lambda x,y:np.exp(-np.sum(x*f(y,.55),axis=1))
    # A previously unobserved simultaneous mixed intervention applied to held keys.
    mix=lambda x,y,z:baseline(x+np.array([.07,0.,.04])/z,y+np.array([0.,-.055,.03])/z)
    return dict(physical_rmse=errors.tolist(),held_unused_discount_mae=np.mean(abs(baseline(u,w)-baseline(a,b))),
        held_unseen_intervention_mae=np.mean(abs(mix(u,w,s)-mix(a,b,c))),
        weight_max_error=float(np.max(abs(actual-fit))))

def main():
    rng=np.random.default_rng(2704305)
    train=np.column_stack([np.ones(48),rng.uniform(-1,1,(48,4))])
    test=np.column_stack([np.ones(128),rng.uniform(-1,1,(128,4))])
    B=rng.uniform(-.12,.12,(5,3,3))
    B[0,:,0]=np.log([.48,.62,.55]);B[0,:,1]=[.20,.20,-.35];B[0,:,2]=np.log([.23,.35,.18])
    B[:,1,1]=B[:,0,1]
    q=rng.normal(size=B.shape);q/=np.linalg.norm(q)
    d0=(difference(train,B+q*1e-5)-difference(train,B-q*1e-5)).ravel()/2e-5
    d1=difference(train,B,True)@q.ravel()
    check=float(np.max(abs(d0-d1)));assert check<1e-8
    rows=[]
    for n in [0,512,4096]:
        for rep in range(1 if not n else 5):
            stamp=perf_counter()
            data=difference(train,B) if not n else observed_sample(rng,train,B,n)
            acquisition=perf_counter()-stamp
            r=dict(paths_per_arm=n,replicate=rep,train_keys=len(train),arms=7,acquisition_seconds=acquisition,measured_paths=n*len(train)*7)
            for method,func in [('direct',fit_direct),('full_gradient',fit_gradient)]:
                clock=[];fitted=None
                for _ in range(5):
                    start=perf_counter();fitted,metadata=func(train,data)
                    clock.append(perf_counter()-start)
                median=float(np.median(clock))
                r[method]=dict(metrics=score(test,B,fitted),fit_seconds=clock,fit_seconds_median=median,stats=metadata,
                    fit_plus_acquisition_seconds=acquisition+median)
            rows.append(r)
    return dict(platform=platform.platform(),numpy=np.__version__,target_weights=45,held_keys=128,
        derivative_direction_check_max_abs=check,rows=rows)

if __name__=='__main__':print(json.dumps(main(),indent=2,allow_nan=False))
