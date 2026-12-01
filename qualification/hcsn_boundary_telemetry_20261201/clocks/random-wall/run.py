"""Validate analytic calibration and the sampling error of a one-bit correlation estimator."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
from scipy.stats import beta
from random_wall import derivative_zero,grid_bias,independence,probability

def path_check(rho,npaths=40000):
    L=1.5
    root=np.sqrt(1-rho**2)
    rng=np.random.default_rng(45067+int(rho*10))
    levels=[64,256,1024]
    save={k:[] for k in levels}
    for start in range(0,npaths,250):
        m=min(250,npaths-start)
        z1=rng.normal(size=(m,1024));z2=rng.normal(size=(m,1024))
        x=np.cumsum(z1*np.sqrt(1/1024),axis=1)
        y=np.cumsum((rho*z1+root*z2)*np.sqrt(1/1024),axis=1)
        wall=rng.uniform(0,L,size=(m,2))
        for n in levels:
            skip=1024//n
            a=np.maximum(0,x[:,skip-1::skip].max(1))
            b=np.maximum(0,y[:,skip-1::skip].max(1))
            survival=(a<wall[:,0])&(b<wall[:,1])
            integrated=np.maximum(0,1-a/L)*np.maximum(0,1-b/L)
            save[n].append(np.stack([survival,integrated],axis=1))
    p=probability(rho,nodes=64)
    result={}
    for n,seq in save.items():
        data=np.concatenate(seq)
        estimate=data.mean(0);se=data.std(0,ddof=1)/np.sqrt(len(data))
        maxbias=grid_bias(n,L)
        assert min(estimate-p+4.5*se)>=0 and max(estimate-p-4.5*se)<=maxbias
        result[n]=dict(paths=len(data),recorded_bit_mean=estimate[0],integrated_mean=estimate[1],
            standard_errors=se.tolist(),positive_grid_bias_bound=maxbias)
    return result

def main():
    true=[-.6,0.,.6];rhos=np.array([-1.,*np.arange(-.95,.951,.025),1.])
    tab=np.array([probability(float(r),nodes=48,terms=55) for r in rhos])
    inv=PchipInterpolator(tab,rhos)
    assert np.all(np.diff(tab)>0)
    bounds=[min(tab),max(tab)]
    invert=lambda q:inv(np.clip(q,*bounds))
    chk=np.r_[[-.94,-.88],np.linspace(-.8,.8,11),[.88,.94]]
    errors=[[float(r),float(abs(invert(probability(r,nodes=72,terms=80))-r))] for r in chk]
    weak_sample=[]
    for n in [512,4096,32768]:
        rng=np.random.default_rng(54021+n)
        for r in true:
            p=probability(r,nodes=64)
            k=rng.binomial(n,p,size=1500)
            hat=invert(k/n)
            lo=beta.ppf(.025,np.maximum(k,1),n-k+1);lo[k==0]=0
            hi=beta.ppf(.975,k+1,np.maximum(n-k,1));hi[k==n]=1
            cl,ch=invert(lo),invert(hi)
            # For coverage test invert the *true* binomial limits before numerical interpolation.
            coverage=np.mean((lo<=p)&(p<=hi))
            deriv=(probability(r+1e-4,nodes=64)-probability(r-1e-4,nodes=64))/.0002
            weak_sample.append(dict(n=n,true_correlation=r,bit_probability=p,calibration_derivative=deriv,
                sampling_sd_asymptotic=np.sqrt(p*(1-p)/n)/deriv,median_abs_error=np.median(abs(hat-r)),
                rmse=np.sqrt(np.mean((hat-r)**2)),saturated=int(np.sum((k/n<bounds[0])|(k/n>bounds[1]))),
                exact_binomial_coverage=coverage,median_mapped_interval_width=np.median(ch-cl)))
    q0=independence()
    compensation=brentq(lambda L:probability(.5,L,nodes=64)-q0,.5,2.)
    derivative=derivative_zero()
    fd=(probability(.0001,nodes=64)-probability(-.0001,nodes=64))/.0002
    convergence=[]
    for r in [-1.,-.95,-.6,0.,.6,.95,1.]:
        a=probability(r,nodes=32,terms=32);b=probability(r,nodes=80,terms=100)
        convergence.append([r,a,b,abs(a-b)])
    assert abs(q0-probability(0,nodes=64))<1e-12 and abs(fd-derivative)<3e-8
    return dict(protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        calibration={'rho':rhos.tolist(),'probabilities':tab.tolist(),'test_inverted_error':errors},
        independence_probability=q0,independent_analytic_derivative=derivative,wedge_fd_at_zero=fd,
        numerical_convergence=convergence,synthetic_bit_panels=weak_sample,
        nonidentifiable_if_marginal_unknown=dict(reference_rho=0,L=1.5,target_p=q0,alternate_rho=.5,
            alternate_standardized_wall_width=compensation,alternate_standard_deviation=1.5/compensation),
        diffusion_path_validation={str(r):path_check(r) for r in true})

if __name__=='__main__':print(json.dumps(main(),indent=2,allow_nan=False))
