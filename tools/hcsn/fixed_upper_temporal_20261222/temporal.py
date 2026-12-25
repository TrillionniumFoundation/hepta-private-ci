"""Fixed-H moving-boundary finite-volume reference with an analytic reverse.

The mathematical step freezes the old ALE coefficients, uses a backward-Euler
Scharfetter-Gummel solve, timestamps absorption at step end, then releases the
old FIFO head into the new physical frame. No old fixed-L reverse is reused.
The reverse differentiates this finite-step model, not floating-point branches.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import solve_banded

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixed_upper_cost_20261222"))
from fixed_upper import FixedUpperModel


def frozen(value):
    out = np.array(value, dtype=float, copy=True)
    if not np.isfinite(out).all():
        raise ValueError("finite values required")
    out.setflags(write=False)
    return out


def bernoulli(z):
    """Positive SG Bernoulli function and derivative, with stable tails."""
    if not math.isfinite(z):
        raise ValueError("finite SG argument required")
    if abs(z) < 1e-4:
        return (1-z/2+z*z/12-z**4/720+z**6/30240,
                -0.5+z/6-z**3/180+z**5/5040)
    if z > 50:
        e = math.exp(-z)
        return z*e/(1-e), e/(1-e)-z*e/(1-e)**2
    if z < -50:
        e = math.exp(z)
        return -z/(1-e), -1/(1-e)-z*e/(1-e)**2
    em = math.expm1(z)
    return z/em, (em-z*(em+1))/(em*em)


def band_apply(band, value):
    out = band[1]*value
    out[:-1] += band[0, 1:]*value[1:]
    out[1:] += band[2, :-1]*value[:-1]
    return out


def transpose_band(band):
    out = band.copy()
    out[0, 1:], out[2, :-1] = band[2, :-1], band[0, 1:]
    return out


@dataclass(frozen=True)
class State:
    boundary: float
    active: np.ndarray
    refractory: np.ndarray


@dataclass(frozen=True)
class Step:
    before: State
    after: State
    target_boundary: float
    velocity: float
    matrix: np.ndarray
    generator_b: np.ndarray
    generator_v: np.ndarray
    absorption: np.ndarray                 # value, partial_b, partial_v
    solved: np.ndarray
    deposit: np.ndarray
    deposit_b: np.ndarray
    events: float
    forward_residual: float
    signature: tuple


@dataclass(frozen=True)
class Observation:
    value: np.ndarray
    active: np.ndarray
    refractory: np.ndarray
    boundary: np.ndarray
    signature: tuple


class TemporalCell:
    """Fixed physical constants and time/grid parameters; trainable targets.

    State masses may be arbitrary nonnegative finite measures; initial() is
    normalized. reset_deposit requires the full cubic support inside the mesh.
    No clipping, probability renormalization, or numerical Jacobian is used.
    """
    profile = "hepta.hcsn.fixed-H.ale-sg-be-fifo.cubic-reset.research.v1"

    def __init__(self, model=None, *, bins=16, dt=0.01, relaxation=5.0):
        self.model = FixedUpperModel() if model is None else model
        if not isinstance(bins, int) or isinstance(bins, bool) or bins < 4:
            raise ValueError("at least four active bins required")
        if not all(math.isfinite(v) and v > 0 for v in (dt, relaxation)):
            raise ValueError("positive finite timestep and relaxation required")
        ratio = self.model.delay/dt
        if not math.isfinite(ratio) or ratio < 1 or abs(ratio-round(ratio)) > 1e-10:
            raise ValueError("physical refractory duration must be an integer number of steps")
        self.bins, self.dt, self.relaxation = bins, dt, relaxation
        self.ages, self.alpha, self.h = round(ratio), -math.expm1(-relaxation*dt), 1/bins
        self.y = frozen((np.arange(bins)+0.5)/bins)
        self.waiting = frozen(np.exp(-self.model.discount*dt*(np.arange(self.ages)+1)))
        self.forward_solves = self.adjoint_solves = 0

    def configuration(self):
        return (self.profile, self.bins, self.dt, self.relaxation, *vars(self.model).values())

    def reset_deposit(self, boundary):
        length = self.model.upper-boundary
        if not math.isfinite(boundary) or not boundary < self.model.reset or length <= 0:
            raise ValueError("boundary must be finite and below reset")
        index = self.bins*(self.model.reset-boundary)/length-0.5
        if not 1 < index < self.bins-2:
            raise ValueError("reset cubic support must lie inside the physical interval")
        t = index-np.arange(self.bins)
        a, sign = np.abs(t), np.sign(t)
        weight, derivative = np.zeros(self.bins), np.zeros(self.bins)
        inside, outside = a < 1, (a >= 1) & (a < 2)
        weight[inside] = 2/3-a[inside]**2+a[inside]**3/2
        derivative[inside] = sign[inside]*(-2*a[inside]+1.5*a[inside]**2)
        weight[outside] = (2-a[outside])**3/6
        derivative[outside] = -sign[outside]*(2-a[outside])**2/2
        derivative *= -self.bins*(self.model.upper-self.model.reset)/length**2
        return frozen(weight), frozen(derivative)

    def state(self, boundary, active, refractory):
        a, q = frozen(active), frozen(refractory)
        if a.shape != (self.bins,) or q.shape != (self.ages,):
            raise ValueError("state shape mismatch")
        if min(float(a.min()), float(q.min())) < 0:
            raise ValueError("negative population mass")
        if not 0 < self.model.fields(boundary).cost < math.inf:
            raise ValueError("actual boundary must correspond to positive intervention cost")
        self.reset_deposit(boundary)
        return State(float(boundary), a, q)

    def initial(self, boundary):
        deposit, _ = self.reset_deposit(boundary)
        return self.state(boundary, deposit, np.zeros(self.ages))

    def generator(self, boundary, velocity):
        """Banded generator and partials holding b or velocity independent."""
        length, h = self.model.upper-boundary, self.h
        if not all(math.isfinite(v) for v in (boundary, velocity)) or length <= 0:
            raise ValueError("finite positive geometry required")
        diffusion = self.model.diffusion/length**2
        bands = np.zeros((3, 3, self.bins))
        def rate(y, sign, half=False):
            drift = (self.model.mu-velocity*(1-y))/length
            factor = 0.5 if half else 1.0
            z = sign*drift*h*factor/diffusion
            value, derivative = bernoulli(z)
            scale = diffusion/(h*h*factor)
            return np.array([scale*value, scale*(2*value-z*derivative)/length,
                             -sign*(1-y)*derivative/(length*h)])
        for j in range(self.bins-1):
            right, left = rate((j+1)*h, -1), rate((j+1)*h, 1)
            bands[:, 1, j] -= right
            bands[:, 2, j] += right
            bands[:, 1, j+1] -= left
            bands[:, 0, j+1] += left
        absorption = rate(0.0, 1, half=True)
        bands[:, 1, 0] -= absorption
        return bands, absorption

    def step(self, state, target_boundary):
        state = self.state(state.boundary, state.active, state.refractory)
        if not 0 < self.model.fields(target_boundary).cost < math.inf:
            raise ValueError("target boundary requires positive compatible cost")
        self.reset_deposit(target_boundary)
        boundary = (1-self.alpha)*state.boundary+self.alpha*target_boundary
        velocity = self.alpha*(target_boundary-state.boundary)/self.dt
        bands, absorption = self.generator(state.boundary, velocity)
        matrix = -self.dt*bands[0]
        matrix[1] += 1
        solved = solve_banded((1, 1), matrix, state.active)
        self.forward_solves += 1
        events = float(self.dt*absorption[0]*solved[0])
        deposit, deposit_b = self.reset_deposit(boundary)
        active = solved+state.refractory[0]*deposit
        refractory = np.concatenate((state.refractory[1:], [events]))
        after = self.state(boundary, active, refractory)
        residual = float(np.max(np.abs(band_apply(matrix, solved)-state.active)))
        mass_before = state.active.sum()+state.refractory.sum()
        mass_after = after.active.sum()+after.refractory.sum()
        if (residual > 2e-12*(1+np.linalg.norm(state.active, np.inf))
                or abs(mass_after-mass_before) > 2e-12*(1+abs(mass_before))):
            raise ArithmeticError("finite-volume solve failed residual or mass conservation")
        return Step(state, after, float(target_boundary), velocity, frozen(matrix),
                    frozen(bands[1]), frozen(bands[2]), frozen(absorption), frozen(solved),
                    deposit, deposit_b, events, residual, self.configuration())

    def pullback(self, step, *, boundary=0.0, active=None, refractory=None, events=0.0):
        if step.signature != self.configuration():
            raise ValueError("step belongs to a different temporal operator configuration")
        ap = frozen(np.zeros(self.bins) if active is None else active)
        aq = frozen(np.zeros(self.ages) if refractory is None else refractory)
        if ap.shape != (self.bins,) or aq.shape != (self.ages,):
            raise ValueError("cotangent shape mismatch")
        if not all(math.isfinite(v) for v in (boundary, events)):
            raise ValueError("finite scalar cotangents required")
        event_bar = events+aq[-1]
        rhs = ap.copy()
        rhs[0] += self.dt*step.absorption[0]*event_bar
        matrix = transpose_band(step.matrix)
        adjoint = solve_banded((1, 1), matrix, rhs)
        self.adjoint_solves += 1
        residual = float(np.max(np.abs(band_apply(matrix, adjoint)-rhs)))
        if residual > 2e-12*(1+np.linalg.norm(rhs, np.inf)):
            raise ArithmeticError("temporal adjoint residual exceeded tolerance")
        partials = [self.dt*(adjoint@band_apply(db, step.solved)
                    +event_bar*dc*step.solved[0])
                    for db, dc in zip((step.generator_b, step.generator_v), step.absorption[1:])]
        new_b_bar = boundary+step.before.refractory[0]*(ap@step.deposit_b)
        old_q_bar = np.concatenate(([ap@step.deposit], aq[:-1]))
        return dict(boundary=float(partials[0]+(1-self.alpha)*new_b_bar-self.alpha/self.dt*partials[1]),
                    active=adjoint, refractory=old_q_bar,
                    target_boundary=float(self.alpha*(new_b_bar+partials[1]/self.dt)),
                    adjoint_residual=residual)

    def observations(self, state):
        state = self.state(state.boundary, state.active, state.refractory)
        m, b = self.model, state.boundary
        f = m.fields(b)
        x = b+(m.upper-b)*self.y
        scale, slope, a = f.call(m.upper), f.cost_slope, f.shape_derivative
        hr, hh = f.hitting(m.reset), f.hitting(m.upper)
        amplitude = m.missing/(m.missing+m.survival*(1-hr)**2)
        values, derivatives = [], []
        for y, physical in zip(self.y, x):
            hit = f.hitting(physical)
            values.append([f.normalized_call(physical), f.risk(physical)])
            derivatives.append([
                f.normalized_call_cost_derivative(physical)*slope+(1-y)*f.call_slope(physical)/scale,
                f.risk_cost_derivative(physical)*slope+(1-y)*2*amplitude*(1-hit)*f.hitting_slope(physical)])
        values, derivatives = np.array(values).T, np.array(derivatives).T
        age_call = (self.waiting*f.value(m.reset)-f.intervention)/scale
        age_risk = 1-self.waiting+self.waiting*f.risk(m.reset)
        ages = np.array([age_call, age_risk])
        age_derivatives = np.array([
            a*(self.waiting*hr-1)/scale-age_call*a*(hh-1)/scale,
            self.waiting*f.risk_cost_derivative(m.reset)*slope])
        return Observation(frozen(values@state.active+ages@state.refractory), frozen(values),
                           frozen(ages), frozen(derivatives@state.active+age_derivatives@state.refractory),
                           self.configuration())

    def observation_pullback(self, observation, cotangent):
        if observation.signature != self.configuration():
            raise ValueError("observation belongs to a different temporal operator configuration")
        seed = frozen(cotangent)
        if seed.shape != (2,):
            raise ValueError("Call/Risk cotangent must have length two")
        return dict(boundary=float(seed@observation.boundary), active=seed@observation.active,
                    refractory=seed@observation.refractory)
