"""Positive physical-time resolvent for the R18 HCSN model.

Floating-point research reference: quadrature estimates do not bound nested
integration, special-function error, or arbitrary state projection.
"""

from dataclasses import dataclass
from functools import lru_cache
import math

from scipy.integrate import quad
from scipy.special import hyp0f1


def finite_real(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real scalar")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


@dataclass(frozen=True)
class PhysicalModel:
    beta: float
    diffusion: float
    alpha: float
    scale: float
    theta: float
    reset: float
    refractory: float

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            value = finite_real(getattr(self, name), name)
            if name == "theta":
                if not abs(value) < 1:
                    raise ValueError("theta must satisfy abs(theta) < 1")
            elif value <= 0:
                raise ValueError(f"{name} must be positive")
            object.__setattr__(self, name, value)

    def clock(self, x):
        x = finite_real(x, "active distance")
        if x < 0:
            raise ValueError("active distance must be nonnegative")
        return self.scale * (1 + self.theta * math.exp(-self.alpha * x))


class PositiveResolvent:
    """Fixed q resolvent without constructing an exponentially growing solution."""

    def __init__(self, model, q, *, epsabs=2e-12, epsrel=2e-12):
        if not isinstance(model, PhysicalModel):
            raise ValueError("PhysicalModel required")
        self.model = model
        self.q = finite_real(q, "q")
        self.epsabs = finite_real(epsabs, "epsabs")
        self.epsrel = finite_real(epsrel, "epsrel")
        if self.q <= 0 or min(self.epsabs, self.epsrel) <= 0:
            raise ValueError("q and integration tolerances must be positive")
        m = model
        self.gamma = math.sqrt(m.beta*m.beta + 4*m.diffusion*m.scale*self.q)
        self.k = -2*m.scale*self.q / (m.beta + self.gamma)
        self.decay = (m.beta + self.gamma) / (2*m.diffusion)
        self.rate = self.gamma / m.diffusion
        self.b = 1 + self.gamma / (m.diffusion*m.alpha)
        self.argument = m.scale*self.q*m.theta / (m.diffusion*m.alpha*m.alpha)
        if not all(math.isfinite(v) for v in
                   (self.gamma, self.k, self.decay, self.rate, self.b, self.argument)):
            raise ArithmeticError("resolvent coefficients are not representable")
        if self.k >= 0 or min(self.rate, self.decay) <= 0:
            raise ArithmeticError("positive decay scales are not representable")
        self._f0 = self.special(0.0)
        self.discount = math.exp(-self.q*m.refractory)
        self.log_cycle = -self.q*m.refractory + self.log_laplace(m.reset)
        self.denominator = -math.expm1(self.log_cycle)
        if not 0 < self.denominator <= 1:
            raise ArithmeticError("renewal denominator is not representable")

    def special(self, x):
        result = float(hyp0f1(self.b, self.argument*math.exp(-self.model.alpha*x)))
        if not math.isfinite(result) or result <= 0:
            raise ArithmeticError("positive 0F1 solution is not representable")
        return result

    def log_laplace(self, x):
        x = finite_real(x, "active distance")
        if x < 0:
            raise ValueError("active distance must be nonnegative")
        result = self.k*x + math.log(self.special(x)) - math.log(self._f0)
        if result > 4e-14 or not math.isfinite(result):
            raise ArithmeticError("invalid first-passage transform")
        return result

    def laplace(self, x):
        return math.exp(self.log_laplace(x))

    @lru_cache(maxsize=4096)
    def positive_integral(self, x):
        """Resolve the endpoint layer in dimensionless distance from x.

        For F(t)>=min(1,F(0)), the omitted w-tail is bounded by
        exp(-cutoff)/(rate*min(1,F(0))**2). This bounds truncation only;
        binary64 special functions and adaptive quadrature remain empirical.
        """
        x = finite_real(x, "active distance")
        if x < 0:
            raise ValueError("active distance must be nonnegative")
        if x == 0:
            return 0.0
        log_floor = min(0.0, math.log(self._f0))
        log_target = math.log(self.epsabs) - 8.0
        cutoff = max(32.0, -log_target-math.log(self.rate)-2*log_floor)
        end = min(self.rate*x, cutoff)
        if end <= 0:
            raise ArithmeticError("positive integral extent is not representable")
        panels = max(1, math.ceil(end/4.0))
        pieces = []
        for i in range(panels):
            left, right = end*i/panels, end*(i+1)/panels
            def integrand(w):
                t = max(0.0, x-w/self.rate)
                exponent = -w-2*math.log(self.special(t))-math.log(self.rate)
                return math.exp(exponent)
            value, _ = quad(integrand, left, right,
                            epsabs=self.epsabs/panels, epsrel=self.epsrel,
                            limit=200)
            pieces.append(value)
        value = math.fsum(pieces)
        if not math.isfinite(value) or value < 0:
            raise ArithmeticError("invalid positive Green integral")
        return value

    def killed_kernel(self, x, y):
        x = finite_real(x, "source distance")
        y = finite_real(y, "target distance")
        if min(x, y) < 0:
            raise ValueError("distances must be nonnegative")
        exponent = self.k*(x-y) if y <= x else -self.decay*(y-x)
        result = (self.model.clock(y) / self.model.diffusion
                  * self.special(x)*self.special(y)
                  * self.positive_integral(min(x, y))*math.exp(exponent))
        if not math.isfinite(result) or result < 0:
            raise ArithmeticError("invalid killed kernel")
        return result

    def active_kernel(self, x, y):
        return (self.killed_kernel(x, y)
                + self.laplace(x)*self.discount/self.denominator
                * self.killed_kernel(self.model.reset, y))

    def age_kernel(self, x, z):
        z = finite_real(z, "refractory age")
        if not 0 <= z < self.model.refractory:
            raise ValueError("refractory age must be in [0,h)")
        return self.laplace(x)*math.exp(-self.q*z)/self.denominator

    def killed_apply(self, x, active_readout):
        x = finite_real(x, "source distance")
        if x < 0:
            raise ValueError("source distance must be nonnegative")
        if x == 0:
            return 0.0
        # Dimensionless distances put the two exponential layers near w=0,
        # including when x is much larger than either decay length.
        left_rate = -self.k
        extent = left_rate*x
        if extent <= 0:
            raise ArithmeticError("readout integral extent is not representable")
        def left_fn(w):
            if w >= extent:
                return 0.0
            y = max(0.0, x-w/left_rate)
            return self.killed_kernel(x, y)*active_readout(y)/left_rate
        def right_fn(w):
            y = x+w/self.decay
            return self.killed_kernel(x, y)*active_readout(y)/self.decay
        left_end = extent if extent <= 32.0 else math.inf
        left, _ = quad(left_fn, 0.0, left_end, epsabs=self.epsabs,
                       epsrel=self.epsrel, limit=200)
        right, _ = quad(right_fn, 0.0, math.inf, epsabs=self.epsabs,
                        epsrel=self.epsrel, limit=200)
        result = left + right
        if not math.isfinite(result):
            raise ArithmeticError("readout integral is not finite")
        return result

    def apply_active(self, x, active_readout, age_readout):
        age, _ = quad(lambda z: math.exp(-self.q*z)*age_readout(z),
                      0.0, self.model.refractory, epsabs=self.epsabs,
                      epsrel=self.epsrel, limit=200)
        return (self.killed_apply(x, active_readout)
                + self.laplace(x)/self.denominator
                * (age + self.discount*self.killed_apply(
                    self.model.reset, active_readout)))

    def apply_age(self, z, active_readout, age_readout):
        z = finite_real(z, "refractory age")
        h = self.model.refractory
        if not 0 <= z < h:
            raise ValueError("refractory age must be in [0,h)")
        initial, _ = quad(lambda t: math.exp(-self.q*(t-z))*age_readout(t),
                          z, h, epsabs=self.epsabs, epsrel=self.epsrel, limit=200)
        return initial + math.exp(-self.q*(h-z))*self.apply_active(
            self.model.reset, active_readout, age_readout)
