"""Actual zero-drift moving-boundary population linear response.

The transfer function includes reset, refractory delay and boundary shape.
It is not an instantaneous stationary-rate replacement. See TRANSIENT_THEORY.md.
"""
from dataclasses import dataclass, replace
import math

import numpy as np
from scipy.integrate import solve_bvp


@dataclass(frozen=True)
class Population:
    diffusion: float = 1.
    upper: float = 1.
    reset: float = .9
    delay: float = 1.755
    boundary: float = -1.
    gain: float = 5.625
    controller_time: float = 1.

    def validate(self):
        if not np.all(np.isfinite(list(self.__dict__.values()))):
            raise ValueError('All parameters must be finite.')
        if min(self.diffusion,self.delay,self.controller_time)<=0:
            raise ValueError('D, delay and controller time must be positive.')
        if self.gain<0 or not self.boundary<self.reset<self.upper:
            raise ValueError('Require nonnegative gain and boundary < reset < upper.')
        if not np.isfinite(self.cycle_mean) or self.cycle_mean<=0:
            raise ArithmeticError('Cycle mean is outside the finite arithmetic domain.')

    @property
    def Z(self):
        return self.upper-self.boundary

    @property
    def A(self):
        return self.upper-self.reset

    @property
    def cycle_mean(self):
        return self.delay+(self.Z*self.Z-self.A*self.A)/(2*self.diffusion)

    @property
    def rate(self):
        return 1/self.cycle_mean


def cycle_moments(p):
    p.validate()
    D=p.diffusion;Z=p.Z;A=p.A
    first=(Z*Z-A*A)/(2*D)
    second=(5*Z**4-6*Z*Z*A*A+A**4)/(12*D*D)
    m2=p.delay*p.delay+2*p.delay*first+second
    if not np.isfinite(m2):
        raise ArithmeticError('Cycle second moment is outside the arithmetic domain.')
    return {'hitting_mean':first,'hitting_second_moment':second,
            'cycle_mean':p.cycle_mean,'cycle_second_moment':m2}


def logcosh(z):
    """Stable analytic log near zero and in the right z half-plane."""
    z=complex(z)
    if abs(z)<.1:
        z2=z*z
        return z2*(.5+z2*(-1/12+z2*(1/45+z2*(-17/2520+
               z2*(31/14175-z2*691/935550)))))
    if z.real<0:z=-z
    return z+np.log1p(np.exp(-2*z))-math.log(2)


def response_components(s,p):
    """Return Q and B from their removable-at-zero integral forms."""
    p.validate();s=complex(s)
    if not np.isfinite(s.real) or not np.isfinite(s.imag):
        raise ValueError('Spectral parameter must be finite.')
    if s==0:return complex(p.Z),complex(p.cycle_mean)
    k=np.sqrt(s/p.diffusion)
    Q=np.tanh(k*p.Z)/k
    logH=logcosh(k*p.A)-logcosh(k*p.Z)
    B=-np.expm1(-s*p.delay+logH)/s
    if not all(np.isfinite(v) for v in [Q.real,Q.imag,B.real,B.imag]):
        raise ArithmeticError('Transfer calculation left the finite arithmetic domain.')
    return Q,B


def susceptibility(s,p):
    Q,B=response_components(s,p)
    return p.rate*Q/(p.diffusion*B)


def characteristic(s,p):
    """C(s)=1+tau*s-w*chi(s); no artificial mass-conservation zero."""
    return 1+p.controller_time*s-p.gain*susceptibility(s,p)


def analytic_characteristic(s,p):
    """G(s)=F(s)/(s*cosh(kZ)), including the correct s=0 extension."""
    Q,B=response_components(s,p)
    return (1+p.controller_time*s)*B-p.gain*p.rate*Q/p.diffusion


