"""Verify the non-Gaussian counterexample and an independent interval PDE."""
import json
from pathlib import Path
import numpy as np
from scipy.fft import dst,idst
from scipy.special import ndtri
from operators import components, hit, gaussian

def interval_grid(a,b,t,n=4095):
    length=a+b
    u=np.arange(1,n+1)/(n+1)
    lam=-2*((n+1)/length)**2*np.sin(np.pi*u/2)**2
    values=idst(dst(np.ones(n),type=1)*np.exp(t*lam),type=1)
    return float(np.interp(b/length, np.r_[0,u,1], np.r_[0,values,0]))

def main():
    errors=[];cases=[]
    for a,b in ((.3,.7),(1.,1.),(1.6,.8),(2.,.1)):
        for t in (.1,.4,1.,2.):
            p,q=hit(a,t),hit(b,t)
            ind,shared,rev=components(p,q)
            e=rev-(p+q-1+interval_grid(a,b,t))
            errors.append(abs(e))
            cases.append(dict(a=a,b=b,t=t,p=p,q=q,independent=ind,shared=shared,reversed=rev,
                              signed_mixture=.5*(shared+rev),independent_pde_error=e))
    assert max(errors)<3e-6
    p=.5
    t=float(1/ndtri(.25)**2)
    ind,shared,rev=components(p,p)
    vars=[.5*(shared+rev),ind]
    grid=np.array([.07,.2,.4,.6,.8,.95])
    across=np.linspace(-.94,.94,7)
    gauss_error=max(float(np.max(abs(gaussian(grid,grid[::-1],r)-gaussian(grid,grid[::-1],r,56)))) for r in across)
    # Two horizons identify two independent mixture coordinates for this example.
    v=components(hit(1,np.array([.5,2.])),hit(1,np.array([.5,2.])))
    design=v[:,1:]-v[:,:1]
    w=np.array([.2,.5,.3])
    recovered=np.linalg.solve(design,v@w-v[:,0])
    assert np.max(abs(recovered-w[1:])) < 1e-12
    Path(__file__).with_name('verification.json').write_text(json.dumps(dict(
        p_half=dict(t=t,independent=ind,positive=shared,negative=rev,zero_cov_mixture=vars[0],gap=vars[0]-vars[1]),
        max_pde_error=max(errors),max_gaussian_quadrature_change=gauss_error,two_horizon_matrix=design.tolist(),
        condition=float(np.linalg.cond(design)),positive_and_negative_weights=recovered.tolist(),cases=cases),indent=2)+'\n')
if __name__=='__main__':main()
