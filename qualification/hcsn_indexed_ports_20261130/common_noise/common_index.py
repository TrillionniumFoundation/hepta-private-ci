"""Common-boundary firing uncertainty, ordinary diffusion measure, physical time horizon."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr, log_ndtr, roots_hermitenorm


def hitting(x, drift, a, time):
    s = a*np.sqrt(time)
    return ndtr((-x-drift*time)/s) + np.exp(-2*drift*x/a**2+log_ndtr((drift*time-x)/s))


def analyze(rho, x=.25, time=1., n=256, sigma=.23, nu=.20):
    drift = .08-.02-.015 + (nu**2-sigma**2)/2
    common = rho*sigma-nu
    own = sigma*np.sqrt(1-rho**2)
    a = np.hypot(common,own)
    s = own*np.sqrt(time)
    k = 2*x/(a*a*time)
    def endpoint(z):
        m = x+drift*time+common*np.sqrt(time)*z
        # Conditional Gaussian end margin. Underlying relative bridge retains total variance a².
        return ndtr(-m/s)+np.exp(-k*m+.5*(k*s)**2+log_ndtr((m-k*s*s)/s))
    rate = hitting(x,drift,a,time)
    def normal(g):
        return quad(lambda z: np.exp(-.5*z*z)/np.sqrt(2*np.pi)*g(z),-12.,12.,
                    epsabs=2e-13,epsrel=2e-13,limit=250)[0]
    mean=normal(endpoint)
    tail_projection=normal(lambda z:(endpoint(z)-rate)**2)
    z,w=roots_hermitenorm(256)
    replicated=float(w@(endpoint(z)-rate)**2/np.sqrt(2*np.pi))
    # A Cameron--Martin drift score, projected onto the first Hermite polynomial.
    d_rate = -2*x/a**2*np.exp(-2*drift*x/a**2+log_ndtr((drift*time-x)/(a*np.sqrt(time))))
    score=common/np.sqrt(time)*d_rate
    first=score**2
    fd=(hitting(x,drift+1.e-6,a,time)-hitting(x,drift-1.e-6,a,time))/2.e-6
    assert abs(d_rate-fd)<1.e-8
    assert abs(mean-rate)<1.e-11 and abs(replicated-tail_projection)<1.e-10
    assert abs(normal(lambda v:v*endpoint(v))-score)<1.e-10
    assert first<=tail_projection+1.e-12<=rate*(1-rate)+1.e-11
    independent = rate*(1-rate)/n
    floor=independent+(1-1/n)*tail_projection
    return dict(rho=rho,asset_vol=sigma,index_vol=nu,horizon=time,
                margin=x,N=n,ordinary_log_drift=drift,common_loading=common,relative_vol=a,
                marginal_rate=rate,finite_rate_derivative=fd,analytic_rate_derivative=d_rate,
                first_hermite_covariance_floor=first,endpoint_covariance_floor=tail_projection,
                endpoint_covariance_quadrature_check=replicated,
                independent_sd=np.sqrt(independent),sd_lower_bound=np.sqrt(floor),
                sd_floor_over_independent=np.sqrt(floor/independent),
                effective_independent_count_upper=rate*(1-rate)/floor,asymptotic_sd_floor=np.sqrt(tail_projection),
                mean_from_endpoint=mean,quadrature_abs_diff=abs(replicated-tail_projection))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('out',type=Path);args=parser.parse_args()
    result=[analyze(rho) for rho in [-.5,.25,.8,.20/.23]]
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for r in result:
        print(r['rho'],r['marginal_rate'],r['sd_lower_bound'],r['independent_sd'],
              r['effective_independent_count_upper'],r['endpoint_covariance_floor'])
