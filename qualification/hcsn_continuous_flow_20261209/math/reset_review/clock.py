"""Audit of the observation clock effect with a fixed optimal stopping policy."""
import os
os.sched_setaffinity(0,{0})
import json,sys,itertools
from pathlib import Path
from hashlib import sha256
from math import e
import numpy as np,mpmath as mp
from scipy.special import expit
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from threadpoolctl import threadpool_info
here=Path(__file__).resolve().parent
base=here.parent
eta=1.5/(np.exp(.5)+.5/e)
logeta=np.log(eta)
root=complex(*map(float,json.loads((base/'clocked_control/ANALYTIC_RESULT.json').read_bytes())['spectral']['root']))
y0=-np.log(np.cosh(.9))

def sha(p):return sha256(p.read_bytes()).hexdigest()
def mx(z):return float(np.max(abs(z)))
def pin():
    path=here/'MANIFEST.json'
    cfg=json.loads(path.read_bytes())
    for p,h in cfg['files'].items():assert sha(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    return sha(path)

def wall(a):return 1-np.arccosh(e*np.cosh(1-a))
def back(b):return 1-np.arccosh(np.cosh(1-b)/e)
def true_values(a):
    beta=-np.log(np.cosh(1-a))-1
    def value(C,t):
        u=C-np.exp(.5*y0)+t*np.real(np.exp(root*y0))
        p=-.5*np.exp(.5*beta)+t*np.real(root*np.exp(root*beta))
        return u+np.exp(beta-y0)*p
    return -value(.25,0.),value(2.,.008)
E0,P0=true_values(.35)
def drive(a,ge=3,gp=3):
    E,P=true_values(a)
    return ge*(E-E0)-gp*(P-P0)
def reset(z,ge=3,gp=3):
    a=np.full_like(z,.35,dtype=np.float64)
    for _ in range(15):a=.2+.3*expit(z+drive(a,ge,gp))
    return a
def inverse_z(a):return np.log((a-.2)/(.5-a))-drive(a)
def hit(a,s):return np.cosh(np.sqrt(s)*(1-a))/np.cosh(np.sqrt(s)*(1-wall(a)))
def count(a,s,x=None):
    h=hit(a,s)
    b=wall(a)
    h0=h if x is None else np.cosh(np.sqrt(s)*(1.-np.maximum(x,b)))/np.cosh(np.sqrt(s)*(1.-b))
    return h0/(1.-eta**s*h)
def fixed_start(a):return np.cosh(.9)/((e-eta)*np.cosh(1-a))
def back_start(n):return 1-np.arccosh(np.cosh(.9)/((e-eta)*n))
def rate(a):return 1./(.5*((1-wall(a))**2-(1-a)**2)-logeta)
def moment(a,offset=0.):
    # Negative secant of N, equal to expected sum of T exp(-T) when offset is zero.
    u=1-a
    v=np.arccosh(e*np.cosh(u))
    h0=1./e
    d=1.-eta*h0
    if not offset:
        return (h0*.5*(v*np.tanh(v)-u*np.tanh(u))-logeta*eta*h0*h0)/d**2
    step=offset/(np.sqrt(1.+offset)+1.)
    def step_logcosh(x):
        y=step*x
        return np.log1p(2.*np.sinh(.5*y)**2+np.tanh(x)*np.sinh(y))
    k=step_logcosh(u)-step_logcosh(v)
    h=h0*np.exp(k)
    return -h0*(np.expm1(k)+h*eta*np.expm1(logeta*offset))/(offset*d*(1.-eta*np.exp(logeta*offset)*h))
def inverse_moment(target,offset=0.):
    l=np.full_like(target,.2)
    r=np.full_like(target,.5)
    for _ in range(53):
        m=.5*(l+r)
        q=moment(m,offset)
        l=np.where(q<target,m,l)
        r=np.where(q>=target,m,r)
    return .5*(l+r)
def sensitivity(a):
    u=1.-a
    v=1.-wall(a)
    return e/(e-eta)**2*np.tanh(u)*(u/np.sinh(2*u)-v/np.sinh(2*v))

def first_hit_ode():
    # Solve h'' = s h from the reflecting endpoint. Normalize at the killing wall.
    worst=0.
    num=0
    worst_derivative=0.
    for a,s in itertools.product([.2,.275,.35,.425,.5],[.25,.999,1.,1.001,4.]):
        b=wall(a)
        def rhs(t,Y):return [Y[1],s*Y[0],Y[3],s*Y[2]+Y[0]]
        sol=solve_ivp(rhs,(1.,b),[1.,0.,0.,0.],dense_output=True,rtol=3.e-13,atol=1.e-14,method='DOP853')
        assert sol.success
        def normalized(x):
            f,_,fp,_=sol.sol(max(x,b))
            g,_,gp,_=sol.sol(b)
            return f/g,(fp*g-f*gp)/g**2
        h,dh=normalized(a)
        r=eta**s*h
        rp=eta**s*(dh+logeta*h)
        for x in [a,.1,b-.02]:
            H,D=normalized(x)
            total=0.;deriv=0.;term=H;dt=D
            for _ in range(256):
                total+=term
                deriv+=dt
                term,dt=term*r,dt*r+term*rp
            worst=max(worst,abs(total-count(a,s,x)))
            if a==x and s==1.:worst_derivative=max(worst_derivative,abs(deriv+moment(a)))
            num+=1
    assert worst<1.e-10 and worst_derivative<1.e-10
    return dict(comparisons=num,max_count=float(worst),max_time_weighted=float(worst_derivative))

def coordinates():
    from reset_channel import experiment as ref
    a=np.linspace(.2,.5,8193)
    z=np.linspace(-22.,2.,8193)
    test=dict(reset_error=0.,drive_error=0.,derivative_error=0.,min_reset_slope=1.,
              max_reset_slope=0.,min_wall_slope=1.,max_wall_slope=0.)
    for ge,gp in ((0.,0.),(3.,0.),(0.,3.),(3.,3.)):
        r=reset(z,ge,gp)
        R,J=ref.fixed(z,ge,gp)
        test['reset_error']=max(test['reset_error'],mx(r-R))
        E,P,_,_=ref.values(a)
        test['drive_error']=max(test['drive_error'],mx(drive(a,ge,gp)-ge*(E-ref.e0)+gp*(P-ref.p0)))
        fd=(reset(z+1.e-5,ge,gp)-reset(z-1.e-5,ge,gp))/(2.e-5)
        test['derivative_error']=max(test['derivative_error'],mx(fd-J))
        test['min_reset_slope']=min(test['min_reset_slope'],float(J.min()))
        test['max_reset_slope']=max(test['max_reset_slope'],float(J.max()))
    t=np.tanh(1.-a)/np.tanh(1.-wall(a))
    test.update(min_wall_slope=float(t.min()),max_wall_slope=float(t.max()),
                max_inverse_wall=mx(back(wall(a))-a),max_inverse_first=mx(back_start(fixed_start(a))-a),
                max_count_1=mx(count(a,1.)-1./(e-eta)),max_first_error=mx(fixed_start(a)-count(a,1.,.1)),
                min_moment_slope=float(sensitivity(a).min()),max_moment_slope=float(sensitivity(a).max()),
                max_back_moment=mx(inverse_moment(moment(a))-a),max_inverse_z=mx(inverse_z(back(wall(reset(z))))-z))
    for s in (.25,4.):
        n=count(a,s)
        h=n/(1.+eta**s*n)
        c=(1.-h**2)/(e*h**2-1.) if s<1 else np.sqrt((1.-h)/(2.*(1.-e**2*h)))
        test[f'max_inverse_{s}']=mx(1.-np.arccosh(c)-a)
    assert test['derivative_error']<1.e-9 and test['reset_error']<1.e-14
    assert test['drive_error']<1.e-14 and test['max_back_moment']<1.e-13
    assert np.all(np.diff(rate(a))>0)
    for s in (.01,.25,.75,.999,1.001,2.,4.,16.):
        assert np.all((1.-s)*np.diff(count(a,s))>0)
        assert np.all(np.diff(count(a,s,.1))>0)
    x=wall(.35)
    peak=count(.35,4.,x)
    q=.5*(peak+max(count(.2,4.,x),count(.5,4.,x)))
    l,r=[brentq(lambda a:count(a,4.,x)-q,lower,upper,xtol=1.e-14)
        for lower,upper in ((.2,.35),(.35,.5))]
    assert abs(count(l,4.,x)-count(r,4.,x))<1.e-12
    test['crossing_collision']=dict(x=float(x),a1=float(l),a2=float(r),N=float(q),peak=float(peak))
    return test

def clocks():
    mp.mp.dps=75
    t=mp.mpf('1.5')/(mp.exp(mp.mpf('.5'))+mp.mpf('.5')/mp.e)
    exact=1/(mp.e-t)
    def value(a,s):
        w=mp.sqrt(s);u=1-a
        return mp.cosh(w*u)/(mp.cosh(w*mp.acosh(mp.e*mp.cosh(u)))-t**s*mp.cosh(w*u))
    grid=[mp.mpf('.2')+j*mp.mpf('.005') for j in range(61)]
    x=np.asarray(list(map(float,grid)))
    out={}
    for exponent in [None,1,3,5,7,9,11,13,15,17]:
        for sign in ([0] if exponent is None else [-1,1]):
            step=0 if not sign else sign*mp.power(10,-exponent)
            eps=float(step)
            counts=[value(a,1+step) for a in grid]
            expect=np.array([float((exact-v)/step) if sign else float(-mp.diff(lambda s:value(a,s),1)) for a,v in zip(grid,counts)])
            f=moment(x,eps)
            err=mx(f-expect)
            assert err<2.e-14 and np.min(np.diff(f))>0.
            z=dict(max_stable_error=err,min_value=float(expect.min()),max_value=float(expect.max()),
                max_naive_error=mx((1./(e-eta)-count(x,1.+eps))/eps-expect) if sign else None,
                count_span=float(max(counts)-min(counts)),raw_derivative_sign=sign*-1,
                clock64_equal_one=bool(1.+eps==1.),clock32_equal_one=bool(np.float32(1.+eps)==1.))
            for dtype in ('f4','f8'):
                arr=np.asarray(list(map(float,counts))).astype(dtype)
                raw=dict(distinct=int(len(np.unique(arr))))
                if sign:
                    target=np.array([float((exact-mp.mpf(float(v)))/step) for v in arr])
                    raw['clipped_inverse_error']=mx(inverse_moment(target,eps)-x)
                stable=expect.astype(dtype).astype(float)
                raw['stable_inverse_error']=mx(inverse_moment(stable,eps)-x)
                raw['stable_distinct']=int(len(np.unique(stable)))
                z[dtype]=raw
            out[f'{eps:g}']=z
    return out

if __name__=='__main__':
    report=dict(manifest=pin(),ode=first_hit_ode(),coordinates=coordinates(),clocks=clocks())
    with Path(sys.argv[1]).open('x') as f:json.dump(report,f,allow_nan=False,indent=2)
