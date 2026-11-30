from pathlib import Path
import argparse
import json
import sys
from time import perf_counter
import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr

def run(src,dest,seed):
    sys.path.insert(0,str(src));import study as s
    N=32768; rng=np.random.default_rng(seed+1000*N)
    x=rng.normal(size=(N,s.DIM));teacher=s.prob(x,s.TEACHER,s.MIX,s.BIAS)
    held=np.random.default_rng(76000+seed).normal(size=(6000,s.DIM))
    rows=[];dim=s.K*s.DIM
    def pack(w,v,b):return np.r_[w.ravel(),v,b]
    def unpack(q):return q[:dim].reshape(s.K,s.DIM),q[dim:-1],q[-1]
    def retract(q):
        w,v,c=unpack(q);return pack(w/np.linalg.norm(w,axis=1)[:,None].clip(1e-12),np.maximum(v,1e-6),max(c,1e-6))
    def model(q,jacobian=False):
        w,v,c=unpack(q);h,hp=s.hidden(x,w);u=h@v+c
        p=(2*ndtr(-u)).clip(1e-12,1-1e-12)
        if not jacobian:return p
        dp=-s.S*np.exp(-.5*u*u)
        tangent=x[:,None,:]-(x@w.T)[:,:,None]*w[None,:,:]
        j=np.column_stack((((dp[:,None]*v*hp)[:,:,None]*tangent).reshape(N,-1),dp[:,None]*h,dp))
        return p,j
    def ce(p,t):return -np.mean(t*np.log(p)+(1-t)*np.log1p(-p))
    def score(q):
        w,v,c=unpack(q);return s.metrics(held,w,v,c)
    for shots in (1,16,256,0):
        if shots:
            count=rng.binomial(shots,teacher);target=count/shots;moment_target=(count+.5)/(shots+1)
        else:target=moment_target=teacher
        tm=perf_counter();d=s.direct(x,moment_target,np.full(N,1/N));direct=pack(*d[:3]);init_secs=perf_counter()-tm
        rg=np.random.default_rng(58629+seed);rand=retract(pack(rg.normal(size=(s.K,s.DIM)),np.full(s.K,.5),.5))
        for key,start,overhead in [('direct',direct,init_secs),('random',rand,0.)]:
            rec=dict(shots=shots,initialization=key,init_seconds=overhead,initial=score(start),fisher={})
            t=perf_counter();q=start.copy();solve_secs=0.
            for it in range(1,9):
                p,j=model(q,True);weight=1/(p*(1-p));res=weight*(p-target)
                g=j.T@res/N;f=(j.T*weight)@j/N
                damp=1e-6;delta=np.linalg.solve(f+damp*np.eye(f.shape[0]),-g)
                base_loss=ce(p,target);step=1.;accepted=False
                while step>=2**-18:
                    cand=retract(q+step*delta)
                    if ce(model(cand),target)<=base_loss+1e-14:q=cand;accepted=True;break
                    step/=2
                solve_secs+=perf_counter()-t
                if it in (1,3,8):
                    rec['fisher'][it]=dict(**score(q),seconds=overhead+solve_secs,step=step,accepted=accepted,
                                            mean_ce=float(ce(model(q),target)))
                t=perf_counter()
            def objective(q):
                raw,_,_=unpack(q);n=np.linalg.norm(raw,axis=1)[:,None].clip(1e-12)
                z=q.copy();z[:dim]=(raw/n).ravel()
                p,j=model(z,True);g=j.T@((p-target)/(p*(1-p)))/N
                g[:dim]=(g[:dim].reshape(s.K,s.DIM)/n).ravel()
                return ce(p,target),g
            t=perf_counter()
            opt=minimize(objective,start,jac=True,method='L-BFGS-B',bounds=[(None,None)]*dim+[(1e-6,5.)]*(s.K+1),
                         options={'maxiter':180,'gtol':1e-9,'ftol':1e-13,'maxls':40})
            elapsed=perf_counter()-t;rec['lbfgs']=dict(**score(retract(opt.x)),seconds=overhead+elapsed,steps=opt.nit,success=bool(opt.success))
            rows.append(rec);(dest/f'seed-{seed}.json').write_text(json.dumps(rows,indent=2)+'\n')
            print(seed,shots,key,rec['fisher'][8]['rmse'],rec['lbfgs']['rmse'],flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('dest',type=Path);ap.add_argument('seed',type=int);a=ap.parse_args()
    run(a.source.resolve(),a.dest,a.seed)
