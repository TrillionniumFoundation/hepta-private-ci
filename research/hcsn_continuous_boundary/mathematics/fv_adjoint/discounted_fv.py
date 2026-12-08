"""Raw centered-FV/B3/FIFO sensitivities for fixed prescribed boundaries.

The matrix and age clock match the actual temporal algorithm. The observable
is a discounted whole-life expectation, not a finite-horizon task score.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.integrate import quad
from scipy.linalg import solve_banded


@dataclass(frozen=True)
class Contract:
    drift: float = -.5
    sigma: float = .25
    length: float = 2.
    reset: float = .2
    initial: float = .2
    delay: float = .1
    discount: float = .5
    reward: float = 1.


def fields(y,remaining,b,c):
    D=.5*c.sigma**2;r=c.discount;q=c.reward
    k=2*r/(math.hypot(c.drift,math.sqrt(2*r)*c.sigma)-c.drift)
    delta=math.exp(-r*c.delay);missing=-math.expm1(-r*c.delay)
    gap=c.reset-b;hit=math.exp(-k*gap);psi=2*hit-hit*hit
    psi_g=-2*k*hit*(1-hit);den=1-delta*psi
    amp=missing/den;amp_b=-missing*delta*psi_g/den**2
    scale=q/(r*k)*(k*c.length+math.expm1(-k*c.length))
    y=np.asarray(y);h=np.exp(-k*y)
    active=np.stack((q/(r*k)*(k*y+np.expm1(-k*y))/scale,amp*(2*h-h*h)),axis=-1)
    active_b=np.stack((np.zeros_like(y),amp_b*(2*h-h*h)),axis=-1)
    I=q/r*(b+D*k/r);Cg=q/(r*k)*(k*gap+math.expm1(-k*gap))
    wait=np.exp(-r*np.asarray(remaining))
    age=np.stack(((wait*(I+Cg)-I)/scale,wait*amp*psi),axis=-1)
    age_b=np.stack(((wait*q/r*hit-q/r)/scale,wait*(amp_b*psi-amp*psi_g)),axis=-1)
    return active,active_b,age,age_b


def b3(gap,centers,h):
    x=(gap-centers)/h;ax=np.abs(x)
    w=np.where(ax<1,2/3-x*x+.5*ax**3,np.where(ax<2,(2-ax)**3/6,0.))
    wp=np.where(ax<1,-2*x+1.5*x*ax,np.where(ax<2,-.5*np.sign(x)*(2-ax)**2,0.))/h
    total=w.sum();dtotal=wp.sum()
    if total <= 0 or gap-2*h <= 0 or gap+2*h >= centers[-1]+h/2:
        raise ValueError("The complete reset stencil must remain in the corridor")
    # Differentiate the same normalization as the original implementation.
    return w/total,wp/total-w*dtotal/total**2


def renewal(values,derivatives,age,age_b,laplace,delay):
    """Initial/reset values are rows [lower, upper, active C, active R]."""
    fi,gi,hi=values[0,0],values[0,1],values[0,2:]
    fr,gr,hr=values[1,0],values[1,1],values[1,2:]
    dfi,dgi,dhi=derivatives[0,0],derivatives[0,1],derivatives[0,2:]
    dfr,dgr,dhr=derivatives[1,0],derivatives[1,1],derivatives[1,2:]
    delta=math.exp(-laplace*delay);den=1-delta*fr
    source=age+delta*hr;dsource=age_b+delta*dhr
    out=np.concatenate(([fi/den,gi+delta*fi*gr/den],hi+fi*source/den))
    tangent=np.concatenate(([dfi/den+fi*delta*dfr/den**2,
        dgi+delta*(dfi*gr+fi*dgr)/den+delta**2*fi*gr*dfr/den**2],
        dhi+(dfi*source+fi*dsource)/den+fi*source*delta*dfr/den**2))
    return out,tangent


def discrete(boundary,laplace,h,dt,c=Contract()):
    n=round(c.length/h);m=round(c.delay/dt)
    if abs(n*h-c.length)>1e-12 or abs(m*dt-c.delay)>1e-12 or laplace<=0:
        raise ValueError("Positive discount and aligned space/time grids required")
    D=.5*c.sigma**2;beta=c.drift
    plus=D/h**2+beta/(2*h);minus=D/h**2-beta/(2*h);kill=2*D/h**2
    if min(plus,minus)<0 or dt*(3*D/h**2+abs(beta)/(2*h))>=1:
        raise ValueError("Centered FV positivity domain violated")
    sh=math.expm1(laplace*dt)/dt
    band=np.zeros((3,n));band[0,1:]=-plus;band[2,:-1]=-minus
    band[1]=sh+2*D/h**2;band[1,0]=sh+plus+kill;band[1,-1]=sh+minus+kill
    centers=(np.arange(n)+.5)*h
    active,active_b,age_values,age_derivatives=fields(centers,(m-np.arange(m)-.5)*dt,boundary,c)
    rhs=np.zeros((n,6));rhs[0,0]=kill;rhs[-1,1]=kill
    rhs[:,2:4]=active;rhs[:,4:]=active_b
    solved=solve_banded((1,1),band,rhs)
    # Left-endpoint discounted occupation: dt (I-exp(-s dt)P)^-1 f.
    solved[:,2:]*=math.exp(laplace*dt)
    values=[];derivatives=[];weight_diagnostics=[]
    for physical in (c.initial,c.reset):
        gap=physical-boundary;w,wp=b3(gap,centers,h)
        values.append(w@solved[:,:4])
        derivatives.append(-wp@solved[:,:4]+np.concatenate(([0.,0.],w@solved[:,4:])))
        weight_diagnostics.append(dict(mass_error=abs(w.sum()-1),
            mean_error=abs(w@centers-gap),derivative_l1=float(abs(wp).sum())))
    clock=dt*np.exp(-laplace*dt*np.arange(m))
    age=clock@age_values;age_b=clock@age_derivatives
    out,tangent=renewal(np.array(values),np.array(derivatives),age,age_b,laplace,c.delay)
    return dict(values=out,derivative=tangent,cohort_values=np.array(values),
                cohort_derivatives=np.array(derivatives),reset_weights=weight_diagnostics,
                nodes=n,age_bins=m)


def continuous(boundary,laplace,c=Contract()):
    D=.5*c.sigma**2;beta=c.drift;L=c.length
    k=math.sqrt(beta*beta+4*D*laplace)/(2*D)
    denominator=math.sinh(k*L)
    values=[];derivatives=[]
    for physical in (c.initial,c.reset):
        x=physical-boundary
        low=math.exp(-beta*x/(2*D))*math.sinh(k*(L-x))/denominator
        high=math.exp(beta*(L-x)/(2*D))*math.sinh(k*x)/denominator
        low_x=low*(-beta/(2*D)-k/math.tanh(k*(L-x)))
        high_x=high*(-beta/(2*D)+k/math.tanh(k*x))
        def kernel(y):
            g=math.exp(beta*(y-x)/(2*D))*math.sinh(k*min(x,y))*math.sinh(k*(L-max(x,y)))/(D*k*denominator)
            gx=g*(-beta/(2*D)+k/math.tanh(k*x) if y>=x else -beta/(2*D)-k/math.tanh(k*(L-x)))
            return g,gx
        active=[];active_b=[]
        for j in range(2):
            def integrand(y,derivative):
                f,fb,_,_=fields(y,0.,boundary,c);g,gx=kernel(y)
                return -gx*f[j]+g*fb[j] if derivative else g*f[j]
            active.append(quad(lambda y:integrand(y,False),0,x,epsabs=1e-12)[0]
                +quad(lambda y:integrand(y,False),x,L,epsabs=1e-12)[0])
            active_b.append(quad(lambda y:integrand(y,True),0,x,epsabs=1e-12)[0]
                +quad(lambda y:integrand(y,True),x,L,epsabs=1e-12)[0])
        values.append([low,high,*active]);derivatives.append([-low_x,-high_x,*active_b])
    age=[];age_b=[]
    for j in range(2):
        age.append(quad(lambda u:math.exp(-laplace*u)*fields(0.,c.delay-u,boundary,c)[2][j],0,c.delay,epsabs=1e-12)[0])
        age_b.append(quad(lambda u:math.exp(-laplace*u)*fields(0.,c.delay-u,boundary,c)[3][j],0,c.delay,epsabs=1e-12)[0])
    out,tangent=renewal(np.array(values),np.array(derivatives),np.array(age),np.array(age_b),laplace,c.delay)
    return dict(values=out,derivative=tangent,cohort_values=np.array(values),cohort_derivatives=np.array(derivatives))
