"""Polynomial identity, arbitrary precision derivative checks and dynamic controls."""
from fractions import Fraction as F
from math import factorial
from hashlib import sha256
from pathlib import Path
import json,time,sys,traceback
import mpmath as mp
import numpy as np
from scipy.optimize import brentq
from .model import Problem,schedule
from .policy import solve
here=Path(__file__).resolve().parent


def fixed():
    rows=[]
    for D,mu,alpha in [(F(1,32),F(-1,64),F(3,2)),(F(1,3),F(1,5),F(7,4)),(F(1,8),F(0),F(2))]:
        r=D*alpha**2-mu*alpha
        for m in range(1,13):
            p=[F(1,factorial(j)) for j in range(m+1)]+[F(0),F(0)]
            # Differentiate exp(-z) times a polynomial by replacing
            # the coefficient p_j by (j+1)p_{j+1} - p_j.
            d=[(j+1)*p[j+1]-p[j] for j in range(m+2)]
            dd=[(j+1)*d[j+1]-d[j] for j in range(m+1)]
            h=[r*p[j]-D*alpha**2*dd[j]-mu*alpha*d[j] for j in range(m+1)]
            goal=[r*p[j] for j in range(m)]+[F(0)]
            goal[m-1]+=D*alpha**2*p[m-1]
            z=mp.mpf('-.1')
            loss=mp.exp(-z)*sum(mp.mpf(str(q))*z**j for j,q in enumerate(h))
            slack=loss-mp.mpf(str(r))
            slope=mp.diff(lambda x:mp.gammainc(m+1,x,mp.inf)/factorial(m),mp.mpf('.83'))
            test=-mp.exp(mp.mpf('-.83'))*mp.mpf('.83')**m/factorial(m)
            ok=h==goal and d[:m]==[F(0)]*m and d[m]==-p[m] and bool(slack>0)==bool(m%2)
            rows.append(dict(m=m,D=str(D),mu=str(mu),alpha=str(alpha),stop_slack=float(slack),
                      exact_polynomial=bool(h==goal),slope_error=float(abs(slope-test)),
                      passed=bool(ok and abs(slope-test)<mp.mpf('1e-45'))))
    return rows


def dynamic(m):
    D,r,c,L,a,lam=map(mp.mpf,[m.D,m.r,m.c,m.L,m.a,m.lam])
    k=mp.sqrt(r/D)
    order=m.order
    def original(w,y):
        return (y-c+mp.sinh(k*((L+w)/2-y))/(k*mp.cosh(.5*k*(L-w))))/r
    def equity(w,y):
        return (original(w,y)-original(w,w))/(original(w,a)-original(w,w))
    def moment(j,t):
        return mp.gammainc(j+1,0,lam*t)/lam**(j+1)
    def risk(w,y):
        def V(t):return (L-w)*moment(order,t-w)-moment(order+1,t-w)
        return 1-mp.mpf(m.eps)*V(y)/V(a)
    errors=np.zeros((2,4))
    reflect=0.
    stop=1.e6
    gaps=np.zeros(2)
    max_gain=np.zeros(2)
    worst_slope=0.
    minimum=1.
    for idx,b in enumerate(np.linspace(m.lower,m.upper,7)):
        v=[-m.speed,m.speed,0.][idx%3]
        grid=np.linspace(b-2.,b,120)
        stop_loss=m.evaluate(b,grid,v)[3]
        stop=min(stop,float((stop_loss[:,1]-m.r).min()),float((-stop_loss[:,0]).min()))
        for u in [.001,.01,.07,.15,.30,.50,.78,.94,1.]:
            x=b+u*(m.L-b)
            w,y=map(mp.mpf,[b,x])
            actual=m.evaluate(b,x,v)
            for i,f in enumerate([equity,risk]):
                val=f(w,y)
                dx=mp.diff(lambda t:f(w,t),y)
                dw=mp.diff(lambda t:f(t,y),w)
                dxx=mp.diff(lambda t:f(w,t),y,2)
                run=r*val-v*dw-D*dxx
                for j,expr in enumerate([val,dx,dw,run]):
                    errors[i,j]=max(errors[i,j],abs(actual[j][i]-float(expr)))
            worst_slope=max(worst_slope,-actual[1][0],actual[1][1])
            minimum=min(minimum,actual[3][1])
            max_gain=np.maximum(max_gain,np.abs(actual[1]))
        reflect=max(reflect,float(abs(m.evaluate(b,m.L,v)[1]).max()))
        reset=m.evaluate(b,m.a,v)[0]
        bound=m.evaluate(b,b,v)
        gaps=np.maximum(gaps,abs(bound[0]-m.jump-m.eta*reset))
        gaps=np.maximum(gaps,abs(reset-m.reset))
        gaps=np.maximum(gaps,abs(bound[1]))
    # Right-side asymptotic coefficients at the moving contact.
    b=-.05
    N=m.primitive(b,m.a)[0]
    lead=m.eps*(m.L-b)/(N*(order+1))
    ratio=[]
    for z in [1e-2,1e-4,1e-6]:
        u=mp.mpf(z)
        ratio.append(float((1-risk(mp.mpf(b),mp.mpf(b)+u))/(u**(order+1)*lead)))
    return dict(order=order,lam=m.lam,bounds=m.bounds,costs=m.costs.tolist(),reset=m.reset.tolist(),
        precision=mp.mp.dps,max_errors=errors.tolist(),reflection=reflect,matching=gaps.tolist(),
        stop_slack=stop,min_observed_loss=minimum,max_space_slope=max_gain.tolist(),
        order_ratio=ratio,passed=bool(max(errors.max(),reflect,gaps.max(),worst_slope)<2e-9
        and min(stop,minimum)>-2e-9 and m.costs.min()>0 and min(m.bounds['stop_margin'],
        m.bounds['min_P'],m.bounds['min_running'])>0 and abs(ratio[-1]-1)<1.e-4))


