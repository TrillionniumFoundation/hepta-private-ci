"""Independent density integrals and sensitivity of the two stopping policies."""
import json
from pathlib import Path
from functools import lru_cache
import mpmath as mp
import numpy as np
from .kernel import Moving


def density_audit():
    """Use first-passage density, without borrowing the HX resolvent or its roots."""
    with mp.workdps(60):
        f=mp.mpf
        s,p,C,r,delta,tax,q=map(f,['.23','61.68','6.39','.08','.02','.27','.115'])
        rho=r-delta
        a=rho/s**2-f('.5')
        z=mp.sqrt(a*a+2*r/s**2)
        h=mp.sqrt(a*a+2*q/s**2)
        @lru_cache(None)
        def K(y,l):
            def integrand(u):
                return (2*s/mp.sqrt(2*mp.pi)*mp.exp(-y*y*s*s*u*u/2)
                        -l*s*s*u*mp.exp((l*l-y*y)*s*s*u*u/2)*mp.erfc(l*s*u/mp.sqrt(2)))
            return mp.quad(integrand,[0,1])
        def leg(i):
            qi=q-i*rho
            w=C/qi
            D=(p-w)*mp.exp(-qi)
            S=C+p-w-D
            return ((S-tax*C)/(z-a-i)+D*K(a+i,z)+w*K(h,z),
                    S/(h-a-i)+D*K(a+i,h)+w*K(h,h))
        N0,C0=leg(0)
        N1,C1=leg(1)
        T=K(h,z)
        DM=s*s*(1+h+a)/2+K(h,h)
        rows=[]
        with Path(__file__).with_name("domain.jsonl").open() as fp:
            refs=[json.loads(t) for t in fp if 'intercept' in t]
        for dual,ref in enumerate(refs):
            u0,uc,af=(C0/DM,C1/DM,0) if dual else (0,0,f('.60'))
            den=N0-T*u0
            d0=(delta/(z-a-1)+T*af)/den
            mu=(N1-T*uc)/den
            aa=u0*d0+af
            ac=uc-u0*mu
            vals=dict(intercept=den,d0=d0,mu=mu,alpha0=aa,dalpha=ac,
                      cap=d0/mu,terminal_zero=(p*d0-aa)/(p*(mu-1)+ac))
            assert ref['dual']==dual
            for key,value in vals.items():
                lo,hi=ref[key]
                assert lo <= value*10**15 <= hi,(key,value,lo,hi)
            rows.append({k:mp.nstr(v,32) for k,v in vals.items()})
        # At k=.0105, the signed aggregate loss becomes negative. Compute the
        # two leg integrals over first-passage time without calling Moving.
        k=f('.0105')
        d=d0-mu*k
        alpha=aa+ac*k
        x=f('.30')
        def loss(i):
            qi=q-i*rho
            w=C/qi
            recovery=(alpha/d if i==0 else 0)
            def integrand(t):
                density=x/(s*mp.sqrt(2*mp.pi*t**3))*mp.exp(-(x+(a+i)*s*s*t)**2/(2*s*s*t))
                paid=w+(recovery-w)*mp.exp(-qi*t)
                remaining=w*(1-t)+(p-w)*(mp.exp(-qi*t)-mp.exp(-qi))/qi
                return density*(remaining-(1-t)*paid)
            return mp.quad(integrand,[0,1]), w+(p-w)*(1-mp.exp(-qi))/qi
        l0,i0=loss(0)
        l1,i1=loss(1)
        R=(d*l0+k*mp.exp(x)*l1)/(d*i0+k*mp.exp(x)*i1)
        assert R<0
        return dict(digits=60,constants=rows,negative_example=dict(kappa=.0105,x=.3,risk=float(R)))


def policy():
    """Compare hitting policies on the *same* V,L diffusion, with n tied to the true margin."""
    cases=[]
    for V in [128.,170.,230.]:
        def run(k):
            c=Moving(kappa=k,dual=False)
            mu=c.db/c.b**2
            d0=1/c.b+mu*k
            base=1/d0
            Y=1+k*V
            late=1/(d0-k)
            shift=np.log(c.b/late)
            shift_k=mu*c.b-late
            def response(threshold,center,threshold_speed,center_k):
                x=np.log(V/threshold)
                if x<=0:return 1.,0.
                j=c.hit_jacobian(x,center=center)
                return float(c.original_hit(x,center=center)),float(-threshold_speed*j[0]+center_k*j[2])
            a,da=response(c.b,.3,mu*c.b,0.)
            b,db=response(late,.3+shift,late,shift_k)
            state=np.array([c.B*Y,base*Y,a,b])
            deriv=np.array([c.B*V+c.dB*Y,base*V,da,db])
            return state,deriv
        k=.005
        step=1.e-7
        v,j=run(k)
        fd=(run(k-2*step)[0]-8*run(k-step)[0]+8*run(k+step)[0]-run(k+2*step)[0])/(12*step)
        err=np.max(abs(fd-j)/(1+abs(j)))
        assert err<1.e-8
        cases.append(dict(V=V,quote=v[:2].tolist(),hit=v[2:].tolist(),
                          quote_derivative=j[:2].tolist(),hit_derivative=j[2:].tolist(),
                          scaled_error=float(err)))
    return cases


def inverse_gain():
    """Invert the monotonic gain law from two affine price templates."""
    from numpy.polynomial import Polynomial as P
    # Work in units of kappa=.008 so the polynomial coefficients remain comparable.
    def bank(k):
        c=Moving(kappa=k)
        v=c.b*np.exp(.05)
        z,j=c.values(v,1.,gradients=True)
        return np.array([z[0],z[2],j[0,2]*v,z[3],j[0,3]*v])/c.b
    a,b=bank(0.),bank(.008)
    A,H,Hx,F,Fx=[P([x,y-x]) for x,y in zip(a,b)]
    J=Hx*F-H*Fx
    result=[]
    for gain in [1.8,2.5,5.,8.]:
        polynomial=gain*(1+A)*J-(1.03*(1+A)+.25*A)*F*F
        roots=[r.real*.008 for r in polynomial.roots() if abs(r.imag)<1.e-9 and 0<=.008*r.real<=.009776466785197]
        assert len(roots)==1
        k=float(roots[0])
        c=Moving(kappa=k)
        e,_,_,rx=c.channels(.05)
        residual=float(1+.25*e/(1+e)+.03+gain*rx)
        assert abs(residual)<1.e-10
        result.append(dict(gain=gain,kappa=k,trace=-residual))
    return result


if __name__=='__main__':
    print(json.dumps(dict(independent=density_audit(),sample_policy=policy(),
                          inverse_critical_gain=inverse_gain()),indent=2,allow_nan=False))
