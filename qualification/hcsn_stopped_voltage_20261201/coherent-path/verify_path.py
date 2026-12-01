"""Independent log-likelihood convexity/certified endpoint and semigroup quadratures."""
import json,math
import numpy as np
from scipy.integrate import quad
from scipy.special import logsumexp
from model import raw,sha,save,HERE,ROOT,sources,filtered,coordinates,clock,survival,log_kernel
from firing_clocks import map_states
from rolling_scores import log_odds
def verify():
    w,mid,p=raw('train');out={};heads=json.loads((ROOT/'fractional-telemetry/results.json').read_bytes())
    for g,J,T,P,au in sources(w,mid):
        _,inv,n=np.unique(w.donor,return_inverse=True,return_counts=True);wg=1/(len(n)*n[inv]);ratio=J[1].sum(1)-J[0].sum(1)
        derivative=1-float(np.exp(logsumexp(np.log(wg)+ratio)))
        assert derivative>0
        # An unfitted interior prior, used solely to check Bayes propagation numerically.
        diagnostic=filtered(J,T,P,w,.5)
        assert abs(diagnostic['posterior_after_survival']['5']['max']-.5)<1e-6 and abs(diagnostic['posterior_after_survival']['5']['min']-.5)<1e-6
        ix=np.flatnonzero(w.t>15);ix=ix[np.linspace(0,len(ix)-1,11).astype(int)]
        b,e=[np.array(heads[g]['fits'][k]['parameters']) for k in ('0.0','1.0')]
        trans,jac=coordinates(g);a=b[0]*trans(w.x[ix]);ae=e[0]*trans(w.x[ix]);mb=w.design[ix]@b[1:];me=w.design[ix]@e[1:];errs=[];cdf=[]
        for zero in (False,True):
            start=np.ones_like(a) if zero else a;mu=np.zeros_like(mb) if zero else mb
            tm=[];z=[]
            for k,t in enumerate((5.,10.,15.)):
                ti=clock(a,mb,t) if zero else np.full_like(a,t);tm.append(ti)
                observed=e[0]*trans(mid[ix,k]);states=map_states(start,mu,ti,ae,me,t,observed);z.append(states)
                cdf.append(float(max(abs(log_odds(start,mu,ti,states)-log_odds(ae,me,t,observed)))))
            for j in range(len(ix)):
                x=z[0][j];y=z[2][j];dr=mu[j];h=tm[1][j]-tm[0][j];k=tm[2][j]-tm[1][j]
                center=(k*x+h*y)/(h+k);sd=np.sqrt(h*k/(h+k))
                norm=float(log_kernel(x,dr,h+k,y))
                def fun(v):return math.exp(float(log_kernel(x,dr,h,v)+log_kernel(v,dr,k,y)-norm))
                ll=max(0.,center-15*sd);hh=center+15*sd
                integ=quad(fun,ll,hh,points=[center],epsabs=1e-11,epsrel=1e-11)[0]
                errs.append(abs(integ-1))
        assert max(cdf)<2e-6 and max(errs)<2e-6
        out[g]=dict(one_sided_NLL_derivative_at_zero=derivative,max_log_path_B_over_A=float(ratio.max()),min_log_path_B_over_A=float(ratio.min()),diagnostic_half_prior_posterior=diagnostic['posterior_after_survival'],diagnostic_filtering_identity_max=diagnostic['max_filtering_log_identity_error'],semigroup_relative_error_max=max(errs),semigroup_integrals=len(errs),quantile_log_odds_error_max=max(cdf))
    save(HERE/'validation.json',out);print(out)
if __name__=='__main__':verify()
