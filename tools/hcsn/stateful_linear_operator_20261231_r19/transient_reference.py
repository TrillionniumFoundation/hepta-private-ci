"""R19 constant-clock full-state transient law: binary64 research reference.

Implements EXACT_TRANSIENT_KERNEL_ZH.md, including deterministic age atoms.
The finite sum is exact in real arithmetic; floating error is not uniformly
bounded over all parameters. No time stepping or phase replacement.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import sys
from scipy.special import erfcx, ndtr


def real(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real scalar")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


@dataclass(frozen=True)
class ConstantClockModel:
    beta: float
    diffusion: float
    scale: float
    reset: float
    refractory: float

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            value = real(getattr(self,name),name)
            if name != "beta" and value <= 0:
                raise ValueError(f"{name} must be positive")
            object.__setattr__(self,name,value)
        if (not math.isfinite(self.drift) or not math.isfinite(self.variance_rate)
                or self.variance_rate <= 0):
            raise ArithmeticError("physical coefficients are not representable")
        if self.variance_rate < sys.float_info.min:
            raise ArithmeticError("subnormal physical diffusion is outside this binary64 reference")

    @property
    def drift(self):
        return self.beta/self.scale

    @property
    def variance_rate(self):
        return self.diffusion/self.scale


def gaussian(time, displacement, nu):
    sigma = math.sqrt(2*nu*time)
    if not 0 < sigma < math.inf:
        raise ArithmeticError("Gaussian scale is not representable")
    z = displacement/sigma
    result = math.exp(-0.5*z*z)/(math.sqrt(2*math.pi)*sigma)
    if not math.isfinite(result):
        raise ArithmeticError("Gaussian density is not representable")
    return result


def passage_cdf(model, distance, time):
    """Defective CDF when beta < 0; never forms a growing exponential."""
    distance,time = real(distance,"distance"),real(time,"time")
    if distance <= 0:
        raise ValueError("distance must be positive")
    if time <= 0:
        return 0.0
    m,nu = model.drift,model.variance_rate
    sigma = math.sqrt(2*nu*time)
    if not 0 < sigma < math.inf or not math.isfinite(m*time):
        raise ArithmeticError("first-passage scale is not representable")
    z = (m*time-distance)/sigma
    if m >= 0:
        tail = 0.5*math.exp(-0.5*z*z)*erfcx((m*time+distance)/(math.sqrt(2)*sigma))
    else:
        tail = math.exp(m*distance/nu)*ndtr(-(m*time+distance)/sigma)
    result = float(ndtr(z)+tail)
    if not math.isfinite(result) or not 0 <= result <= 1+8e-16:
        raise ArithmeticError("invalid first-passage probability")
    return min(1.0,result)


def passage_density(model, distance, time):
    distance,time = real(distance,"distance"),real(time,"time")
    if distance <= 0:
        raise ValueError("distance must be positive")
    if time <= 0:
        return 0.0
    sigma = math.sqrt(2*model.variance_rate*time)
    if not 0 < sigma < math.inf or not math.isfinite(model.drift*time):
        raise ArithmeticError("first-passage scale is not representable")
    z = (distance-model.drift*time)/sigma
    result = math.exp(math.log(distance)-math.log(time)-math.log(sigma)
                      -0.5*math.log(2*math.pi)-0.5*z*z)
    if not math.isfinite(result):
        raise ArithmeticError("first-passage density is not representable")
    return result


class TransientLaw:
    """Full terminal law and event counts for one active or existing-age state.

    'active' requires coordinate > 0; 'refractory' requires 0 <= age < h.
    A boundary input must be represented as refractory age zero; its time-zero
    event is outside the new counting window. At deterministic exit, the state
    is the post-reset active atom. max_terms is an admission limit, never a
    truncation of an admitted sum.
    """

    def __init__(self, model, state_kind, coordinate, time, *, max_terms=4096):
        if not isinstance(model,ConstantClockModel):
            raise ValueError("ConstantClockModel required")
        coordinate,time = real(coordinate,"coordinate"),real(time,"time")
        if time < 0:
            raise ValueError("time must be nonnegative")
        if type(max_terms) is not int or not 1 <= max_terms <= 65536:
            raise ValueError("max_terms must be an integer in [1,65536]")
        self.model,self.atoms = model,[]
        self._refractory_exact = Fraction.from_float(model.refractory)
        self._elapsed_exact = Fraction.from_float(time)
        if state_kind == "active":
            if coordinate <= 0:
                raise ValueError("active coordinate must be positive; use refractory age 0")
            self.x,self.time = coordinate,time
            if time == 0:
                self.atoms = [{"kind":"active","coordinate":coordinate,"mass":1.0}]
        elif state_kind == "refractory":
            if not 0 <= coordinate < model.refractory:
                raise ValueError("age must be in [0,h)")
            physical_elapsed = (Fraction.from_float(time) -
                self._refractory_exact + Fraction.from_float(coordinate))
            self._elapsed_exact = max(Fraction(0),physical_elapsed)
            self.x,self.time = model.reset,float(self._elapsed_exact)
            if physical_elapsed < 0:
                new_age = coordinate+time
                if new_age >= model.refractory:
                    raise ArithmeticError("remaining refractory age is not representable")
                self.atoms = [{"kind":"refractory","coordinate":new_age,"mass":1.0}]
            elif physical_elapsed == 0:
                self.atoms = [{"kind":"active","coordinate":model.reset,"mass":1.0}]
            elif self.time <= 0:
                raise ArithmeticError("positive active duration after refractory exit is not representable")
        else:
            raise ValueError("state_kind must be active or refractory")
        ratio = self._elapsed_exact/self._refractory_exact
        if ratio >= max_terms:
            raise ValueError("complete renewal sum exceeds max_terms")
        self.terms = 0 if self.atoms else ratio.numerator//ratio.denominator+1
        if not math.isfinite(self.x+self.terms*model.reset):
            raise ArithmeticError("renewal distance is not representable")

    def _remaining_time(self, number, age=0.0):
        """Round once after exact physical waits and target-age subtraction."""
        if type(number) is not int or not 0 <= number < self.terms:
            raise ValueError("remaining-time layer must be an admitted nonnegative integer")
        age = real(age,"target age")
        if not 0 <= age <= self.model.refractory:
            raise ValueError("target age must lie in [0,h]")
        return float(self._elapsed_exact-number*self._refractory_exact
                     -Fraction.from_float(age))

    def reset_density(self, number, target):
        if type(number) is not int or number < 0:
            raise ValueError("reset number must be a nonnegative integer")
        target = real(target,"active target")
        if target < 0:
            raise ValueError("active target must be nonnegative")
        if self.atoms or number >= self.terms or target == 0:
            return 0.0
        m,nu,a = self.model.drift,self.model.variance_rate,self.model.reset
        time = self._remaining_time(number)
        if time <= 0:
            return 0.0
        if number == 0:
            return gaussian(time,target-self.x+m*time,nu)*-math.expm1(-self.x*target/(nu*time))
        d = self.x+(number-1)*a
        if target <= a:
            base = gaussian(time,target-d-a+m*time,nu)
            correction = -math.expm1(-(d+a)*target/(nu*time))
        else:
            if m >= 0:
                base = math.exp(-m*(target-a)/nu)*gaussian(time,d+target-a-m*time,nu)
            else:
                base = math.exp(m*d/nu)*gaussian(time,d+target-a+m*time,nu)
            correction = -math.expm1(-a*(d+target)/(nu*time))
        return base*correction

    def active_density(self, target):
        self.reset_density(0,target)
        return math.fsum(self.reset_density(n,target) for n in range(self.terms))

    def age_density(self, age):
        age = real(age,"target age")
        if not 0 <= age < self.model.refractory:
            raise ValueError("target age must be in [0,h)")
        return math.fsum(passage_density(self.model,self.x+n*self.model.reset,
            self._remaining_time(n,age)) for n in range(self.terms))

    def active_mass(self):
        if self.atoms:
            return float(self.atoms[0]["kind"] == "active")
        m,x = self.model,self.x
        parts = [1-passage_cdf(m,x,self._remaining_time(0))]
        for n in range(1,self.terms):
            d,remaining = x+(n-1)*m.reset,self._remaining_time(n)
            parts.append(passage_cdf(m,d,remaining)-passage_cdf(m,d+m.reset,remaining))
        return math.fsum(parts)

    def age_mass(self, lower=0.0, upper=None):
        upper = self.model.refractory if upper is None else real(upper,"upper age")
        lower = real(lower,"lower age")
        if not 0 <= lower <= upper <= self.model.refractory:
            raise ValueError("age interval must lie in [0,h]")
        if self.atoms:
            atom = self.atoms[0]
            return float(atom["kind"] == "refractory" and lower <= atom["coordinate"] < upper)
        m = self.model
        return math.fsum(passage_cdf(m,self.x+n*m.reset,self._remaining_time(n,lower))
            -passage_cdf(m,self.x+n*m.reset,self._remaining_time(n,upper))
            for n in range(self.terms))

    def count_tail(self, number):
        if type(number) is not int or number < 1:
            raise ValueError("event number must be a positive integer")
        if self.atoms or number > self.terms:
            return 0.0
        m = self.model
        return passage_cdf(m,self.x+(number-1)*m.reset,self._remaining_time(number-1))

    def count_moments(self):
        tails = [self.count_tail(n) for n in range(1,self.terms+1)]
        return {"mean":math.fsum(tails),
                "second_moment":math.fsum((2*n-1)*p for n,p in enumerate(tails,1))}
