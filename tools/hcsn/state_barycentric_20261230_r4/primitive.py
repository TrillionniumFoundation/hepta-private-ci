"""Strict moment and derivative ranges for the frozen barycentric panel.

No primitive is evaluated at import. The old, fixed Gaussian/first-passage
implementation is reused without extending its callable parameter box.
"""
from contextlib import contextmanager
from fractions import Fraction as F
import math
import time

import mpmath as mp

from ..state_projection_20261230_r3 import primitive as old

SIGMA, RESET, REFRACTORY, TMAX = old.SIGMA, old.RESET, old.REFRACTORY, old.TMAX
MU_VALUES = old.MU_VALUES
MIN_TIME = old.MIN_TIME
Gaussian = old.Gaussian
RANGE_KINDS = frozenset(("density_endpoint", "moment_range",
    "activity_derivative_term", "age_derivative_subinterval"))
RANGE_LIMIT = 400000
COUNT_LIMIT = 39
fraction_interval, ends, float_bounds = old.fraction_interval, old.ends, old.float_bounds
probability_interval = old.probability_interval


class Budget(old.Budget):
    def __init__(self):
        super().__init__(seconds=180., gaussian_limit=400000)
        self.range_requests = 0

    @contextmanager
    def scope(self, kind, **metadata):
        event = {"id": len(self.events), "kind": kind, "status": "started",
            "started_seconds": time.perf_counter()-self.started, **metadata}
        self.events.append(event)
        blocked = (time.perf_counter()-self.started >= self.seconds
            or (kind == "gaussian" and self.counts.get(kind, 0) >= self.limit)
            or (kind in RANGE_KINDS and self.range_requests >= RANGE_LIMIT)
            or (kind == "count_value" and self.counts.get(kind, 0) >= COUNT_LIMIT))
        if blocked:
            self.blocked += 1
            event.update(status="rejected_before_work", error="Frozen budget exhausted")
            raise TimeoutError("Frozen budget exhausted; no extra work admitted")
        self.counts[kind] = self.counts.get(kind, 0)+1
        if kind in RANGE_KINDS:
            self.range_requests += 1
        begin = time.perf_counter()
        try:
            yield event
            event["status"] = "completed"
        except Exception as error:
            event.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            event["seconds"] = time.perf_counter()-begin

    def receipt(self):
        result = super().receipt()
        result.update(range_requests=self.range_requests, range_limit=RANGE_LIMIT,
                      count_value_limit=COUNT_LIMIT)
        return result


def enclosure(value, lower, upper):
    """Intersect with proved bounds, never silently clip a point estimate."""
    lo, hi = ends(value)
    low = max(lo, ends(lower)[0])
    high = min(hi, ends(upper)[1])
    if (not mp.isfinite(low) or not mp.isfinite(high) or low > high):
        raise ArithmeticError("Range intersection is empty or nonfinite")
    return mp.iv.mpf([low, high])


def nonnegative(value, upper):
    return enclosure(value, mp.iv.mpf(0), upper)


def abs_upper(value):
    low, high = ends(value)
    if not mp.isfinite(low) or not mp.isfinite(high) or low > high:
        raise ArithmeticError("Finite interval required")
    return max(abs(low), abs(high))


def upper_point(value):
    high = ends(value)[1]
    if not mp.isfinite(high) or high < 0:
        raise ArithmeticError("Finite nonnegative upper bound required")
    return mp.iv.mpf(high)


