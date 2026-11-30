"""Check towers and an inconsistent family of terminal tilts using a real original-contract chart."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import gammaln
from scipy.stats import gamma
from path_martingale import components,hitlog,logtails,module
from real_counts import point


def integral(f,a,b,**kw):
    return quad(f,a,b,epsabs=3e-11,epsrel=2e-9,limit=200,**kw)[0]


def main():
    read=lambda s:json.load(open(s))
    pp=module('full_contract_martingale_verification',Path('physical_backward.py'));pr=pp.reference(Path('pricing.py'))
    arm=read('true_debt_fitted.json')['arms']['full'];gg=read('gamma_fitted.json')['fits']['bond'];par=gg['starts'][gg['best']]
    theta=np.array(read('sweep_fitted.json')['fitted']['heads']['physical']['theta'])
    raw=read('train_counts.json');donor='575905341';idx=32
    p=components({donor:raw[donor]},pp,pr,arm,par,theta)[donor]
    d,m,b,k=(p['d'][idx],p['m'][idx],p['b'][idx],p['k'])
    s=20.;T=80.;C=4.;w=k/b
    def Ft(t):return float(np.exp(logtails(d,m,b,k,t)[1]))
    def surf(t):
        if not t:return 1.
        return np.exp(logtails(d,m,b,k,t)[0])
    def D(t):return 1+(C-1)*Ft(t)
    def mark(t):return C/D(t)**2
    def marginal_hit(t):return np.exp(hitlog(d,m,b,k,t))
    numerical=(integral(lambda u:mark(u)*marginal_hit(u),s,T)+surf(T)/D(T))/surf(s)
    tower=dict(event_survivor_closed=1/D(s),event_survivor_two_step=numerical)
    assert abs(numerical-1/D(s))<5e-9
    y0,y1=.35*d,1.4*d
    short=1/D(s);old=[]
    for y in (y0,y1):
        h=np.exp(point(np.sqrt(w)*y,np.sqrt(w)*m,T-s)[1]);old.append((1+(C-1)*h)/D(T))
    assert abs(old[0]-old[1])>.02
    F_inf=(b/(b+2*m*d))**k if m>0 else 1.;a_inf=1/(1+(C-1)*F_inf)
    def rawdensity(y,W,u):return np.exp(.5*np.log(W)+np.log(y)-.5*np.log(2*np.pi)-1.5*np.log(u)-W*(y+m*u)**2/(2*u))
    def full_h(clock,y,W):
        atom=1-np.exp(-2*m*y*W) if m>0 else 0.
        # The integration uses log delay, so the maximum missing finite-hit
        # probability is independently bounded by exact fixed-W hitting tails.
        lo=-13.;hi=17.
        mass=integral(lambda l:mark(clock+np.exp(l))*rawdensity(y,W,np.exp(l))*np.exp(l),lo,hi)
        bound=(np.exp(point(np.sqrt(W)*y,np.sqrt(W)*m,np.exp(lo))[1])+
               max(0.,1-atom-np.exp(point(np.sqrt(W)*y,np.sqrt(W)*m,np.exp(hi))[1])))*max(C,1/C)
        return mass+atom*a_inf,bound
    strata=[dict(W=float(W),initial_weight=float(full_h(0.,d,W)[0]),lower_upper_missed_bound=float(full_h(0.,d,W)[1]),
                survivor_state_h=float(full_h(s,y0,W)[0])) for W in (w*.25,w,w*4.)]
    # The correctly state-conditioned h differs between precision strata. If W
    # were revealed at time zero, the marginal odds lift changes its distribution.
    assert max(v['initial_weight'] for v in strata)-min(v['initial_weight'] for v in strata)>.1
    # Integrate the actual original stopped diffusion likelihood ratio separately
    # on the hit boundary and the surviving endpoint using the killed heat kernel.
    delta=read('martingale_fitted.json')['fitted']['delta'];tests=[]
    for W in (.25*w,w,4*w):
        root=np.sqrt(W);z=root*d;mu=root*m;shift=root*delta
        def g(t):return rawdensity(d,W,t)*np.exp(-W*delta*d-W*(m*delta+delta*delta/2)*t)
        hit=integral(g,0,T)
        def killed(y):
            # Combine exponential tilt and Gaussian analytically for numerical stability.
            return np.exp(-.5*(y-z-(mu+shift)*T)**2/T)/np.sqrt(2*np.pi*T)*(-np.expm1(-2*z*y/T))
        alive=integral(killed,0,max(400.,z+(mu+shift)*T+18*np.sqrt(T)))
        shifted=np.exp(point(z,mu+shift,T)[1]);tests.append(dict(W=W,hit=hit,closed_new_hit=shifted,total=hit+alive))
    assert max(abs(z['total']-1) for z in tests)<1e-8
    assert max(abs(z['hit']-z['closed_new_hit']) for z in tests)<1e-9
    # Cumulative raw odds applied conditional on W is a separate, prior-preserving
    # operation. Direct expectation over Gamma precision compares its marginal.
    def per(logw):
        W=np.exp(logw);f=np.exp(point(np.sqrt(W)*d,np.sqrt(W)*m,T)[1])
        pr=np.exp(k*np.log(b)-gammaln(k)+k*logw-b*W)
        return pr*C*f/(1+(C-1)*f)
    conditional_odds=integral(per,-18,6)
    raw=dict(d=d,m=m,b=b,k=k,doc_donor=donor,row=idx,C=C,t0=s,T=T,mixture_F80=Ft(T),F_infty=F_inf)
    out=dict(physical=raw,event_filtration_tower=tower,incompatible_terminal_family=dict(new_short_survivor=short,long_conditioned_on_two_states=old),
        marginal_lift_initial_W_density_ratio=strata,stopped_girsanov=tests,
        separately_tilting_each_W=dict(preserve_prior_probability=conditional_odds,population_odds_probability=C*Ft(T)/D(T)))
    Path('martingale_check.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':main()
