"""Constant-coefficient event-time reset law and deterministic verification.

The analytic law resets at every true first passage and evolves for the remaining
time. It is a separate candidate law, not a reinterpretation of existing runs.
The default command performs quadrature only: no neural calls or random draws.
"""

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import log_ndtr


@dataclass(frozen=True)
class ResetLaw:
    barrier: float
    reset: float
    drift: float
    sigma: float

    def __post_init__(self):
        if not all(math.isfinite(v) for v in self.__dict__.values()):
            raise ValueError("non-finite parameter")
        if self.reset >= self.barrier or self.sigma <= 0:
            raise ValueError("requires reset < barrier and sigma > 0")

    @property
    def gap(self):
        return self.barrier - self.reset

    def validate(self, initial, time):
        if not math.isfinite(initial) or initial >= self.barrier:
            raise ValueError("initial voltage must be finite and below barrier")
        if not math.isfinite(time) or time < 0:
            raise ValueError("time must be finite and nonnegative")

    def hit_probability(self, distance, time):
        if distance <= 0 or time < 0:
            raise ValueError("positive distance and nonnegative time required")
        if time == 0:
            return 0.0
        scale = self.sigma * math.sqrt(time)
        a = float(log_ndtr((self.drift * time - distance) / scale))
        b = (2 * self.drift * distance / self.sigma**2
             + float(log_ndtr((-self.drift * time - distance) / scale)))
        answer = float(np.exp(np.logaddexp(a, b)))
        if not 0 <= answer <= 1:
            raise ArithmeticError("first-passage probability outside [0,1]")
        return answer

    def count_tail(self, initial, time, count):
        self.validate(initial, time)
        if count < 1:
            raise ValueError("count must be positive")
        distance = self.barrier - initial + (count - 1) * self.gap
        return self.hit_probability(distance, time)

    def expected_count(self, initial, time, terms=12):
        return math.fsum(self.count_tail(initial, time, n)
                         for n in range(1, terms + 1))

    def count_sum_tail_bound(self, initial, time, terms):
        """Chernoff/geometric upper bound for sum_{n>terms} P(N>=n)."""
        distance = self.barrier - initial + terms * self.gap
        offset = distance - max(self.drift, 0) * time
        if time == 0:
            return 0.0
        if offset <= 0:
            raise ValueError("increase terms for the geometric tail bound")
        variance = self.sigma**2 * time
        first = math.exp(-offset**2 / (2 * variance))
        ratio = math.exp(-(2 * offset * self.gap + self.gap**2) / (2 * variance))
        return first / (1 - ratio)

    def joint_density(self, initial, time, voltage, count):
        """Density in voltage of P(V_t in dv, N_t=count)."""
        self.validate(initial, time)
        if time == 0 or count < 0:
            raise ValueError("density requires positive time and nonnegative count")
        if voltage >= self.barrier:
            return 0.0
        scale = self.sigma * math.sqrt(time)
        z = voltage - initial + count * self.gap

        def log_pdf(value):
            return (-0.5 * ((value - self.drift * time) / scale)**2
                    - math.log(scale * math.sqrt(2 * math.pi)))

        def log_image(threshold):
            return 2 * self.drift * threshold / self.sigma**2 + log_pdf(z - 2 * threshold)

        upper = self.barrier - initial + count * self.gap
        if count == 0 or voltage >= self.reset:
            high, low = log_pdf(z), log_image(upper)
        else:
            high, low = log_image(upper - self.gap), log_image(upper)
        if low > high:
            raise ArithmeticError("negative killed-density difference")
        return math.exp(high) * (-math.expm1(low - high))

    def integrate_count(self, initial, time, count, payoff):
        def integrand(voltage):
            return self.joint_density(initial, time, voltage, count) * payoff(voltage, count)

        a, ea = quad(integrand, -np.inf, self.reset, epsabs=2e-11, epsrel=2e-11, limit=150)
        b, eb = quad(integrand, self.reset, self.barrier, epsabs=2e-11, epsrel=2e-11, limit=150)
        return a + b, ea + eb

    def sample(self, initial, time, rng, size):
        """Exact transform in ideal arithmetic; returns voltage and event count.

        This is not a differentiable pathwise estimator at count boundaries.
        It supplies no event times for adaptation or refractory-state updates.
        """
        self.validate(initial, time)
        if time == 0:
            return np.full(size, initial), np.zeros(size, dtype=np.int64)
        variance = self.sigma**2 * time
        endpoint = self.drift * time + math.sqrt(variance) * rng.standard_normal(size)
        correction = 2 * variance * rng.exponential(size=size)
        root = np.sqrt(endpoint**2 + correction)
        maximum = np.where(endpoint >= 0, (endpoint + root) / 2,
                           correction / (2 * (root - endpoint)))
        first = self.barrier - initial
        count_float = np.where(maximum < first, 0, 1 + np.floor((maximum - first) / self.gap))
        if np.any(count_float > 2**52):
            raise ArithmeticError("event count exceeds exact integer range")
        count = count_float.astype(np.int64)
        voltage = initial + endpoint - self.gap * count
        if not np.all(voltage < self.barrier):
            raise ArithmeticError("sample crossed barrier without a counted reset")
        return voltage, count


