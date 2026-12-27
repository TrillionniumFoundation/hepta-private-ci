"""Fixed physical upper wall: stationary fields and compatible-cost inverse.

This is a separate scalar reference model. It does not alter the fixed-L
network, its grid, or its reverse pass. All spatial inputs are physical x.
"""
from dataclasses import dataclass
import math
import mpmath as mp
from scipy.optimize import brentq


def _precise(model, argument, quantity):
    """Resolve ill-conditioned differences with checked precision convergence."""
    previous = None
    for digits in (80, 160, 320, 640, 1280):
        with mp.workdps(digits):
            mu, d, r, q, tau, upper, reset = map(mp.mpf, vars(model).values())
            root = mp.sqrt(mu*mu+4*d*r)
            p, n = ((2*r/(root+mu), -(root+mu)/(2*d)) if mu >= 0
                    else ((root-mu)/(2*d), -2*r/(root-mu)))
            def weights(length):
                denominator = -mp.expm1((n-p)*length)
                return (-mp.expm1(n*length)*mp.exp(-p*length)/denominator,
                        -mp.expm1(-p*length)/denominator)
            def curvature(length):
                a, b = weights(length)
                return -q/r*(a*p+b*n)
            if quantity == 'curvature':
                value = curvature(mp.mpf(argument))
            elif quantity == 'excess':
                arg = mp.mpf(argument)
                length = upper-reset+arg
                a, b = weights(length)
                call = q/r*(arg-a*mp.expm1(p*arg)/p-b*mp.expm1(n*arg)/n)
                difference = (q*arg+d*(curvature(upper-reset)-curvature(length)))/r
                value = -mp.expm1(-r*tau)*difference+mp.exp(-r*tau)*call
            else:
                boundary, x = map(mp.mpf, argument)
                length, y = upper-boundary, max(x-boundary, mp.mpf(0))
                a, b = weights(length)
                integral = a*mp.expm1(p*y)/p+b*mp.expm1(n*y)/n
                if quantity == 'call':
                    value = q/r*(y-integral)
                elif quantity == 'slope':
                    value = q/r*(1-a*mp.exp(p*y)-b*mp.exp(n*y))
                elif quantity == 'spatial_curvature':
                    value = -q/r*(a*p*mp.exp(p*y)+b*n*mp.exp(n*y))
                elif quantity == 'value':
                    value = q/r*x+d/r*curvature(length)-q/r*integral
                elif quantity == 'cost':
                    intervention = (q*boundary+d*curvature(length))/r
                    value = mp.expm1(-r*tau)*intervention+mp.exp(-r*tau)*q/r*(y-integral)
                elif quantity == 'deficit':
                    z = mp.exp((n-p)*length)
                    value = 1-(p*mp.exp(n*y)-n*z*mp.exp(p*y))/(p-n*z)
                else:
                    raise ValueError("unknown high-precision field")
            sign_valid = value != 0 and (value > 0 or quantity in ('value', 'cost', 'spatial_curvature'))
            if sign_valid and previous is not None and abs(value-previous) <= mp.mpf('1e-25')*abs(value):
                result = float(value)
                if math.isfinite(result) and (result != 0 or value == 0):
                    return result
                raise ArithmeticError("field value is outside binary64 range")
            previous = +value
    raise ArithmeticError("high-precision field evaluation did not converge")


@dataclass(frozen=True)
class BoundarySolution:
    boundary: float
    reset_gap: float
    db_dcost: float
    cost_residual: float


