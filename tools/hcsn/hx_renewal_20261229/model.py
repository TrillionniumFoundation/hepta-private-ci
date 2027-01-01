"""Qualified static HX features driving a separate two-state renewal flow.

F is a finite-horizon hit probability used numerically as a bounded neural
rate in independent neural time units.  G is a discounted hit quantity, not
a vanilla put.  This is not a moving-boundary diffusion or a training method.
"""
import hashlib
import importlib.util
import math
from pathlib import Path
import numpy as np

KERNEL_BLOB = '509a4811d9f6ac9b96ef8933e82bd8ad6045f040'
KERNEL_PATH = Path(__file__).resolve().parents[1] / 'calibrated_operator_r11_20261031/numerics/kernel.py'
_content = KERNEL_PATH.read_bytes()
if hashlib.sha1(b'blob '+str(len(_content)).encode()+b'\0'+_content).hexdigest() != KERNEL_BLOB:
    raise ImportError('original HX kernel does not match the pinned Git blob')
_spec = importlib.util.spec_from_file_location('hx_renewal_pinned_kernel', KERNEL_PATH)
kernel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kernel)
X_MIN, X_MAX, DT_MAX = 1e-4, 3., 1e4
RHO, KAPPA, ALPHA_C, ALPHA_P, BETA = .5, .75, 3/16, 9/16, .25
COLUMNS = (*kernel.NAMES, 'shared_log_distance_shift')


def features(theta, x):
    """Values/Jacobians at fixed log distance; columns [nine theta, x].

    The additional strict margins admit the proved global stopping domain.
    Floating-point margin checks are not rigorous interval enclosures.
    """
    theta = np.asarray(theta, dtype=np.float64)
    if not math.isfinite(x) or not X_MIN <= x <= X_MAX:
        raise ValueError('log distance outside [1e-4, 3]')
    values, jac = kernel.evaluate(theta, x, coordinate='log_distance', mode='float64')
    b, equity, f, g, debt = values
    if not np.isfinite(values).all() or not np.isfinite(jac).all():
        raise ArithmeticError('nonfinite HX value or derivative')
    margins = np.array([theta[8]-theta[3]*b, theta[7]-(theta[0]+theta[5])*theta[3]*b])
    scales = np.array([abs(theta[8])+abs(theta[3]*b),
                       abs(theta[7])+abs((theta[0]+theta[5])*theta[3]*b)])
    if np.any(margins <= 128*np.finfo(float).eps*np.maximum(1., scales)):
        raise ValueError('outside or numerically unresolved global stopping sufficient domain')
    if equity < 0 or not 0 <= g <= f <= 1:
        raise ArithmeticError('HX positivity/order unresolved')
    channels = np.array([equity/(equity+b), g, f])
    channel_jac = np.stack([(b*jac[1]-equity*jac[0])/(equity+b)**2, jac[3], jac[2]])
    return dict(raw=values, raw_jacobian=jac, channels=channels,
                channel_jacobian=channel_jac, stopping_margins=margins)


def _moments(q):
    """phi=integral exp(-q*s), psi=integral s*exp(-q*s), s in [0,1]."""
    if q < 1e-3:
        phi = 1+q*(-.5+q*(1/6+q*(-1/24+q*(1/120-q/720))))
        psi = .5+q*(-1/3+q*(1/8+q*(-1/30+q*(1/144-q/840))))
        remainder = q*(.5+q*(-1/6+q*(1/24+q*(-1/120+q/720))))
    else:
        decay = math.exp(-q)
        phi = -math.expm1(-q)/q
        psi = (-math.expm1(-q)-q*decay)/(q*q)
        remainder = 1-phi
    return phi, psi, remainder


def _convolution(lam, dt):
    """I=convolution of two decays, dI/dlam, and J_kappa-I.

    The smaller decay rate avoids multiplying an underflowed exponential by
    an overflowing expm1.  Equal-rate limits use moment Taylor expansions.
    """
    gap = lam-KAPPA
    phi, psi, _ = _moments(abs(gap)*dt)
    decay = math.exp(-min(lam,KAPPA)*dt)
    integral = dt*decay*phi
    derivative = -dt*dt*decay*psi if gap >= 0 else dt*dt*decay*(psi-phi)
    if max(lam,KAPPA)*dt < .02:
        # Positive recovery contribution: avoid J-I cancellation at dt~0.
        difference = lam*dt*dt*sum(
            (-dt)**n*sum(KAPPA**(n-j)*lam**j for j in range(n+1))/math.factorial(n+2)
            for n in range(9))
    else:
        difference = -math.expm1(-KAPPA*dt)/KAPPA-integral
    return integral, derivative, difference