def limitations(m):
    k=m.k
    b0,v=schedule(0.)
    sensitivity=.5/(m.r*np.cosh(.5*k*(m.L-b0))**2)
    residual=v*sensitivity*np.cosh(k*(m.L-.20))
    # Both profiles start at -.05 with zero velocity.
    second=b0+.05*(1-np.cos(np.pi*m.d))
    K1=m.eta*m.original(b0,m.a)-m.original(b0,b0)
    K2=m.eta*m.original(second,m.a)-m.original(b0,b0)
    missing=-k*k*(m.L-b0)*np.exp(-k*(m.L-b0))
    q=.984
    B=q*q*(3-2*q)
    p=640
    small=.06
    large=.12
    decay=6*m.D*small*p/(large-small)
    risk=1-small*B**p
    descent=small*p*B**(p-1)*6*q*(1-q)
    speed=2.
    faster=(speed+np.sqrt(speed**2+4*m.D*m.r))/(2*m.D)
    half=brentq(lambda z:(1+z)*np.exp(-z)-.5,0,10)/faster
    return dict(frozen_PDE_error=residual,naive_neumann_error=missing,
         old_fees=[K1,K2],fee_difference=K2-K1,
         slope_example=dict(Z=1.,q=q,n=p,decay=decay,P=risk,descent=descent,
             stationary_bound=k*risk,reflected_bound=k*np.tanh(k*(1-q))*risk,
             loss_lower=m.r*(1-large)-6*m.D*large),
         half_line=dict(recession=speed,rate=faster,half=half,static_lower=np.log(2)/k,
                        speed_lower=np.log(2)/faster),
         passed=bool(abs(residual)>.01 and abs(K2-K1)>1.e-4 and abs(missing)>.01
            and descent>k*risk and m.r*(1-large)>6*m.D*large and half<np.log(2)/k))


def controls(m):
    b,v=schedule(0.)
    expected=m.evaluate(b,.20,v)[0]
    trials=[]
    for n in (32,64,128):
        base=solve(m,n)
        early=solve(m,n,shift=.22)
        late=solve(m,n,shift=-.22)
        frozen=solve(m,n,skip_velocity=True)
        for case in [base,early,late,frozen]:
            case['gap_at_point']=((expected-np.array(case['initial']))*[1.,-1.]).tolist()
        trials.append(dict(grid=n,policy=base,early=early,late=late,wrong_cost=frozen))
    end=trials[-1]
    error=max(end['policy']['max_error'])
    ratio=error/max(trials[0]['policy']['max_error'])
    return dict(point=.2,reference=expected.tolist(),policies=trials,error_ratio=ratio,
              passed=bool(error<3e-4 and ratio<.4))


def run():
    pin=here/'MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
    mp.mp.dps=50
    a=fixed()
    b=[dynamic(Problem(order=j,lam=w)) for j,w in [(1,4.),(3,4.),(5,5.)]]
    c=limitations(Problem())
    d=controls(Problem())
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(),halfline=a,reflected=b,
              failures_of_extension=c,controls=d,passed=bool(all(x['passed'] for x in [*a,*b,c,d])))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