@dataclass(frozen=True)
class FixedUpperModel:
    mu: float = -0.5
    diffusion: float = 0.03125
    discount: float = 0.5
    reward: float = 1.0
    delay: float = 0.1
    upper: float = 1.75
    reset: float = 0.2

    def __post_init__(self):
        if not all(math.isfinite(v) for v in vars(self).values()):
            raise ValueError("all model parameters must be finite")
        if min(self.diffusion, self.discount, self.reward, self.delay) <= 0:
            raise ValueError("diffusion, discount, reward and delay must be positive")
        if self.reset >= self.upper:
            raise ValueError("reset must lie strictly below the fixed upper wall")

    @property
    def roots(self):
        d, r, mu = self.diffusion, self.discount, self.mu
        s = math.hypot(mu, 2 * math.sqrt(d) * math.sqrt(r))
        if mu >= 0:
            return 2 * r / (s + mu), -(s + mu) / (2 * d)
        return (s - mu) / (2 * d), -2 * r / (s - mu)

    @property
    def survival(self):
        return math.exp(-self.discount * self.delay)

    @property
    def missing(self):
        return -math.expm1(-self.discount * self.delay)

    @property
    def minimum_cost(self):
        return -self.missing * _Fields(self, self.reset).intervention

    def fields(self, boundary):
        if not math.isfinite(boundary) or boundary >= self.reset:
            raise ValueError("boundary must be finite and strictly below reset")
        return _Fields(self, boundary)

    def cost_excess_from_gap(self, gap):
        """K(R-gap)-Kmin, including the endpoint limit at gap=0."""
        if not math.isfinite(gap) or gap < 0:
            raise ValueError("reset gap must be finite and nonnegative")
        if gap == 0:
            return 0.0
        endpoint = _Fields(self, self.reset)
        p, n, length = endpoint.p, endpoint.n, endpoint.length
        # Stable change of log A over a change in interval length.
        dn = math.exp(n * length) * -math.expm1(n * gap)
        dz = math.exp((n-p) * length) * -math.expm1((n-p) * gap)
        log_ratio = (-p * gap + math.log1p(dn / -math.expm1(n * length))
                     - math.log1p(dz / -math.expm1((n-p) * length)))
        a_difference = -endpoint.a * math.expm1(log_ratio)
        q, r, d = self.reward, self.discount, self.diffusion
        first, second = q/r*gap, d*q/(r*r)*(p-n)*a_difference
        i_difference = first-second
        if (max(p, -n)*length < 1e-4
                or abs(i_difference) < 1e-5*(abs(first)+abs(second))):
            return _precise(self, gap, 'excess')
        field = _Fields(self, self.reset-gap, length+gap)
        return self.missing*i_difference+self.survival*field._call_y(gap, length)

    def solve_cost(self, cost):
        """Invert the full open compatible-cost range, including subsidies.

        The positive-cost control interpretation additionally requires cost>0.
        The endpoint policy is excluded; unrepresentable boundaries are errors.
        """
        minimum = self.minimum_cost
        excess = cost - minimum
        if not math.isfinite(cost) or not excess > 0:
            raise ValueError("cost must be finite and strictly greater than Kmin")
        upper_gap = max(self.upper-self.reset, excess*self.discount/self.reward)
        while self.cost_excess_from_gap(upper_gap) < excess:
            upper_gap *= 2
            if not math.isfinite(upper_gap):
                raise ValueError("compatible boundary exceeds floating-point range")
        gap = brentq(lambda g: self.cost_excess_from_gap(g)-excess,
                     0.0, upper_gap, xtol=5e-324, rtol=4*math.ulp(1.0), maxiter=200)
        boundary = self.reset-gap
        tolerance = 8*math.ulp(1.0)*abs(excess)+2*max(math.ulp(cost), math.ulp(minimum))
        candidates, left, right = [boundary], boundary, boundary
        for _ in range(16):
            left, right = math.nextafter(left, -math.inf), math.nextafter(right, math.inf)
            candidates.extend((left, right))
        for candidate in candidates:
            actual_gap = self.reset-candidate
            if not candidate < self.reset or not math.isfinite(actual_gap):
                continue
            residual = self.cost_excess_from_gap(actual_gap)-excess
            field = self.fields(candidate)
            if max(abs(residual), abs(field.cost-cost)) <= tolerance:
                return BoundarySolution(candidate, actual_gap, 1 / field.cost_slope, residual)
        raise ArithmeticError("rounded physical boundary cannot represent the requested cost")


