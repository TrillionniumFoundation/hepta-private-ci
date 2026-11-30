"""Independent dense Fréchet replay of the original transport and reset sequence."""
import json
from pathlib import Path
import tempfile
import sys

import numpy as np
from scipy.linalg import expm, expm_frechet
from scipy.special import exprel
from threadpoolctl import threadpool_limits
import study

def independent(grid,T):
    X,theta,weights=study.params(T)
    reset=1+np.argmin(abs(grid-.3));n=len(grid)+1
    s=np.zeros(n);s[reset]=1.
    ds=np.zeros((3,n))
    k=len(grid); gap=np.diff(grid); h=np.r_[grid[0],gap]
    v=np.diff(np.r_[0.,(grid[:-1]+grid[1:])/2,grid[-1]+gap[-1]/2])
    D=.23**2/2; loss=0.; grad=np.zeros(3)
    all_states=[s.copy()]
    for t in range(T):
        u=np.tanh(X[t]@theta);mu=.4*u
        # Independent complex-step derivative of the real generator.
        def matrix(m):
            west=D*np.reciprocal(exprel_safe(m*h/D))/(v*h)
            east=D*np.reciprocal(exprel_safe(-m*gap/D))/(v[:-1]*gap)
            return (np.diag(np.r_[0.,-west-np.r_[east,0.]])+np.diag(west,-1)
                    +np.diag(np.r_[0.,east],1))
        A=matrix(mu)
        Ap=matrix(mu+1e-20j).imag/1e-20
        P,Pp=expm_frechet(.125*A,.125*Ap)
        P[0]=0;P[0,reset]=1;Pp[0]=0
        ds=ds@P+(.4*(1-u*u)*X[t])[:,None]*(s@Pp)
        s=s@P;all_states.append(s.copy())
        loss+=weights[t]*s[0];grad+=weights[t]*ds[:,0]
    terminal=np.r_[.13,.06*np.sin(2.7*grid)]
    return loss+s@terminal,grad+ds@terminal,np.array(all_states)

def exprel_safe(x):
    y=np.empty_like(x)
    np.divide(np.expm1(x),x,out=y,where=x!=0)
    y[x==0]=1
    return y

def main(upstream):
    records=[]
    with tempfile.TemporaryDirectory() as tmp,threadpool_limits(1):
        c,unused=study.compile_lib(tmp,Path(upstream))
        for N,T in ((12,32),(48,32),(12,256)):
            grid=np.linspace(.015,1.30,N);ref=independent(grid,T)
            X,theta,weights=study.params(T)
            g=study.run(c,grid,T,X,theta,weights,None)
            err=[float(abs(ref[0]-g[0])),float(abs(ref[1]-g[1]).max()),
                 float(abs(ref[2]-g[2]).sum(1).max())]
            assert max(err)<2e-11
            records.append(dict(atoms=N,steps=T,loss_error=err[0],gradient_error=err[1],state_l1_error=err[2]))
    return records
if __name__=="__main__":
    print(json.dumps(main(sys.argv[1]),indent=2))