class Ranges:
    def __init__(self, mu, gaussian, budget):
        if not isinstance(mu, F) or mu not in MU_VALUES:
            raise ValueError("Only the three frozen exact-rational drifts")
        self.mu, self.gaussian, self.budget = mu, gaussian, budget
        self.drift, self.sigma = fraction_interval(mu), fraction_interval(SIGMA)
        self.density_cache = {}
        self.density_evaluations = self.density_cache_hits = 0

    def density(self, argument):
        with self.budget.scope("density_endpoint") as event:
            lo, hi = ends(argument)
            if not mp.isfinite(lo) or not mp.isfinite(hi) or lo > hi:
                raise ValueError("Finite density argument interval required")
            event["argument_f64_enclosure"] = list(float_bounds(argument))
            key = argument._mpi_
            if key in self.density_cache:
                value = self.density_cache[key]
                self.density_cache_hits += 1
                event["cache_hit"] = True
            else:
                value = mp.iv.exp(-argument*argument/2)/mp.iv.sqrt(2*mp.iv.pi)
                self.density_cache[key] = value
                self.density_evaluations += 1
                event["cache_hit"] = False
            event["enclosure"] = list(float_bounds(value))
            return value

    def endpoint(self, edge, mean, scale):
        z = (fraction_interval(edge)-mean)/scale
        return {"z": z, "cdf": self.gaussian.cdf(z), "density": self.density(z)}

    def moments(self, left, right, means, scale, factor, positive, image):
        with self.budget.scope("moment_range", left=str(left), right=str(right)):
            if not F(0) <= left < right <= F(4):
                raise ValueError("Positive finite state intervals only")
            def normal(mean, pair):
                a, b = pair
                zeroth = b["cdf"]-a["cdf"]
                difference = a["density"]-b["density"]
                first = mean*zeroth+scale*difference
                second = ((mean*mean+scale*scale)*zeroth+2*mean*scale*difference
                    +scale*scale*(a["z"]*a["density"]-b["z"]*b["density"]))
                return zeroth, first, second
            p, m = normal(means[0], positive), normal(means[1], image)
            h0 = probability_interval(p[0]-factor*m[0])
            l, r = fraction_interval(left), fraction_interval(right)
            h1 = enclosure(p[1]-factor*m[1], l*h0, r*h0)
            h2 = enclosure(p[2]-factor*m[2], l*l*h0, r*r*h0)
            return h0, h1, h2

    def hit_moment(self, distance, duration, A, B, density):
        with self.budget.scope("moment_range", kind_detail="hit_time",
                               distance=str(distance), duration=str(duration)):
            if not (isinstance(distance, F) and F(0) < distance <= F(4)
                    and isinstance(duration,F) and duration in (F(1,20), F(1,40))):
                raise ValueError("Frozen positive distance and step only")
            x, t = fraction_interval(distance), fraction_interval(duration)
            hit = probability_interval(A+B)
            if self.mu:
                moment = x/self.drift*(B-A)
            else:
                moment = 2*x*mp.iv.sqrt(t)/self.sigma*density-x*x/self.sigma**2*hit
            moment = nonnegative(moment, t*hit)
            r0 = probability_interval(moment/t)
            r1 = probability_interval(hit-moment/t)
            # These contain exactly equal quantities under the integral identity.
            if ends((r0+r1)-hit)[0] > 0 or ends((r0+r1)-hit)[1] < 0:
                raise ArithmeticError("Hit mass identity not enclosed")
            age_difference = t*r1-(t*hit-moment)
            if not ends(age_difference)[0] <= 0 <= ends(age_difference)[1]:
                raise ArithmeticError("Hit age moment identity not enclosed")
            return hit, moment, r0, r1

    def activity_term(self, left, right, duration):
        """One-sided d=0 is admitted for bounds, never as a fresh state."""
        with self.budget.scope("activity_derivative_term",
                left=str(left), right=str(right), duration=str(duration)):
            if (not all(isinstance(v,F) for v in (left,right,duration))
                    or not F(0) <= left <= right <= old.MAX_DISTANCE
                    or not MIN_TIME <= duration <= TMAX):
                raise ValueError("Declared derivative-range domain")
            d = mp.iv.mpf([ends(fraction_interval(left))[0],
                           ends(fraction_interval(right))[1]])
            t = fraction_interval(duration)
            scale = self.sigma*mp.iv.sqrt(t)
            z = (d+self.drift*t)/scale
            zlo, zhi = ends(z)
            nearest = zlo if zlo > 0 else -zhi if zhi < 0 else mp.mpf(0)
            density_max = upper_point(self.density(mp.iv.mpf(nearest)))
            if left >= self.mu*duration:
                bmax = upper_point(mp.iv.exp(-mp.iv.mpf(nearest)**2/2)/2)
            else:
                bmax = mp.iv.mpf(1)
            c = self.drift*t/scale
            candidates = [mp.iv.mpf(zlo), mp.iv.mpf(zhi)]
            root = mp.iv.sqrt(c*c+4)
            for candidate in ((-c-root)/2, (-c+root)/2):
                low, high = ends(candidate)
                if not (high < zlo or low > zhi):
                    candidates.append(candidate)
            maximum = max(abs_upper(scale*(candidate+c)*self.density(candidate))
                          for candidate in candidates)
            kappa = 2*self.drift/self.sigma**2
            first = 2*density_max/scale+mp.iv.mpf(abs_upper(kappa))*bmax
            second = 2*mp.iv.mpf(maximum)/(self.sigma**3*t*mp.iv.sqrt(t))+kappa*kappa*bmax
            return upper_point(first), upper_point(second)

    def activity(self, left, right, duration):
        if (not all(isinstance(v,F) for v in (left,right,duration))
                or not F(0)<=left<=right<=F(4) or not F(0)<=duration<=TMAX
                or (duration/MIN_TIME).denominator!=1):
            raise ValueError("Frozen spatial/time grid for activity derivative bounds")
        if duration == 0:
            return mp.iv.mpf(0), mp.iv.mpf(0)
        first = second = mp.iv.mpf(0)
        index = 0
        while duration-index*REFRACTORY > 0:
            u = duration-index*REFRACTORY
            a, b = self.activity_term(left+index*RESET, right+index*RESET, u)
            first, second = first+a, second+b
            index += 1
        return upper_point(first), upper_point(second)

    def _age_subinterval(self, distance, left, right):
        with self.budget.scope("age_derivative_subinterval",
                distance=str(distance), left=str(left), right=str(right)):
            if (not all(isinstance(v,F) for v in (distance,left,right))
                    or not F(0)<=left<=right<=TMAX or not F(0)<distance<=old.MAX_DISTANCE):
                raise ValueError("Positive distance and nonnegative time bounds")
            if right == 0:
                return mp.iv.mpf(0)
            A = distance*distance/(2*SIGMA*SIGMA)
            B = self.mu*self.mu/(2*SIGMA*SIGMA)
            a, b = fraction_interval(A), fraction_interval(B)
            d = fraction_interval(distance)
            factor = d*mp.iv.exp(-self.drift*d/self.sigma**2)/(self.sigma*mp.iv.sqrt(2*mp.iv.pi))
            def envelope(power, integer):
                point = min(right, max(left, A/power))
                if point <= 0:
                    raise ArithmeticError("Positive envelope maximum required")
                u = fraction_interval(point)
                return mp.iv.exp(-a/u)/(u**integer*mp.iv.sqrt(u))
            bound = factor*mp.iv.exp(-b*fraction_interval(left))*(
                a*envelope(F(7,2),3)+(mp.iv.mpf(3)/2)*envelope(F(5,2),2)
                +b*envelope(F(3,2),1))
            high = ends(bound)[1]
            if left > 0:
                u = mp.iv.mpf([ends(fraction_interval(left))[0],
                               ends(fraction_interval(right))[1]])
                f = factor*mp.iv.exp(-a/u-b*u)/(u*mp.iv.sqrt(u))
                direct = f*(-mp.iv.mpf(3)/(2*u)+a/(u*u)-b)
                high = min(high, abs_upper(direct))
            return upper_point(mp.iv.mpf(high))

    def age(self, duration, step):
        if (not isinstance(duration,F) or not isinstance(step,F)
                or step not in (F(1,20),F(1,40)) or not F(0)<=duration<=TMAX
                or (duration/MIN_TIME).denominator!=1):
            raise ValueError("Frozen time grid for age derivative bounds")
        left, right = max(F(0),duration-REFRACTORY), max(F(0),duration-REFRACTORY+step)
        if right == 0:
            return mp.iv.mpf(0)
        total = mp.iv.mpf(0)
        index = 0
        while right-index*REFRACTORY > 0:
            lo, hi = max(F(0),left-index*REFRACTORY), right-index*REFRACTORY
            distance = (index+1)*RESET
            maxima = []
            for part in range(8):
                a = lo+(hi-lo)*F(part,8)
                b = lo+(hi-lo)*F(part+1,8)
                maxima.append(ends(self._age_subinterval(distance,a,b))[1])
            total += mp.iv.mpf(max(maxima))
            index += 1
        return upper_point(total)

    def receipt(self):
        return {"density_evaluations": self.density_evaluations,
                "density_cache_hits": self.density_cache_hits}
