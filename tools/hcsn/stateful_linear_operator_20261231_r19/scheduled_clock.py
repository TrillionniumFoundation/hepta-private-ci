"""Bounded quadrature reference for a predetermined activity clock.

The physical refractory age advances at unit physical speed. Quadrature error
estimates are diagnostics, not outward enclosures of the complete nested law.
"""

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import math
import sys

from scipy.integrate import quad
import transient_reference as core


@dataclass(frozen=True)
class Schedule:
    starts: tuple
    rates: tuple

    def __post_init__(self):
        if type(self.starts) not in (tuple, list) or type(self.rates) not in (tuple, list):
            raise ValueError("finite tuple/list schedule required")
        if not 1 <= len(self.starts) <= 8 or len(self.starts) != len(self.rates):
            raise ValueError("one to eight matched schedule segments required")
        starts = tuple(core.real(x, "schedule start") for x in self.starts)
        rates = tuple(core.real(x, "schedule rate") for x in self.rates)
        if not 1 <= len(starts) <= 8 or len(starts) != len(rates):
            raise ValueError("one to eight matched schedule segments required")
        if starts[0] != 0 or any(b <= a for a, b in zip(starts, starts[1:])):
            raise ValueError("schedule starts must begin at zero and increase")
        if any(r <= 0 for r in rates):
            raise ValueError("positive schedule rates required")
        object.__setattr__(self, "starts", starts)
        object.__setattr__(self, "rates", rates)

    def rate(self, time):
        time = core.real(time, "absolute time")
        if time < 0:
            raise ValueError("nonnegative absolute time required")
        return self.rates[bisect_right(self.starts, time) - 1]

    def elapsed(self, start, end):
        start, end = core.real(start, "clock start"), core.real(end, "clock end")
        if not 0 <= start <= end:
            raise ValueError("ordered nonnegative clock endpoints required")
        if start == end:
            return 0.0
        cuts = [start] + [x for x in self.starts if start < x < end] + [end]
        value = math.fsum(self.rate(a) * (b-a) for a, b in zip(cuts, cuts[1:]))
        if not 0 < value < math.inf:
            raise ArithmeticError("positive operational elapsed is not representable")
        return value

    def window(self, start, duration):
        """Translate only the requested window without forming start+duration."""
        origin, horizon = Fraction.from_float(start), Fraction.from_float(duration)
        starts, rates = [0.0], [self.rate(start)]
        for boundary, rate in zip(self.starts, self.rates):
            delta = Fraction.from_float(boundary)-origin
            if 0 < delta <= horizon:
                shifted = float(delta)
                if Fraction.from_float(shifted) != delta:
                    raise ArithmeticError("translated schedule boundary is not exactly representable")
                starts.append(shifted)
                rates.append(rate)
        return Schedule(tuple(starts), tuple(rates))


