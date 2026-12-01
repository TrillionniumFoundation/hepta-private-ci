"""Independent observed-likelihood negative curvature with native price features.

One exact second-stage event, with its intermediate state integrated out.
Louis' Hessian identity is checked against finite differences of the score.
"""
import hashlib
import json
from math import exp, expm1, log, pi
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad_vec

NATIVE=Path(__file__).resolve().parents[3]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
sys.path.insert(0,str(NATIVE))
from native_graph import prices, BASE_LOSS

U,S,H1,T2,SIGMA1,SIGMA2=.6,.2,.35,.5,.7,.6
THETA=np.array([-.25,.35,1.101024520157332,-1.8141398852129078,
                -2.187610405559024,1.7700884294577834])


def evaluate(theta):
    z=np.array([1.,S])
    mu1=theta[:2]@z
    v1,v2=SIGMA1**2,SIGMA2**2
    def integrand(y):
        gaussian=-(y-U-mu1*H1)**2/(2*v1*H1)-.5*log(2*pi*v1*H1)
        if y <= 0 or gaussian < -740:
            return np.zeros(43)
        a,loss=prices(y)
        g=np.array([1.,S,float(a/(1+a)),float(loss/BASE_LOSS)])
        mu2=theta[2:]@g
        event=log(y)-.5*log(2*pi*v2)-1.5*log(T2)-(y+mu2*T2)**2/(2*v2*T2)
        weight=exp(gaussian+event)*(-expm1(-2*U*y/(v1*H1)))
        score=np.r_[z*(y-U-mu1*H1)/v1,-g*(y+mu2*T2)/v2]
        complete=np.zeros((6,6))
        complete[:2,:2]=H1/v1*np.outer(z,z)
        complete[2:,2:]=T2/v2*np.outer(g,g)
        return weight*np.r_[1.,score,(complete-np.outer(score,score)).ravel()]
    out,error=quad_vec(integrand,0,np.inf,epsabs=2e-12,epsrel=2e-11)
    mean=out[1:7]/out[0]
    hessian=out[7:].reshape(6,6)/out[0]+np.outer(mean,mean)
    return -log(out[0]),-mean,hessian,float(error)


if __name__=='__main__':
    value,gradient,hessian,error=evaluate(THETA)
    eigenvalues,vectors=np.linalg.eigh(hessian)
    step=2e-5
    fd=np.column_stack([(evaluate(THETA+d)[1]-evaluate(THETA-d)[1])/(2*step)
                        for d in np.eye(6)*step])
    direction=vectors[:,0]
    half=.05
    endpoints=[evaluate(THETA+sign*half*direction)[0] for sign in (-1,1)]
    gap=value-.5*sum(endpoints)
    ridge=.001
    report=dict(scope='one second-stage event; true latent state is not observed',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                native_source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in (NATIVE/'native_graph.py',NATIVE/'native_contract.py')},
                known=dict(u=U,s=S,h1=H1,second_event_time=T2,sigma1=SIGMA1,sigma2=SIGMA2),
                parameters=THETA.tolist(),nll=value,score=gradient.tolist(),hessian=hessian.tolist(),
                minimum_hessian_eigenvalue=float(eigenvalues[0]),
                fd_hessian_max_abs_error=float(np.max(abs(fd-hessian))),
                fd_minimum_eigenvalue=float(np.linalg.eigvalsh((fd+fd.T)/2)[0]),
                quadrature_error_estimate=error,direction=direction.tolist(),half_step=half,
                endpoint_nll=endpoints,midpoint_convexity_violation=gap,
                ridge=ridge,ridge_minimum_hessian_eigenvalue=float(eigenvalues[0]+ridge),
                ridge_midpoint_convexity_violation=gap-.5*ridge*half*half,
                note='Numerical quadrature and finite differences; not outward-rounded interval proof.')
    assert eigenvalues[0]<-.04 and gap>4e-5 and report['fd_hessian_max_abs_error']<1e-8
    output=Path(__file__).with_name('nonconvexity_results.json')
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('minimum_hessian_eigenvalue','fd_hessian_max_abs_error',
                                           'midpoint_convexity_violation','ridge_midpoint_convexity_violation')}))
