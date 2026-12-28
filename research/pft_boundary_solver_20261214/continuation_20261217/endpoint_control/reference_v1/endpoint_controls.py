"""Closed-form minimum-energy controls for two declared endpoint models.

These floating-point constructions select controls under a specified model and
objective. They do not identify historical model weights or an unspecified
FBSDE boundary function. No learned model, optimizer, or training loop is used.
"""

from dataclasses import dataclass
import math

import numpy as np


class UnreachableEndpoints(ValueError):
    """The requested endpoints cannot be joined in the declared control class."""


def _horizon(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("the horizon must be finite and positive")
    return value


def _time(value, horizon):
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= horizon:
        raise ValueError("time must be inside the declared horizon")
    return value


def _vector(value):
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 1 or result.size == 0 or not np.all(np.isfinite(result)):
        raise ValueError("endpoints must be nonempty finite real vectors")
    return result.copy()


def _exprel(value):
    return 1.0 if value == 0 else math.expm1(value) / value


@dataclass(frozen=True)
class HomogeneousPath:
    """Minimize 1/2 integral ||A||_F^2 subject to h'=A h, h(0)=x,h(T)=y.

    Endpoints within 64 binary64 eps of the same or opposite direction are
    treated as collinear. Antipodal solutions use one deterministic great
    circle; mathematical nonuniqueness is retained in the `antipodal` flag.
    The all-zero endpoint pair selects A=0. A single zero endpoint is
    unreachable by finite-L2 controls. The method is a numerical reference,
    not an exact real-arithmetic decision procedure near collinearity.
    """

    x: np.ndarray
    y: np.ndarray
    horizon: float
    u0: np.ndarray
    tangent0: np.ndarray
    log_radius0: float
    radial_rate: float
    angular_rate: float
    antipodal: bool
    zero_path: bool

    @classmethod
    def from_endpoints(cls, x, y, horizon=1.0):
        x, y, horizon = _vector(x), _vector(y), _horizon(horizon)
        if x.shape != y.shape:
            raise ValueError("endpoint dimensions differ")
        r0, r1 = math.hypot(*x), math.hypot(*y)
        if not math.isfinite(r0) or not math.isfinite(r1):
            raise ValueError("endpoint norms exceed binary64 range")
        if r0 == 0 and r1 == 0:
            return cls(x, y, horizon, np.zeros_like(x), np.zeros_like(x),
                       0.0, 0.0, 0.0, False, True)
        if r0 == 0 or r1 == 0:
            raise UnreachableEndpoints("finite-L2 homogeneous flow preserves nonzero states")
        u0, u1 = x / r0, y / r1
        cosine = float(np.clip(u0 @ u1, -1.0, 1.0))
        tangent = u1 - cosine * u0
        tangent -= u0 * float(u0 @ tangent)
        sine = math.hypot(*tangent)
        antipodal = False
        if sine <= 64 * np.finfo(np.float64).eps:
            if cosine >= 0:
                angle, tangent = 0.0, np.zeros_like(x)
            else:
                if x.size == 1:
                    raise UnreachableEndpoints("a scalar homogeneous flow preserves sign")
                tangent = np.zeros_like(x)
                tangent[int(np.argmin(np.abs(u0)))] = 1.0
                tangent -= u0 * float(u0 @ tangent)
                tangent /= math.hypot(*tangent)
                angle, antipodal = math.pi, True
        else:
            tangent /= sine
            angle = math.atan2(sine, cosine)
        return cls(x, y, horizon, u0, tangent, math.log(r0),
                   (math.log(r1) - math.log(r0)) / horizon,
                   angle / horizon, antipodal, False)

    @property
    def energy(self):
        return self.horizon * (self.radial_rate**2 + self.angular_rate**2) / 2

    def frame(self, time):
        time = _time(time, self.horizon)
        angle = self.angular_rate * time
        c, s = math.cos(angle), math.sin(angle)
        return (c * self.u0 + s * self.tangent0,
                -s * self.u0 + c * self.tangent0)

    def state(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        u, _ = self.frame(time)
        return math.exp(self.log_radius0 + self.radial_rate * time) * u

    def state_derivative(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        u, v = self.frame(time)
        radius = math.exp(self.log_radius0 + self.radial_rate * time)
        return radius * (self.radial_rate * u + self.angular_rate * v)

    def control(self, time):
        u, v = self.frame(time)
        return np.outer(self.radial_rate * u + self.angular_rate * v, u)

    def costate(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        u, v = self.frame(time)
        radius = math.exp(self.log_radius0 + self.radial_rate * time)
        return -(self.radial_rate * u + self.angular_rate * v) / radius

    def flow(self, time):
        """Return F(time), applying the SAME control to every initial state."""
        time = _time(time, self.horizon)
        identity = np.eye(self.x.size)
        if self.zero_path:
            return identity
        at, bt = self.radial_rate * time, self.angular_rate * time
        if self.angular_rate == 0:
            return identity + math.expm1(at) * np.outer(self.u0, self.u0)
        c, s = math.cos(bt), math.sin(bt)
        rotation = np.array([[c, -s], [s, c]])
        triangular = np.array([[math.exp(at), bt * _exprel(at)], [0.0, 1.0]])
        basis = np.column_stack((self.u0, self.tangent0))
        return identity + basis @ (rotation @ triangular - np.eye(2)) @ basis.T


@dataclass(frozen=True)
class AffineScalarPath:
    """Minimize 1/2 integral (a^2+b^2) for h'=a h+b with real endpoints."""

    x: float
    y: float
    horizon: float
    z0: float
    speed: float

    @classmethod
    def from_endpoints(cls, x, y, horizon=1.0):
        x, y, horizon = float(x), float(y), _horizon(horizon)
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("endpoints must be finite real scalars")
        z0 = math.asinh(x)
        return cls(x, y, horizon, z0, (math.asinh(y) - z0) / horizon)

    @property
    def energy(self):
        return self.speed**2 * self.horizon / 2

    def state(self, time):
        time = _time(time, self.horizon)
        return math.sinh(self.z0 + self.speed * time)

    def state_derivative(self, time):
        time = _time(time, self.horizon)
        return self.speed * math.cosh(self.z0 + self.speed * time)

    def control(self, time):
        time = _time(time, self.horizon)
        z = self.z0 + self.speed * time
        return self.speed * math.tanh(z), self.speed / math.cosh(z)

    def costate(self, time):
        time = _time(time, self.horizon)
        return -self.speed / math.cosh(self.z0 + self.speed * time)

    def flow(self, time):
        """Return (M,c), so every initial scalar q is sent to M*q+c."""
        time = _time(time, self.horizon)
        vt = self.speed * time
        denominator = math.cosh(self.z0)
        return (math.cosh(self.z0 + vt) / denominator,
                math.sinh(vt) / denominator)


@dataclass(frozen=True)
class AffineSharedPath:
    """Minimum-energy control with a prescribed SHARED final affine flow.

    Every input q is constrained to finish at scale*q+shift. A positive scale
    is necessary for finite-L2 scalar affine dynamics. The global optimum is
    the constant-speed geodesic of the upper half-plane in coordinates
    r=1/M, q=c/M. Finite binary64 overflow/cancellation limits still apply.
    """

    scale: float
    shift: float
    horizon: float
    distance: float
    gamma: float

    @classmethod
    def from_flow(cls, scale, shift, horizon=1.0):
        scale, shift, horizon = float(scale), float(shift), _horizon(horizon)
        if not math.isfinite(scale) or not math.isfinite(shift):
            raise ValueError("the final flow must be finite")
        if scale <= 0:
            raise UnreachableEndpoints("a scalar affine flow has a positive scale")
        distance = 2*math.asinh(math.hypot(scale-1,shift)/(2*math.sqrt(scale)))
        gamma = (1+shift*shift-scale*scale)/(2*scale)
        if not math.isfinite(distance) or not math.isfinite(gamma):
            raise ValueError("flow coefficients exceed the reference arithmetic range")
        return cls(scale,shift,horizon,distance,gamma)

    @property
    def energy(self):
        return self.distance**2/(2*self.horizon)

    def flow(self,time):
        time = _time(time,self.horizon)
        if self.distance == 0:
            return 1.0,0.0
        sd = self.distance*time/self.horizon
        k = math.sinh(sd)/math.sinh(self.distance)
        return math.cosh(sd)-self.gamma*k,self.shift*k

    def flow_derivative(self,time):
        time = _time(time,self.horizon)
        if self.distance == 0:
            return 0.0,0.0
        speed = self.distance/self.horizon
        sd = speed*time
        kdot = speed*math.cosh(sd)/math.sinh(self.distance)
        return speed*math.sinh(sd)-self.gamma*kdot,self.shift*kdot

    def control(self,time):
        m,_ = self.flow(time)
        mdot,_ = self.flow_derivative(time)
        if m <= 0:
            raise ArithmeticError("positive scale lost to floating-point cancellation")
        if self.distance == 0:
            return 0.0,0.0
        return (mdot/m,self.shift*self.distance/
                (self.horizon*math.sinh(self.distance)*m))