class ScheduledLaw:
    """One point initial state; all queries share a finite evaluation budget."""

    def __init__(self, model, schedule, state_kind, coordinate, time, *, start=0.0,
                 max_events=8, max_evaluations=250000):
        if not isinstance(model, core.ConstantClockModel) or model.scale != 1:
            raise ValueError("unit-scale R19 model required; rates belong to schedule")
        if not isinstance(schedule, Schedule):
            raise ValueError("Schedule required")
        for rate in schedule.rates:
            physical_diffusion, physical_drift = model.diffusion*rate, model.beta*rate
            if (not math.isfinite(physical_drift) or not math.isfinite(physical_diffusion)
                    or physical_diffusion < sys.float_info.min):
                raise ArithmeticError("physical scheduled coefficients are outside the binary64 domain")
        if type(max_events) is not int or not 1 <= max_events <= 8:
            raise ValueError("max_events must be an integer in [1,8]")
        if type(max_evaluations) is not int or not 1 <= max_evaluations <= 2000000:
            raise ValueError("max_evaluations must be an integer in [1,2000000]")
        start, time = core.real(start, "start"), core.real(time, "time")
        coordinate = core.real(coordinate, "coordinate")
        if start < 0 or time < 0:
            raise ValueError("finite nonnegative start and duration required")
        self.absolute_start, self.duration, self.original_schedule = start, time, schedule
        schedule = schedule.window(start, time)
        start, end = 0.0, time
        self.model, self.schedule, self.start, self.end = model, schedule, start, end
        self.atoms, self.max_evaluations = [], max_evaluations
        self.stats = dict(quadratures_entered=0, integrand_evaluations=0,
                          quadratures_completed=0, maximum_local_error_estimate=0.0)
        if state_kind == "active":
            if coordinate <= 0:
                raise ValueError("positive active coordinate required")
            self.activation, self.position = start, coordinate
            if time == 0:
                self.atoms = [dict(kind="active", coordinate=coordinate, mass=1.0)]
        elif state_kind == "refractory":
            if not 0 <= coordinate < model.refractory:
                raise ValueError("age must be in [0,h)")
            remaining = model.refractory-coordinate
            # Classify physical release from the exact stored input values;
            # rounded subtraction must not manufacture an exact-exit atom.
            physical_elapsed = (Fraction.from_float(time) -
                (Fraction.from_float(model.refractory)-Fraction.from_float(coordinate)))
            self.activation, self.position = start+remaining, model.reset
            if not math.isfinite(self.activation) or self.activation <= start:
                raise ArithmeticError("remaining refractory duration is not representable")
            if physical_elapsed < 0:
                age = coordinate+time
                if age >= model.refractory:
                    raise ArithmeticError("remaining refractory age is not representable")
                self.atoms = [dict(kind="refractory", coordinate=age, mass=1.0)]
            elif physical_elapsed == 0:
                self.atoms = [dict(kind="active", coordinate=model.reset, mass=1.0)]
            elif end <= self.activation:
                raise ArithmeticError("post-release elapsed is not representable")
        else:
            raise ValueError("state_kind must be active or refractory")
        ratio = max(0.0, end-self.activation)/model.refractory
        if not math.isfinite(ratio) or ratio >= max_events:
            raise ValueError("complete renewal expansion exceeds max_events")
        self.terms = 0 if self.atoms else math.floor(ratio)+1
        self.epsabs = self.epsrel = 2e-10

    def _integrate(self, function, lower, upper):
        if lower >= upper:
            return 0.0
        h = self.model.refractory
        knots = [b+n*h for b in self.schedule.starts for n in range(-self.terms, self.terms+1)]
        knots += [self.activation+n*h for n in range(self.terms+1)]
        points = sorted({x for x in knots if lower < x < upper})
        self.stats["quadratures_entered"] += 1

        def counted(value):
            if self.stats["integrand_evaluations"] >= self.max_evaluations:
                raise ValueError("integrand evaluation budget exceeded")
            self.stats["integrand_evaluations"] += 1
            result = function(value)
            if not math.isfinite(result) or result < 0:
                raise ArithmeticError("invalid nonnegative integration kernel")
            return result

        answer = quad(counted, lower, upper, points=points, limit=256,
                      epsabs=self.epsabs, epsrel=self.epsrel, full_output=1)
        if len(answer) != 3:
            raise ArithmeticError("quadrature did not converge: " + str(answer[3]))
        value, error, _ = answer
        if not math.isfinite(value) or not math.isfinite(error) or value < 0:
            raise ArithmeticError("invalid quadrature result")
        self.stats["quadratures_completed"] += 1
        self.stats["maximum_local_error_estimate"] = max(
            self.stats["maximum_local_error_estimate"], error)
        return value

    def _q(self, number, time):
        h = self.model.refractory
        if self.atoms or number > self.terms or time <= self.activation+(number-1)*h:
            return 0.0
        rho = self.schedule.rate(time)
        if number == 1:
            result = rho*core.passage_density(self.model, self.position,
                                             self.schedule.elapsed(self.activation, time))
            if not math.isfinite(result):
                raise ArithmeticError("scheduled first-passage density is not representable")
            return result
        return self._integrate(lambda u: self._q(number-1, u)*rho*
            core.passage_density(self.model, self.model.reset,
                                 self.schedule.elapsed(u+h, time)), self.activation, time-h)

    def _killed(self, position, start, target):
        if target == 0:
            return 0.0
        elapsed = self.schedule.elapsed(start, self.end)
        return core.gaussian(elapsed, target-position+self.model.beta*elapsed,
                             self.model.diffusion)*-math.expm1(
                                 -position*target/(self.model.diffusion*elapsed))

    def event_density(self, number):
        if type(number) is not int or number < 1:
            raise ValueError("positive integer event number required")
        return self._q(number, self.end)

    def count_tail(self, number):
        if type(number) is not int or number < 1:
            raise ValueError("positive integer event number required")
        if self.atoms or number > self.terms:
            return 0.0
        if number == 1:
            return core.passage_cdf(self.model, self.position,
                                   self.schedule.elapsed(self.activation, self.end))
        return self._integrate(lambda u: self._q(number-1, u)*
            core.passage_cdf(self.model, self.model.reset,
                self.schedule.elapsed(u+self.model.refractory, self.end)),
            self.activation, self.end-self.model.refractory)

    def count_moments(self):
        tails = [self.count_tail(n) for n in range(1, self.terms+1)]
        return dict(mean=math.fsum(tails),
                    second_moment=math.fsum((2*n-1)*v for n, v in enumerate(tails, 1)))

    def active_density(self, target):
        target = core.real(target, "active target")
        if target < 0:
            raise ValueError("nonnegative active target required")
        if self.atoms or target == 0:
            return 0.0
        parts = [self._killed(self.position, self.activation, target)]
        for number in range(1, self.terms):
            parts.append(self._integrate(lambda u: self._q(number, u)*
                self._killed(self.model.reset, u+self.model.refractory, target),
                self.activation, self.end-self.model.refractory))
        return math.fsum(parts)

    def age_density(self, age):
        age = core.real(age, "target age")
        if not 0 <= age < self.model.refractory:
            raise ValueError("target age must be in [0,h)")
        return math.fsum(self._q(n, self.end-age) for n in range(1, self.terms+1))

    def active_mass(self):
        if self.atoms:
            return float(self.atoms[0]["kind"] == "active")
        parts = [1-core.passage_cdf(self.model, self.position,
                                  self.schedule.elapsed(self.activation, self.end))]
        for n in range(1, self.terms):
            parts.append(self._integrate(lambda u: self._q(n, u)*
                (1-core.passage_cdf(self.model, self.model.reset,
                   self.schedule.elapsed(u+self.model.refractory, self.end))),
                self.activation, self.end-self.model.refractory))
        return math.fsum(parts)

    def age_mass(self):
        if self.atoms:
            return float(self.atoms[0]["kind"] == "refractory")
        lower = max(self.activation, self.end-self.model.refractory)

        def window_probability(position, release):
            upper_probability = core.passage_cdf(self.model, position,
                self.schedule.elapsed(release, self.end))
            lower_probability = (core.passage_cdf(self.model, position,
                self.schedule.elapsed(release, lower)) if release < lower else 0.0)
            value = upper_probability-lower_probability
            if value < 0:
                raise ArithmeticError("negative first-passage window probability")
            return value

        parts = [window_probability(self.position, self.activation)]
        for n in range(2, self.terms+1):
            parts.append(self._integrate(lambda u: self._q(n-1, u)*
                window_probability(self.model.reset, u+self.model.refractory),
                self.activation, self.end-self.model.refractory))
        return math.fsum(parts)
