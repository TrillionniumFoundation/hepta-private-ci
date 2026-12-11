"""Two typed exit flows for a moving Brownian corridor with delayed reset.

The continuum identity is exact. This implementation uses composite trapezoid
quadrature, so it is a numerical Volterra solver rather than a closed-form
network forward. Only lower exits regenerate; upper exits remain escaped.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.special import ndtr


@dataclass(frozen=True)
class Model:
    drift: float = -0.5
    sigma: float = 0.5
    length: float = 1.1
    initial: float = 0.35
    reset: float = 0.55
    delay: float = 0.2
    horizon: float = 3.0


@dataclass(frozen=True)
class Boundary:
    offset: float = -0.08
    slope: float = 0.045
    amplitude: float = 0.045
    frequency: float = 3.0

    def value(self, t):
        return self.offset + self.slope*t + self.amplitude*np.sin(self.frequency*t)

    def velocity(self, t):
        return self.slope + self.amplitude*self.frequency*np.cos(self.frequency*t)

    def envelope(self,horizon):
        return (min(self.offset,self.offset+self.slope*horizon)-abs(self.amplitude),
                max(self.offset,self.offset+self.slope*horizon)+abs(self.amplitude))

    def speed_bound(self):
        return abs(self.slope)+abs(self.amplitude*self.frequency)


@dataclass(frozen=True)
class PiecewiseLinearBoundary:
    knots: tuple = (0.,.6,1.1,1.7,2.3,3.)
    heights: tuple = (-.08,.02,-.04,.06,.01,.08)

    def value(self,t):
        return np.interp(t,self.knots,self.heights)

    def velocity(self,t):
        slopes=np.diff(self.heights)/np.diff(self.knots)
        index=np.clip(np.searchsorted(self.knots,t,side="right")-1,0,len(slopes)-1)
        return slopes[index]

    def envelope(self,horizon):
        if self.knots[0] != 0 or self.knots[-1] < horizon or np.any(np.diff(self.knots)<=0):
            raise ValueError("Ordered knots must cover the complete horizon")
        return min(self.heights),max(self.heights)

    def speed_bound(self):
        return float(np.max(abs(np.diff(self.heights)/np.diff(self.knots))))


def gaussian(distance, elapsed, sigma):
    return np.exp(-distance*distance/(2*sigma*sigma*elapsed))/(sigma*np.sqrt(2*np.pi*elapsed))


def source(t, birth, point, model, boundary, direction=None):
    """Tangent source g_i(t; birth, point), and its boundary derivative."""
    elapsed = np.asarray(t-birth, dtype=float)
    shape = elapsed.shape+(2,)
    out, derivative = np.zeros(shape), np.zeros(shape)
    valid = elapsed > 1e-13
    if not np.any(valid):
        return out, derivative
    u = elapsed[valid]
    walls = boundary.value(t)+np.array([0., model.length])
    orientation = np.array([1., -1.])
    a = (point-walls)/u[...,None]+boundary.velocity(t)
    d = point+model.drift*u[...,None]-walls
    p = gaussian(d, u[...,None], model.sigma)
    out[valid] = orientation*a*p
    if direction is not None:
        h, hp = direction.value(t), direction.velocity(t)
        derivative[valid] = orientation*p*(
            -h/u[...,None]+hp+a*d*h/(model.sigma**2*u[...,None]))
    return out, derivative


def rows(t, earlier, model, boundary, direction=None):
    """H_ij(t,s)=K_ij(t,s)+1_{j=lower,s+delay<t}g_i(t;s+delay,a)."""
    u = t-earlier
    wall_t = boundary.value(t)+np.array([0., model.length])
    wall_s = boundary.value(earlier)[...,None]+np.array([0., model.length])
    difference = wall_t[None,:,None]-wall_s[:,None,:]
    coefficient = difference/u[:,None,None]-boundary.velocity(t)
    displacement = difference-model.drift*u[:,None,None]
    p = gaussian(displacement, u[:,None,None], model.sigma)
    orientation = np.array([1., -1.])[None,:,None]
    kernel = orientation*coefficient*p
    delta = np.zeros_like(kernel)
    if direction is not None:
        dh = direction.value(t)-direction.value(earlier)
        dc = dh/u-direction.velocity(t)
        delta = orientation*p*(dc[:,None,None]
            -coefficient*displacement*dh[:,None,None]/(model.sigma**2*u[:,None,None]))
    rebirth, dre = source(t, earlier+model.delay, model.reset, model, boundary, direction)
    kernel[:,:,0] += rebirth
    delta[:,:,0] += dre
    return kernel, delta


def validate(model, boundary, step):
    if model.sigma <= 0 or model.length <= 0 or model.delay <= 0 or step <= 0:
        raise ValueError("Positive diffusion, corridor length, delay and step required")
    n = round(model.horizon/step)
    if abs(n*step-model.horizon) > 1e-10:
        raise ValueError("Horizon must be aligned with the time grid")
    low,high=boundary.envelope(model.horizon)
    if not high < model.reset < low+model.length:
        raise ValueError("Reset must have a strict gap from both moving walls")
    if not boundary.value(0) < model.initial < boundary.value(0)+model.length:
        raise ValueError("Initial physical position must lie strictly inside")
    return n


def solve(model, boundary, step, direction=None, retain=False):
    n = validate(model, boundary, step)
    time = np.linspace(0,model.horizon,n+1)
    flow, tangent, forcing = [np.zeros((n+1,2)) for _ in range(3)]
    matrix = np.zeros((n+1,2,n+1,2)) if retain else None
    for i in range(1,n+1):
        g,dg = source(time[i],0.,model.initial,model,boundary,direction)
        h,dh = rows(time[i],time[:i],model,boundary,direction)
        weights = np.full(i,step); weights[0] *= .5
        h *= weights[:,None,None]; dh *= weights[:,None,None]
        flow[i] = g+np.einsum("sij,sj->i",h,flow[:i])
        forcing[i] = dg+np.einsum("sij,sj->i",dh,flow[:i])
        tangent[i] = forcing[i]+np.einsum("sij,sj->i",h,tangent[:i])
        if retain:
            matrix[i,:,:i,:] = h.transpose(1,0,2)
    return dict(time=time, flow=flow, tangent=tangent, forcing=forcing, matrix=matrix)


def integrated(values, step):
    weights = np.full(values.shape[0],step); weights[[0,-1]] *= .5
    return weights@values


def field_constants(model,boundary,t,discount=.5,reward=1.):
    kappa=2*discount/(math.hypot(model.drift,math.sqrt(2*discount)*model.sigma)-model.drift)
    delta=math.exp(-discount*model.delay); missing=1-delta
    gap=model.reset-boundary.value(t);hit=math.exp(-kappa*gap)
    psi=2*hit-hit*hit;psi_prime=-2*kappa*hit*(1-hit)
    denominator=1-delta*psi;amplitude=missing/denominator
    amplitude_prime=-missing*delta*psi_prime/denominator**2
    scale=reward/(discount*kappa)*(kappa*model.length+math.expm1(-kappa*model.length))
    return kappa,delta,amplitude,amplitude_prime,scale


def potential(t,birth,point,model,boundary,direction=None,point_direction=0.):
    """Truncated free-Gaussian Call/Risk expectations and direct shape derivative.

    The two analytic local fields equal those in the finite-corridor QVI model.
    A zero-time source on a wall uses the one-sided heat-kernel half-mass limit.
    """
    elapsed,point,point_direction=np.broadcast_arrays(t-birth,point,point_direction)
    elapsed=np.asarray(elapsed,dtype=float); mean=point+model.drift*elapsed-boundary.value(t)
    k,delta,amp,ampb,scale=field_constants(model,boundary,t)
    variance=model.sigma**2*np.maximum(elapsed,1e-100);sd=np.sqrt(variance)
    z0=-mean/sd;z1=(model.length-mean)/sd
    phi0=np.exp(-z0*z0/2)/math.sqrt(2*np.pi);phi1=np.exp(-z1*z1/2)/math.sqrt(2*np.pi)
    m0=ndtr(z1)-ndtr(z0);m1=mean*m0+sd*(phi0-phi1)
    dm0=(phi0-phi1)/sd;dm1=m0-model.length*phi1/sd
    def exponential(lam):
        value=np.exp(-lam*mean+.5*lam*lam*variance)*(
            ndtr(z1+lam*sd)-ndtr(z0+lam*sd))
        derivative=-lam*value+(phi0-np.exp(-lam*model.length)*phi1)/sd
        return value,derivative
    ek,dek=exponential(k);e2k,de2k=exponential(2*k)
    call=2/k*(k*m1+ek-m0)/scale
    call_m=2/k*(k*dm1+dek-dm0)/scale
    psi=2*ek-e2k;psi_m=2*dek-de2k
    value=np.stack((call,amp*psi),axis=-1)
    derivative=np.zeros_like(value)
    if direction is not None:
        ht=direction.value(t);dm=point_direction-ht
        # Jointly shifted wall sources have dm=0 at the diagonal: avoid 0*infinity.
        call_delta=np.where(dm==0,0.,dm*call_m)
        risk_delta=np.where(dm==0,0.,dm*amp*psi_m)
        derivative=np.stack((call_delta,risk_delta+ht*ampb*psi),axis=-1)
    return value,derivative


def terminal_observations(solution,model,boundary,step,direction=None):
    """Return local full-law C/R, direct boundary derivative and flow cotangent."""
    time=solution["time"];T=time[-1];n=time.size
    value,direct=potential(T,0.,model.initial,model,boundary,direction)
    cotangent=np.zeros((n,2,2))
    weights=np.full(n,step);weights[[0,-1]]*=.5
    for channel in range(2):
        starts=boundary.value(time)+channel*model.length
        dh=direction.value(time) if direction is not None else 0.
        p,dp=potential(T,time,starts,model,boundary,direction,dh)
        cotangent[:,channel,:]-=weights[:,None]*p
        direct-=np.sum(weights[:,None]*solution["flow"][:,channel,None]*dp,axis=0)
    valid=time<=T-model.delay+1e-13
    birth=time[valid]+model.delay
    wr=np.full(birth.size,step);wr[[0,-1]]*=.5
    p,dp=potential(T,birth,model.reset,model,boundary,direction)
    cotangent[valid,0,:]+=wr[:,None]*p
    direct+=np.sum(wr[:,None]*solution["flow"][valid,:1]*dp,axis=0)
    refractory=time>=max(0,T-model.delay)-1e-13
    rem=model.delay-T+time[refractory]
    wa=np.full(rem.size,step);wa[[0,-1]]*=.5
    k,delta,amp,ampb,scale=field_constants(model,boundary,T)
    gap=model.reset-boundary.value(T);hit=math.exp(-k*gap);psi=2*hit-hit*hit
    intervention=2*(boundary.value(T)+model.sigma**2*k)
    callreset=2/k*(k*gap+math.expm1(-k*gap))
    wait=np.exp(-.5*rem)
    age=np.stack(((wait*(intervention+callreset)-intervention)/scale,wait*amp*psi),axis=-1)
    cotangent[refractory,0,:]+=wa[:,None]*age
    if direction is not None:
        dage=np.stack((2*(wait*hit-1)/scale,
                       wait*(ampb*psi+2*amp*k*hit*(1-hit))),axis=-1)*direction.value(T)
        direct+=np.sum(wa[:,None]*solution["flow"][refractory,:1]*dage,axis=0)
    value+=np.einsum("si,sik->k",solution["flow"],cotangent)
    tangent=direct+np.einsum("si,sik->k",solution["tangent"],cotangent)
    return dict(values=value,tangent=tangent,direct=direct,cotangent=cotangent)


def general_adjoint(solution,cotangent):
    matrix=solution["matrix"]
    if matrix is None: raise ValueError("Retained kernel required")
    lam=cotangent.copy()
    for i in range(solution["time"].size-1,0,-1):
        lam[:i]+=np.einsum("isj,i->sj",matrix[i,:,:i,:],lam[i])
    return float(np.sum(lam*solution["forcing"]))


def adjoint(solution, step, channel_weights=(1.,0.)):
    matrix=solution["matrix"]
    if matrix is None:
        raise ValueError("A retained kernel is required for this reference adjoint")
    n=solution["time"].size
    quadrature=np.full(n,step); quadrature[[0,-1]] *= .5
    lam=quadrature[:,None]*np.asarray(channel_weights)[None,:]
    for i in range(n-1,0,-1):
        lam[:i] += np.einsum("isj,i->sj",matrix[i,:,:i,:],lam[i])
    return float(np.sum(lam*solution["forcing"]))


def spectral_density(elapsed, position, drift, sigma, length, terms=120):
    """Independent Dirichlet eigenfunction first-exit formula."""
    elapsed,position=np.broadcast_arrays(elapsed,position)
    out=np.zeros(elapsed.shape+(2,)); valid=elapsed>1e-13
    if not np.any(valid): return out
    u,x=elapsed[valid],position[valid]
    n=np.arange(1,terms+1,dtype=float)
    series=n*np.sin(np.pi*x[...,None]*n/length)*np.exp(
        -.5*sigma*sigma*np.pi**2*u[...,None]*n*n/length**2)
    prefactor=sigma*sigma*np.pi/length**2*np.exp(-drift*drift*u/(2*sigma*sigma))
    out[valid,0]=prefactor*np.exp(-drift*x/(sigma*sigma))*series.sum(-1)
    out[valid,1]=prefactor*np.exp(drift*(length-x)/(sigma*sigma))*(series*(-1.)**(n+1)).sum(-1)
    return out


def affine_spectral_renewal(model,boundary,step):
    if boundary.amplitude != 0: raise ValueError("Affine boundaries only")
    n=validate(model,boundary,step); time=np.linspace(0,model.horizon,n+1)
    drift=model.drift-boundary.slope
    flow=spectral_density(time,model.initial-boundary.value(0),drift,model.sigma,model.length)
    for i in range(1,n+1):
        births=time[:i]+model.delay
        gaps=model.reset-boundary.value(births)
        k=spectral_density(time[i]-births,gaps,drift,model.sigma,model.length)
        weights=np.full(i,step);weights[0]*=.5
        flow[i] += np.sum(weights[:,None]*flow[:i,:1]*k,axis=0)
    return flow


def finite_volume(model,boundary,cells,step):
    """Independent explicit conservative PDE/age-queue implementation."""
    n=validate(model,boundary,step); delay_steps=round(model.delay/step)
    if abs(delay_steps*step-model.delay)>1e-10:
        raise ValueError("Delay must align with PDE step")
    h=model.length/cells; d=.5*model.sigma**2
    beta_max=abs(model.drift)+boundary.speed_bound()
    if d/h**2-beta_max/(2*h)<0 or step*(3*d/h**2+beta_max/(2*h))>1:
        raise ValueError("Centered PDE positivity domain violated")
    centers=(np.arange(cells)+.5)*h
    def deposit(position,mass,state):
        q=position/h-.5; left=int(np.floor(q)); fraction=q-left
        if left<0 or left+1>=cells: raise ValueError("Reset leaves interior deposition domain")
        state[left]+=mass*(1-fraction);state[left+1]+=mass*fraction
    active=np.zeros(cells);deposit(model.initial-boundary.value(0),1.,active)
    release=np.zeros(delay_steps+1);counts=np.zeros(2);mass_error=0.
    for i in range(n):
        t=i*step; beta=model.drift-boundary.velocity(t+step/2)
        plus=d/h**2+beta/(2*h);minus=d/h**2-beta/(2*h)
        flux=plus*active[:-1]-minus*active[1:]
        hits=step*(2*d/h**2)*active[[0,-1]]
        change=np.concatenate((-flux[:1],flux[:-1]-flux[1:],flux[-1:]))*step
        active+=change;active[0]-=hits[0];active[-1]-=hits[1]
        counts+=hits
        slot=(i+1)%(delay_steps+1);matured=release[slot];release[slot]=0.
        deposit(model.reset-boundary.value(t+step),matured,active)
        release[(i+1+delay_steps)%(delay_steps+1)]+=hits[0]
        mass_error=max(mass_error,abs(active.sum()+release.sum()+counts[1]-1))
    k,delta,amp,ampb,scale=field_constants(model,boundary,model.horizon)
    call=2/k*(k*centers+np.expm1(-k*centers))/scale
    risk=amp*(2*np.exp(-k*centers)-np.exp(-2*k*centers))
    gap=model.reset-boundary.value(model.horizon);hit=math.exp(-k*gap)
    intervention=2*(boundary.value(model.horizon)+model.sigma**2*k)
    callreset=2/k*(k*gap+math.expm1(-k*gap))
    remaining=step*np.arange(1,delay_steps+1);wait=np.exp(-.5*remaining)
    ages=release[(n+np.arange(1,delay_steps+1))%(delay_steps+1)]
    observations=np.array([active@call+ages@((wait*(intervention+callreset)-intervention)/scale),
                           active@risk+ages@(wait*amp*(2*hit-hit*hit))])
    return dict(lower_events=float(counts[0]),escape=float(counts[1]),observations=observations.tolist(),
                active=float(active.sum()),refractory=float(release.sum()),
                max_mass_error=mass_error,minimum_active=float(active.min()))
