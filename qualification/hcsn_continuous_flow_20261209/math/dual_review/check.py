"""Independent quadrature and high-precision tests of two stationary impulse values."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
from math import sqrt,exp,expm1,log,pi
import sys,hashlib,json
import numpy as np,mpmath as mp
from scipy.integrate import quad
from scipy.special import log_ndtr,exprel
from scipy.optimize import brentq
from hx_exact_reference import Parameters
from hx_cost_boundary.oracle import CostOracle
here=Path(__file__).resolve().parent
base=here.parent
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
read=lambda path:json.loads(path.read_bytes())
mu=-1/64
sigma=.25
D=sigma**2/2
alpha=1.5
eta=2.
tau=.1
a=.2
r=3/32
s=exp(-r*tau)
delta=5/64
cfg=read(base/'hx_cost_boundary/cases.json')['base_parameters']
face=cfg['principal']
coupon=cfg['coupon']
tax=cfg['tax']
recovery=.1
q=r+.01
expense=(1-tax)*coupon+face
def rate(l):return D*l*l-mu*l
def rho(l,A):return -expm1(-rate(l)*tau-l*A)
def rhoprime(l,A):return (A+tau*(2*D*l-mu))*exp(-rate(l)*tau-l*A)
def scale(beta):return r+D*alpha*beta
def E(l,d):return exp(-l*max(d,0.))
def P(d,beta):
    if d<=0:return 1.
    m=min(alpha,beta)
    return float(exp(-m*d)*(1.+m*d*exprel(-abs(alpha-beta)*d)))
def derivative(d,beta):
    if d<=0:return 0.
    return float(-alpha*beta*d*exp(-min(alpha,beta)*d)*exprel(-abs(alpha-beta)*d))

def integrate(f,l,u):
    return quad(f,l,u,epsabs=2.e-13,epsrel=3.e-13,limit=220)[0]
def hit(y,k):
    root=sqrt(mu*mu+2*sigma*sigma*k)
    return exp(-(root+mu)*y/sigma**2+log_ndtr((root-y)/sigma))+exp((root-mu)*y/sigma**2+log_ndtr((-root-y)/sigma))
def debt(y,b):
    if y<=0:return recovery*b
    return coupon/q+(face-coupon/q)*exp(-q)*(1-hit(y,0))+(recovery*b-coupon/q)*hit(y,q)
def cash(y,b):return delta*b*exp(y)+debt(y,b)-expense
def moment(c,b):
    # Source integrated independently, exponential dividend handled exactly.
    dividend=delta*b*exp(c)/(eta-1)
    split=max(0.,-c)
    bounded=lambda z:exp(-eta*z)*(debt(c+z,b)-expense)
    return (dividend+integrate(bounded,0,split)+integrate(bounded,split,42.))/D
def resolvent(c,x,f):
    d=x-c
    if d<=0:return 0.
    def integrand(z):
        k=exp(-alpha*(d-z))*(-expm1(-(alpha+eta)*z)) if z<d else exp(-eta*(z-d))*(-expm1(-(alpha+eta)*d))
        return k*f(c+z)/(D*(alpha+eta))
    points=sorted({0.,d,max(0.,-c),max(d,1.)+65.})
    return sum(integrate(integrand,u,v) for u,v in zip(points,points[1:]))
def policy(threshold,x,f,k):
    b=(s*resolvent(threshold,a,f)+k)/rho(alpha,a-threshold)
    return resolvent(threshold,x,f)+E(alpha,x-threshold)*b

def oracle():
    mp.mp.dps=80
    params=Parameters(r=r,delta=delta,sigma=sigma,recovery=recovery,coupon=coupon,
                      tax=tax,principal=face,maturity=1.,liquidity=.01)
    return CostOracle(params,reset_gap=a,delay=tau,span=.02)
def Acheck(b):
    old=oracle()
    f=lambda x:cash(x,b)
    rec=[]
    for c in [-.016,-.010,-.004,0.,.016]:
        B=moment(c,b)/alpha
        Q=(r*B-f(c))/D
        K=s*resolvent(c,a,f)-rho(alpha,a-c)*B
        orig=float(old.cost(mp.mpf(c),'stationary'))
        def cost(y):return s*resolvent(y,a,f)-rho(alpha,a-y)*moment(y,b)/alpha
        dK=-rho(alpha,a-c)*Q/alpha
        u=1.e-6
        diff=(cost(c+u)-cost(c-u))/(2*u)
        original=diff
        if c==0.:
            # K is C1 here. Debt extension at zero can introduce a second-derivative jump.
            diff=2*(cost(c+u/2)-cost(c-u/2))/u-original
        val=lambda x:policy(c,x,f,-K)
        points=[c-.01,c,c+.001,.08,a,.8]
        error=max(abs(val(x)-float(old.value(mp.mpf(c),mp.mpf(x)))) for x in points)
        margins=[val(x)-B for x in points[2:]]
        losses=[val(a)-policy(c+u,a,f,-K) for u in [-.08,-.02,-.005,-.001,.001,.005,.02,.08]]
        assert abs(K-orig)<2.e-10 and error<1.e-9 and min(losses)>0 and min(margins)>0
        assert abs(diff-dK)<1.e-5 and Q>b*(1+alpha)*exp(c)
        rec.append(dict(c=c,capital_cost=K,stop_value=B,oracle_cost_error=abs(K-orig),
                   oracle_value_error=error,derivative=dK,derivative_diff=abs(diff-dK),unextrapolated_error=abs(original-dK),
                   second_jump=Q,min_competitor_loss=min(losses),min_active_obstacle=min(margins),
                   max_stop_residual=f(c)-r*B))
    return dict(boundary=b,oracle_difference=abs(b-float(old.b)),moment=moment(0,b),recovery=recovery*b,
                recovery_margin=min(face,coupon/q)-recovery*b,cash_at_zero=f(0),cases=rec)

def Bcheck(beta,c):
    # Fixed running loss, even while varying the candidate threshold.
    H=scale(beta)*exp(beta*c)
    loss=lambda x:H*exp(-beta*x)
    stop=lambda y:loss(y)/scale(beta)
    key=lambda y:stop(y)*(1.-s*P(a-y,beta))
    K=key(c)
    hit=E(alpha,a-c)
    assert K>0 and stop(c)>0
    points=[c-.1,c,c+.0001,c+.01,.08,a,.8,2.]
    expected=np.array([P(x-c,beta) for x in points])
    direct=np.array([policy(c,x,loss,K) for x in points])
    err=float(np.max(abs(expected-direct)))
    assert err<1e-10
    actual=lambda y:policy(y,a,loss,K)
    offsets=[-.08,-.02,-.005,-.001,.001,.005,.02,.08]
    increases=[actual(c+u)-actual(c) for u in offsets]
    h=1.e-6
    slope=(key(c+h)-key(c-h))/(2*h)
    dk=-beta*rho(alpha,a-c)
    envelope=lambda y,x:stop(y)*P(x-y,beta)
    deltaK=1.e-6
    inverse=lambda k:brentq(lambda y:key(y)-k,c-.02,c+.02,xtol=1e-15)
    lo,hi=inverse(K-deltaK),inverse(K+deltaK)
    def dvalue(x):return (envelope(hi,x)-envelope(lo,x))/(2*deltaK)
    cost_error=max(abs(dvalue(x)-E(alpha,x-c)/rho(alpha,a-c)) for x in points if x!=c)
    mismatch=K*1.1
    true_c=brentq(lambda y:key(y)-mismatch,c-.5,c,xtol=1.e-15)
    excess=policy(c,a,loss,mismatch)-policy(true_c,a,loss,mismatch)
    first_active=(-3*P(0,beta)+4*P(1.e-5,beta)-P(2.e-5,beta))/(2e-5)
    second_active=(derivative(1.e-7,beta)-derivative(0.,beta))/1.e-7
    assert min(increases)>0 and excess>0 and cost_error<1e-6 and abs(slope-dk)<1e-6
    return dict(c=c,beta=beta,H=H,event_cost=K,source_stop_margin=loss(c)-r,
           active_gap_min=float(np.min(1.-expected[2:])),green_error=err,
           competitor_min_increase=min(increases),cost_slope=dk,cost_slope_diff=abs(slope-dk),
           cost_envelope_error=cost_error,contact_slope_stencil=first_active,
           second_right_stencil=second_active,second_right_expected=-alpha*beta,
           mismatched_cost=mismatch,actual_new_threshold=true_c,excess_at_old_threshold=excess,
           zero_loss_stop_residual=-r)


def kernel(beta,t,A):
    f=lambda l:rho(l,A)*exp(-rate(l)*t)
    if beta!=alpha:return (beta*f(alpha)-alpha*f(beta))/(beta-alpha)
    return exp(-r*t)*(rho(alpha,A)*(1+alpha*(2*D*alpha-mu)*t)-alpha*rhoprime(alpha,A))
def events(beta,c,x):
    A=a-c
    d=max(0.,x-c)
    if beta==alpha:
        tail=max(0.,(rho(alpha,A)-alpha*rhoprime(alpha,A)))
        slope=alpha*rho(alpha,A)*(2*D*alpha-mu)
    else:
        tail=beta*rho(alpha,A)/(beta-alpha)
        slope=0.
    terms=[]
    for j in range(160):
        z=d+j*A
        if z==0:
            terms.append(kernel(beta,0.,A))
            continue
        def weighted(y):
            t=exp(y)
            return z*exp(-(z+mu*t)**2/(2*sigma**2*t))/(sigma*sqrt(2*pi*t))*kernel(beta,t+j*tau,A)
        knots=[-37.,-8.,-3.,0.,3.,6.,10.]
        terms.append(sum(integrate(weighted,l,u) for l,u in zip(knots,knots[1:])))
    y=P(x-c,beta)
    # Tail bound by e^(-r*T) and T e^(-r*T) first-passage transforms.
    n=160
    ratio=exp(-r*tau-alpha*A)
    rprime=2*D*alpha-mu
    pref=exp(-alpha*d)*ratio**n/(1-ratio)
    upper=pref*(tail+slope*(d/rprime+(n+ratio/(1-ratio))*(tau+A/rprime)))
    err=abs(sum(terms)-y)
    assert err<1e-10 and min(terms)>=0
    return dict(beta=beta,x=x,c=c,atom=terms[0] if d==0 else 0.,
           value=y,integral=sum(terms),absolute_error=err,truncated_tail_bound=upper,
           min_generation=min(terms),first_weight=kernel(beta,0,A))
def stable_check():
    near=[]
    for beta in [alpha-1e-8,alpha-1e-12,alpha,np.nextafter(alpha,np.inf).item(),alpha+1e-9,6.]:
        hi=mp.mpf(beta)
        lo=mp.mpf(alpha)
        for d in [1.e-12,.09,6.]:
            ref=lambda q:((1+lo*q)*mp.exp(-lo*q) if lo==hi else
                  (hi*mp.exp(-lo*q)-lo*mp.exp(-hi*q))/(hi-lo))
            value=ref(mp.mpf(d))
            grad=mp.diff(ref,mp.mpf(d))
            naive=None if beta==alpha else (beta*exp(-alpha*d)-alpha*exp(-beta*d))/(beta-alpha)
            near.append(dict(beta=beta,d=d,true=float(value),stable_error=float(abs(P(d,beta)-value)),
                gradient_error=float(abs(derivative(d,beta)-grad)),
                naive=naive,naive_error=None if naive is None else float(abs(naive-value))))
    assert max(row['stable_error'] for row in near)<1e-14
    return near
def count_sensitivity(beta=6.,c=-.01,x=.08):
    A=a-c
    def count(l,g):return E(l,x-g)/rho(l,a-g)
    def mix(y,g):
        return (beta*rho(alpha,a-y)*count(alpha,g)-alpha*rho(beta,a-y)*count(beta,g))/(beta-alpha)
    u=1e-6
    truth=-derivative(x-c,beta)
    correct=(mix(c+u,c+u)-mix(c-u,c-u))/(2*u)
    frozen=(mix(c,c+u)-mix(c,c-u))/(2*u)
    assert abs(truth-correct)<1.e-8 and abs(frozen-truth)>.1
    return dict(c=c,x=x,beta=beta,true=truth,all_paths=correct,frozen_coefficients=frozen)
def contraction(b):
    span=3.073292719238651
    se=3/(span*7.105173036860523)
    min_rho=rho(alpha,.204)
    minQ=(1+alpha)*b*exp(-.016)
    lower=minQ*min_rho/alpha
    A=se/min_rho
    B=1.25*alpha/lower
    q=span/4*.4375*(A+B)
    return dict(rho_lower=min_rho,Q_lower=minQ,abs_cost_slope_lower=lower,scaled_A_slope=A,
                scaled_P_slope=B,feedback_bound=q,denominator_lower=1.-q)
def review():
    src=read(here/'SOURCE_MANIFEST.json')
    for f,h in src['files'].items():assert sha(base/f)==h
    assert rate(alpha)==r
    b=-moment(0.,0.)/(moment(0.,1.)-moment(0.,0.))
    result=dict(manifest=sha(here/'SOURCE_MANIFEST.json'),A=Acheck(b),B=[],weights=[],events=[],
                stable=stable_check(),sensitivity=count_sensitivity(),contraction=contraction(b))
    for beta in [.75,1.5,6.,24.]:
        for c in [-.016,-.010,-.004]:
            result['B'].append(Bcheck(beta,c))
    for beta in [1.5,6.]:
        for x in [-.03,-.01,.08]:
            result['events'].append(events(beta,-.01,x))
        for gap in [.001,.04,.20,.21]:
            result['weights'].append(dict(beta=beta,reset_gap=gap,minimal_gap_condition=
                      (gap-mu*tau)**2>=sigma**2*tau,zero_time_weight=kernel(beta,0,gap),
                      late_weight=kernel(beta,10,gap)))
    assert any(y['zero_time_weight']<0 for y in result['weights'])
    return result
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'RESULT.json'
    r=review()
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(r['contraction'],r['sensitivity'])