def verify():
    actual = ResetLaw(.9946691033408503, 0., 1.219724278906761, .7115645187340334)
    cases = [(actual, 0., .5), (ResetLaw(1., .1, 0., .7), -.2, .8),
             (ResetLaw(1., .1, -.5, .7), -.2, .8)]
    mass_checks = []
    for law, initial, time in cases:
        for n in range(5):
            mass, error = law.integrate_count(initial, time, n, lambda v, k: 1.)
            exact = ((1. if n == 0 else law.count_tail(initial, time, n))
                     - law.count_tail(initial, time, n + 1))
            if abs(mass - exact) > 1e-9:
                raise AssertionError((law, n, mass, exact))
            mass_checks.append({"drift": law.drift, "count": n, "density_integral": mass,
                                "independent_count_probability": exact,
                                "absolute_difference": abs(mass - exact),
                                "quadrature_error_estimate": error})

    # A separate count-renewal identity tests composition of the voltage kernel.
    suffix_count = lambda v, n: actual.expected_count(v, .25, 12)
    terms = [actual.integrate_count(0., .25, n, suffix_count) for n in range(7)]
    split_count = actual.expected_count(0., .25) + math.fsum(v for v, e in terms)
    direct_count = actual.expected_count(0., .5)
    if abs(split_count - direct_count) > 1e-9:
        raise AssertionError("semigroup count identity failed")

    def reciprocal(voltage, count):
        return 1 / (2 + .2 * math.tanh(voltage) + .15 * (count > 0))

    event_terms = [actual.integrate_count(0., .5, n, reciprocal) for n in range(8)]
    event_moment = math.fsum(v for v, e in event_terms)
    hit = actual.count_tail(0., .5, 1)
    end_moment = event_terms[0][0] + hit * reciprocal(actual.reset, 1)
    killed_mean, killed_mean_error = actual.integrate_count(0., .5, 0, lambda v, n: v)
    return {
        "profile": "hepta.research.constant-coefficient-event-time-reset.v1",
        "parameter_source_commit": "88fb37945a3a0771c182a34bf475314651e59fb6",
        "parameter_source_path": "research/ndu_output_control_20261208/clock_bridge/SAMPLED_NDU_CLOCK_INTERFACE.md",
        "scope": "fixed real scalar parameters; deterministic quadrature; no neural execution",
        "neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
        "parameters": {**actual.__dict__, "initial": 0., "duration": .5},
        "mass_checks": mass_checks,
        "event_count_tail": {str(n): actual.count_tail(0., .5, n) for n in range(1, 6)},
        "interval_end_vs_event_time_total_variation": hit,
        "event_time_mean_voltage": actual.drift * .5 - actual.gap * direct_count,
        "interval_end_mean_voltage": killed_mean + actual.reset * hit,
        "mean_count_tail_bound_after_12_terms": actual.count_sum_tail_bound(0., .5, 12),
        "semigroup_count_identity": {"direct": direct_count, "composed": split_count,
                                     "absolute_difference": abs(direct_count - split_count),
                                     "quadrature_error_estimate": math.fsum(e for v, e in terms)},
        "harmonic_comparison": {
            "terminal": "G(v,n)=2+0.2*tanh(v)+0.15*1{n>0}",
            "profile": "Q=0.1+0.9/E[1/G]",
            "event_time_reciprocal_moment": event_moment,
            "interval_end_reciprocal_moment": end_moment,
            "event_time_Q": .1 + .9 / event_moment,
            "interval_end_Q": .1 + .9 / end_moment,
            "event_time_moment_omitted_mass_bound": actual.count_tail(0., .5, 8) / 1.8,
            "quadrature_error_estimate": math.fsum(e for v, e in event_terms),
        },
        "numerics": {"numpy": np.__version__, "scipy": scipy.__version__,
                     "qualification_tolerance": 1e-9,
                     "note": "Floating quadrature errors are estimates, not outward interval bounds."},
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"output": str(args.output),
                      "max_mass_error": max(v["absolute_difference"] for v in result["mass_checks"]),
                      "semigroup_count_error": result["semigroup_count_identity"]["absolute_difference"],
                      "total_variation": result["interval_end_vs_event_time_total_variation"]}))