def susceptibility_derivative(s,p):
    """Analytic derivative away from zero, used only at nonzero crossings."""
    s=complex(s)
    if abs(s)<1e-7:
        raise ValueError('Use a moment expansion at zero; this derivative is for crossings.')
    Q,B=response_components(s,p)
    k=np.sqrt(s/p.diffusion);kp=1/(2*p.diffusion*k)
    th=np.tanh(k*p.Z)
    Qp=kp*(p.Z*(1-th*th)/k-th/(k*k))
    logH=logcosh(k*p.A)-logcosh(k*p.Z)
    K=np.exp(-s*p.delay+logH)
    logKp=-p.delay+kp*(p.A*np.tanh(k*p.A)-p.Z*th)
    Bp=(-K*logKp-B)/s
    return p.rate/p.diffusion*(Qp*B-Q*Bp)/(B*B)


def high_frequency_bound(radius,p):
    """Analytic RHP tail formula, numerically evaluated (not interval-certified)."""
    p.validate()
    if not np.isfinite(radius) or radius<=0:raise ValueError('Positive finite radius required.')
    x=math.sqrt(radius/(2*p.diffusion))
    # Stable cosh(x*A)/sinh(x*Z) and coth(x*Z).
    em2z=math.exp(-2*x*p.Z)
    ratio=math.exp(-x*(p.Z-p.A))*(1+math.exp(-2*x*p.A))/(1-em2z)
    coth=(1+em2z)/(1-em2z)
    if ratio>=1:return {'radius':radius,'H_bound':ratio,'loop_bound':None}
    bound=p.gain*p.rate*coth/(p.controller_time*math.sqrt(p.diffusion*radius)*(1-ratio))
    return {'radius':radius,'H_bound':ratio,'loop_bound':bound}


def independent_resolvent_bvp(s,p,tolerance=1e-10):
    """Independent piecewise BVP for beta=1; no chi formula initializes solve.

    Unknown j is fitted simultaneously with left/right activity perturbations.
    Real positive s is sufficient to verify the analytic instability witness.
    """
    p.validate();s=float(s)
    if not np.isfinite(s) or s<=0:raise ValueError('BVP check uses positive real s.')
    left=p.reset-p.boundary;right=p.upper-p.reset;D=p.diffusion
    def ode(t,Y,param):
        return np.array([left*Y[1],left*s/D*Y[0],
                         right*Y[3],right*s/D*Y[2]])
    def bc(ya,yb,param):
        j=param[0]
        return np.array([ya[0]+p.rate/D,yb[3],yb[0]-ya[2],
                         ya[3]-yb[1]+j*math.exp(-s*p.delay)/D,
                         j-D*ya[1]])
    mesh=np.linspace(0,1,81)
    sol=solve_bvp(ode,bc,mesh,np.zeros((4,len(mesh))),p=np.array([0.]),
                  tol=tolerance,max_nodes=12000)
    if not sol.success:raise RuntimeError('Independent BVP failed: '+sol.message)
    value=float(sol.p[0]);closed=float(susceptibility(s,p).real)
    return {'s':s,'bvp_susceptibility':value,'closed_susceptibility':closed,
            'absolute_error':abs(value-closed),
            'max_bc_residual':float(np.max(np.abs(bc(sol.y[:,0],sol.y[:,-1],sol.p)))),
            'max_rms_ode_residual':float(np.max(sol.rms_residuals)),
            'nodes':int(len(sol.x))}


def numerical_winding(p,radius,segments=8192):
    """CCW RHP half-disk diagnostic; finite sampling is NOT a proof."""
    t=np.linspace(-math.pi/2,math.pi/2,segments+1)
    arc=radius*np.exp(1j*t)
    vertical=1j*np.linspace(radius,-radius,segments+1)[1:]
    contour=np.concatenate([arc,vertical])
    vals=np.array([analytic_characteristic(s,p) for s in contour])
    vals=np.append(vals,vals[0])
    increments=np.angle(vals[1:]/vals[:-1])
    winding=float(np.sum(increments)/(2*math.pi))
    return {'radius':radius,'segments_per_part':segments,'winding_numeric':winding,
            'rounded_count':int(round(winding)),
            'minimum_sampled_modulus':float(np.min(np.abs(vals))),
            'maximum_sampled_argument_increment':float(np.max(np.abs(increments))),
            'scope':'Finite contour samples only; no interpolation enclosure.'}