def frozen_step(state, channels, dt):
    """Exact frozen ODE map and analytic first derivatives.

    Rows of all Jacobians are [new boundary readout, new ready, event count].
    State columns are [old boundary readout, old ready]; channel columns are
    [normalized equity, discounted hit G, rate-valued F]. Duration is neural
    time. The event count can exceed one, and is not a Bernoulli probability.
    """
    state, channels = np.asarray(state,dtype=float), np.asarray(channels,dtype=float)
    if state.shape != (2,) or channels.shape != (3,):
        raise ValueError('expected state shape (2,) and channel shape (3,)')
    if not np.isfinite(state).all() or not np.isfinite(channels).all():
        raise ValueError('finite state and channels required')
    if np.any(state<0) or np.any(state>1) or np.any(channels<0) or np.any(channels>1):
        raise ValueError('state and channels must be in [0,1]')
    if not math.isfinite(dt) or not 0 <= dt <= DT_MAX:
        raise ValueError('duration outside [0, 1e4]')
    b0,a0 = state
    c,p,h = channels
    lam = RHO+h
    eq, eq_h = RHO/lam, -RHO/lam**2
    da,db = math.exp(-lam*dt), math.exp(-KAPPA*dt)
    qa,qb = -math.expm1(-lam*dt), -math.expm1(-KAPPA*dt)
    integral, integral_h, recovery = _convolution(lam,dt)
    phi,psi,remaining = _moments(lam*dt)
    lifetime, lifetime_h, rest = dt*phi, -dt*dt*psi, dt*remaining
    a = da*a0+qa*eq
    b = db*b0+qb*(ALPHA_C*c+ALPHA_P*p)+KAPPA*BETA*h*(a0*integral+eq*recovery)
    occupation = a0*lifetime+eq*rest
    events = h*occupation
    a_h = qa*eq_h-dt*da*(a0-eq)
    b_h = KAPPA*BETA*(a0*(integral+h*integral_h)
                       +(eq+h*eq_h)*recovery-h*eq*integral_h)
    event_h = occupation+h*(eq_h*rest+(a0-eq)*lifetime_h)
    state_jac = np.array([[db,KAPPA*BETA*h*integral],[0,da],[0,h*lifetime]])
    channel_jac = np.array([[ALPHA_C*qb,ALPHA_P*qb,b_h],[0,0,a_h],[0,0,event_h]])
    duration_jac = np.array([KAPPA*(ALPHA_C*c+ALPHA_P*p+BETA*h*a-b),RHO-lam*a,h*a])
    value = np.array([b,a,events])
    if not all(np.isfinite(v).all() for v in (value,state_jac,channel_jac,duration_jac)):
        raise ArithmeticError('nonfinite renewal result')
    if min(b,a,events) < -1e-14 or max(b,a)>1+1e-14 or events>dt+1e-12*max(1,dt):
        raise ArithmeticError('renewal domain invariant unresolved')
    return dict(state=value[:2],events=events,value=value,state_jacobian=state_jac,
                channel_jacobian=channel_jac,duration_jacobian=duration_jac)


def sequence(theta, distances, durations, initial=(.5,.5)):
    """Total forward sensitivities: shared theta and a common shift of all x.

    Durations and initial state are held fixed. This propagates derivatives
    through the actual state recurrence; it is not a local frozen-prestate
    derivative or a general replacement for network optimization.
    """
    xs,dts = np.asarray(distances,dtype=float),np.asarray(durations,dtype=float)
    if xs.ndim!=1 or len(xs)==0 or xs.shape!=dts.shape:
        raise ValueError('nonempty equally sized distance and duration vectors required')
    state=np.asarray(initial,dtype=float)
    sensitivity=np.zeros((2,10)); event_sensitivity=np.zeros(10)
    states=[]; counts=[]; feature_values=[]
    for x,dt in zip(xs,dts):
        feature=features(theta,float(x))
        step=frozen_step(state,feature['channels'],float(dt))
        total=step['state_jacobian']@sensitivity+step['channel_jacobian']@feature['channel_jacobian']
        sensitivity=total[:2]; event_sensitivity+=total[2]
        state=step['state']; states.append(state); counts.append(step['events'])
        feature_values.append(feature['channels'])
    value=np.r_[state,math.fsum(counts)]
    jac=np.vstack([sensitivity,event_sensitivity])
    return dict(value=value,jacobian=jac,states=np.asarray(states),events=np.asarray(counts),
                channels=np.asarray(feature_values),columns=COLUMNS)
