"""Continuous-time population dynamics with exact frozen-rate substeps."""
import json

import numpy as np
from scipy.integrate import solve_ivp
import torch

from cell import A, B, K, U, W, BIAS, GAIN, channels


def frozen(state, rates, dt):
    """Close the two-state Poisson reset system with fixed C, P and hit probability."""
    b, a = state
    c, p, f = rates
    lam = 0.5 + f
    eq = 0.5 / lam
    rate = 0.75
    steady = (3*c + 9*p + 4*eq*f)/16
    decay = torch.exp(-rate*dt)
    gap = (lam-rate)*dt
    # Make both derivative branches finite, including exact resonance.
    near = gap.abs() < 1e-4
    nonsingular = torch.where(near, torch.ones_like(gap), gap)
    blend = torch.where(near, 1+gap*(-.5+gap*(1/6-gap/24)),
                        -torch.expm1(-gap)/nonsingular)
    integral = dt*decay*blend
    next_b = steady+(b-steady)*decay+rate*.25*f*(a-eq)*integral
    next_a = eq+(a-eq)*torch.exp(-lam*dt)
    events = f*(eq*dt-(a-eq)*torch.expm1(-lam*dt)/lam)
    return (next_b,next_a), events


def evolve(drive, durations, steps=1, state=None, gain=GAIN):
    """Piecewise constant drive. Exponential midpoint, live feedback at half steps."""
    if (not isinstance(steps,int) or steps<1 or not len(drive) or
            durations.shape != (len(drive),) or not torch.isfinite(durations).all()
            or (durations <= 0).any() or (durations / steps > 16).any()):
        raise ValueError("finite positive durations with at most 16 time units per substep required")
    if state is None:
        state = (torch.full_like(drive[0],.5),)*2
    trace, current = [], []
    for u, time in zip(drive,durations,strict=True):
        dt = time / steps
        mass = torch.zeros_like(u)
        for _ in range(steps):
            q = channels(BIAS-u-gain*state[0])
            half, _ = frozen(state,q,dt*.5)
            state, events = frozen(state,channels(BIAS-u-gain*half[0]),dt)
            mass = mass + events
        trace.append(state[0])
        current.append(mass)
    return torch.stack(trace), torch.stack(current), state


def reference(drive,durations):
    def rhs(_,state):
        b,a,_ = state
        x = BIAS-u-GAIN*b
        y = max(0.,x)
        c = 1+(-K/4*np.exp(-y)+A*np.exp(-3*y)+(U+W*y)*np.exp(-4*y))/B
        p = (1+3*y)*np.exp(-3*y)
        f = (.625+.5*y)*np.exp(-2*y) if x>=0 else 1-.375*np.exp(2*x)
        j = a*f
        return (.75*((3*c+9*p+4*j)/16-b),.5*(1-a)-j,j)
    out = []
    b,a = .5,.5
    for u,t in zip(drive,durations,strict=True):
        result = solve_ivp(rhs,(0,t),(b,a,0.),rtol=2e-13,atol=1e-14,method="DOP853")
        if not result.success:
            raise RuntimeError(result.message)
        b,a,j = result.y[:,-1]
        out.append((b,j))
    return np.r_[np.array(out).T.ravel(), a]


def validate():
    torch.set_num_threads(1)
    dtype = torch.double
    u = np.array([.2,.66,1.02,-.55,.03,.88,.4,-.25])
    dt = np.array([.35,.85,.62,.71,.3,.91,.5,.76])
    original = np.r_[u,dt]
    def exact(x):
        return reference(x[:8],x[8:])
    def integrate(v,n):
        b,j,(_,a) = evolve(v[:8],v[8:],n)
        return torch.cat((b,j,a.view(1)))
    res = exact(original)
    weight = np.linspace(-1,1,len(res))
    numerical = []
    for d in np.eye(len(original))*1e-5:
        numerical.append(weight@(exact(original+d)-exact(original-d))/(2e-5))
    checks = []
    inputs = torch.tensor(original,requires_grad=True,dtype=dtype)
    for n in [1,2,4,8,16,32,64]:
        obs = integrate(inputs,n)
        grad = torch.autograd.grad(obs,inputs,torch.tensor(weight))[0]
        checks.append(dict(steps=n,error=max(abs(obs.detach().numpy()-res)),
                           gradient=max(abs(grad.numpy()-numerical))))
    assert checks[-1]["error"] < 2e-6 and checks[-1]["gradient"] < 2e-5
    state = (torch.tensor(.2,dtype=dtype),torch.tensor(.84,dtype=dtype))
    t = torch.tensor(.73,dtype=dtype)
    f = torch.tensor([0.,.25,.25+1e-10,.8,1.],dtype=dtype,requires_grad=True)
    def test(f):
        return frozen(state,(.6,.3,f),t)
    (b,a),j = test(f)
    assert torch.autograd.gradcheck(lambda f: torch.stack((*test(f)[0],test(f)[1])),(f,))
    rates = (.6,.3,f)
    half,m = frozen(state,rates,t/2)
    (v,z),k = frozen(half,rates,t/2)
    diff = torch.stack([b-v,a-z,j-m-k]).abs().max().item()
    assert diff<1e-14
    return dict(frozen_composition=diff,resonance_gradcheck=True,
                drive_and_duration_reference=checks,reference_events=sum(res[8:16]))


if __name__ == "__main__":
    print(json.dumps(validate(),indent=2,allow_nan=False))