class _Fields:
    def __init__(self, model, boundary, length=None):
        self.model, self.boundary = model, boundary
        self.length = model.upper-boundary if length is None else length
        self.p, self.n = p, n = model.roots
        length = self.length
        self._precision_fields = min(p, -n)*length < 1e-6 or min(p, -n)/max(p, -n) < 1e-8
        denominator = -math.expm1((n-p)*length)
        self.a = -math.expm1(n*length)*math.exp(-p*length)/denominator
        self.b = -math.expm1(-p*length)/denominator
        self.z = math.exp((n-p)*length)
        self.curvature = -model.reward/model.discount*(self.a*p+self.b*n)
        if abs(self.a*p+self.b*n) < 1e-5*(abs(self.a*p)+abs(self.b*n)):
            self.curvature = _precise(model, length, 'curvature')
        if not math.isfinite(self.curvature) or self.curvature <= 0:
            raise ArithmeticError("lower curvature is numerically unresolved")
        self.intervention = (model.reward*boundary+model.diffusion*self.curvature)/model.discount
        if self._precision_fields:
            self.intervention = _precise(model, (boundary, boundary), 'value')
        self.hprime_zero = p*n*denominator/(p-n*self.z)
        if not math.isfinite(self.intervention) or not math.isfinite(self.hprime_zero) or self.hprime_zero >= 0:
            raise ArithmeticError("stationary endpoint fields exceed binary64 resolution")
        self.shape_derivative = -self.curvature/self.hprime_zero

    def _y(self, x):
        if not math.isfinite(x) or x > self.model.upper:
            raise ValueError("physical state must be finite and no larger than upper")
        return max(x-self.boundary, 0.0)

    def _terms(self, y, upper_distance):
        p, n, length = self.p, self.n, self.length
        ap = (-math.expm1(n*length)*math.exp(-p*upper_distance)
              / -math.expm1((n-p)*length))
        bn = self.b*math.exp(n*y)
        return ap, bn

    def _call_y(self, y, upper_distance):
        p, n = self.p, self.n
        scale = self.model.reward/self.model.discount
        if max(p, -n)*y < 0.01:
            # The constant and linear terms cancel exactly at smooth pasting.
            total = self.curvature*y*y/2
            factorial = 2.0
            for j in range(2, 11):
                factorial *= j+1
                total -= scale*y*(self.a*(p*y)**j+self.b*(n*y)**j)/factorial
            return total
        ap, _ = self._terms(y, upper_distance)
        return scale*(y-ap*(-math.expm1(-p*y))/p-self.b*math.expm1(n*y)/n)

    def call(self, x):
        y = self._y(x)
        if x > self.boundary and self._precision_fields:
            return _precise(self.model, (self.boundary, x), 'call')
        return self._call_y(y, self.model.upper-x)

    def call_slope(self, x):
        y = self._y(x)
        if x <= self.boundary or x == self.model.upper:
            return 0.0
        if self._precision_fields:
            return _precise(self.model, (self.boundary, x), 'slope')
        if max(self.p, -self.n)*y < 0.01:
            total, factorial = self.curvature*y, 1.0
            for j in range(2, 11):
                factorial *= j
                total -= (self.model.reward/self.model.discount
                          * (self.a*(self.p*y)**j+self.b*(self.n*y)**j)/factorial)
            return total
        ap, bn = self._terms(y, self.model.upper-x)
        return self.model.reward/self.model.discount*(1-ap-bn)

    def call_curvature(self, x):
        y = self._y(x)
        if x < self.boundary:
            return 0.0
        if x == self.boundary:
            return self.curvature
        if self.model.mu == 0 and math.fsum((x, x, -self.model.upper, -self.boundary)) == 0:
            return 0.0
        if self._precision_fields:
            return _precise(self.model, (self.boundary, x), 'spatial_curvature')
        ap, bn = self._terms(y, self.model.upper-x)
        return -self.model.reward/self.model.discount*(self.p*ap+self.n*bn)

    def hitting(self, x):
        y = self._y(x)
        if x <= self.boundary:
            return 1.0
        return ((self.p*math.exp(self.n*y)-self.n*math.exp(self.n*self.length-self.p*(self.model.upper-x)))
                /(self.p-self.n*self.z))

    def hitting_slope(self, x):
        y = self._y(x)
        if x < self.boundary:
            return 0.0
        return (self.p*self.n*math.exp(self.n*y)*-math.expm1((self.n-self.p)*(self.model.upper-x))
                /(self.p-self.n*self.z))

    def _one_minus_hitting(self, x):
        y = self._y(x)
        if x <= self.boundary:
            return 0.0
        if self._precision_fields:
            return _precise(self.model, (self.boundary, x), 'deficit')
        scaled_expm1 = math.exp(self.n*self.length-self.p*(self.model.upper-x))*-math.expm1(-self.p*y)
        return (-self.p*math.expm1(self.n*y)+self.n*scaled_expm1)/(self.p-self.n*self.z)

    def value(self, x):
        y = self._y(x)
        if x <= self.boundary:
            return self.intervention
        if self._precision_fields:
            return _precise(self.model, (self.boundary, x), 'value')
        ap, _ = self._terms(y, self.model.upper-x)
        integral = ap*(-math.expm1(-self.p*y))/self.p+self.b*math.expm1(self.n*y)/self.n
        m = self.model
        return m.reward/m.discount*x+m.diffusion/m.discount*self.curvature-m.reward/m.discount*integral

    @property
    def cost(self):
        m = self.model
        if self._precision_fields:
            return _precise(m, (self.boundary, m.reset), 'cost')
        return -m.missing*self.intervention+m.survival*self.call(m.reset)

    @property
    def cost_slope(self):
        m = self.model
        denominator = m.missing+m.survival*self._one_minus_hitting(m.reset)
        return -self.shape_derivative*denominator

    def value_cost_derivative(self, x):
        m = self.model
        denominator = m.missing+m.survival*self._one_minus_hitting(m.reset)
        return -self.hitting(x)/denominator

    def normalized_call(self, x):
        return self.call(x)/self.call(self.model.upper)

    def normalized_call_cost_derivative(self, x):
        """Includes the varying C(H-b; H-b) normalization at fixed H."""
        m = self.model
        scale = self.call(m.upper)
        denominator = m.missing+m.survival*self._one_minus_hitting(m.reset)
        return (self._one_minus_hitting(x)-self.normalized_call(x)*self._one_minus_hitting(m.upper))/(denominator*scale)

    def risk(self, x):
        m = self.model
        h = self.hitting(x)
        gap = self._one_minus_hitting(m.reset)
        amplitude = m.missing/(m.missing+m.survival*gap*gap)
        return amplitude*h*(2-h)

    def risk_cost_derivative(self, x):
        m = self.model
        h, hreset = self.hitting(x), self.hitting(m.reset)
        gap, reset_gap = self._one_minus_hitting(x), self._one_minus_hitting(m.reset)
        risk_denominator = m.missing+m.survival*reset_gap*reset_gap
        cycle_deficit = m.missing+m.survival*reset_gap
        psi_derivative, reset_derivative = [
            0.0 if v == 0 or g == 0 else 2*g*v*self.hprime_zero/self.shape_derivative/cycle_deficit
            for v, g in [(h, gap), (hreset, reset_gap)]]
        amplitude = m.missing/risk_denominator
        amplitude_derivative = amplitude*m.survival*reset_derivative/risk_denominator
        result = amplitude_derivative*h*(2-h)+amplitude*psi_derivative
        if not math.isfinite(result):
            raise ArithmeticError("risk derivative exceeds binary64 resolution")
        return result
