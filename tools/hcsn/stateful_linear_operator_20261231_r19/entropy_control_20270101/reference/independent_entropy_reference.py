"""Independent 100-working-digit reference for the frozen matched-control panel.

CDFs are evaluated directly with mpmath; all requested derivatives use mp.diff.
No candidate, R19 module, analytic CDF derivative, or scientific value is imported.
"""
from fractions import Fraction
import math
import mpmath as mp


DIGITS = 100
MAX_TERMS = 64
MAX_LOG_SPAN = 512
MAX_CDF_CALLS = 1_000_000


def exact_input(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite real scalar")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    fraction = Fraction(value)
    return mp.mpf(fraction.numerator) / fraction.denominator


class Reference:
    def __init__(self, case):
        self.beta = exact_input(case["beta"], "beta")
        self.D = exact_input(case["diffusion"], "diffusion")
        self.a = exact_input(case["reset"], "reset")
        self.h = exact_input(case["refractory"], "refractory")
        self.lam = exact_input(case["temperature"], "temperature")
        self.kappa = exact_input(case["hit_cost"], "hit_cost")
        self.g = exact_input(case["terminal_cost"], "terminal_cost")
        self.coordinate = exact_input(case["coordinate"], "coordinate")
        self.time = exact_input(case["time"], "time")
        if min(self.D, self.a, self.h, self.lam) <= 0 or self.time < 0:
            raise ValueError("D, a, h, temperature positive and time nonnegative required")
        self.kind, self.atoms = case["kind"], []
        if self.kind == "active" and self.coordinate > 0:
            self.sigma, self.x = mp.mpf(0), self.coordinate
            if self.time == 0:
                self.atoms = [dict(kind="active", coordinate=float(self.x), mass=1.0)]
        elif self.kind == "refractory" and 0 <= self.coordinate < self.h:
            self.sigma, self.x = self.h - self.coordinate, self.a
            if self.time < self.sigma:
                self.atoms = [dict(kind="refractory",
                    coordinate=float(self.coordinate + self.time), mass=1.0)]
            elif self.time == self.sigma:
                self.atoms = [dict(kind="active", coordinate=float(self.a), mass=1.0)]
        else:
            raise ValueError("invalid active/refractory initial coordinate")
        self.counters = dict(cdf_calls=0, probability_calls=0, psi_calls=0, mp_diff_calls=0)
        self.number = self.bound(self.time - self.sigma)

    def bound(self, duration):
        number = 0 if duration <= 0 else 1 + int(mp.floor(duration / self.h))
        if number > MAX_TERMS:
            raise ValueError("complete count expansion exceeds the fixed term budget")
        if abs(self.kappa / self.lam) * number > MAX_LOG_SPAN:
            raise ValueError("complete count log-weight span exceeds the fixed budget")
        return number

    def cdf(self, distance, duration):
        self.counters["cdf_calls"] += 1
        if self.counters["cdf_calls"] > MAX_CDF_CALLS:
            raise ValueError("reference CDF call budget exceeded; no truncated result")
        if duration <= 0:
            return mp.mpf(0)
        if distance <= 0:
            raise ValueError("the physical initial distance must be positive")
        sigma = mp.sqrt(2 * self.D * duration)
        first = mp.erfc((distance - self.beta * duration) / (mp.sqrt(2) * sigma)) / 2
        second = mp.exp(self.beta * distance / self.D)
        second *= mp.erfc((distance + self.beta * duration) / (mp.sqrt(2) * sigma)) / 2
        return first + second

    def probabilities(self, duration, x):
        self.counters["probability_calls"] += 1
        number = self.bound(duration)
        if number == 0:
            return [mp.mpf(1)]
        tails = [mp.mpf(1)] + [self.cdf(x + (n - 1) * self.a,
            duration - (n - 1) * self.h) for n in range(1, number + 1)] + [mp.mpf(0)]
        probabilities = [tails[n] - tails[n + 1] for n in range(number + 1)]
        if any(p < 0 or not mp.isfinite(p) for p in probabilities):
            raise ArithmeticError("invalid reference probability; clipping is forbidden")
        return probabilities

    def psi(self, duration, x):
        self.counters["psi_calls"] += 1
        if self.kappa == 0 or duration <= 0:
            return mp.mpf(1)
        probabilities = self.probabilities(duration, x)
        value = mp.fsum(p * mp.exp(-self.kappa * n / self.lam)
                        for n, p in enumerate(probabilities))
        if value <= 0 or not mp.isfinite(value):
            raise ArithmeticError("invalid positive desirability")
        return value

    def value(self, duration, x):
        return self.g - self.lam * mp.log(self.psi(duration, x))

    def derivative(self, function, coordinate, number=1):
        self.counters["mp_diff_calls"] += 1
        return mp.diff(function, coordinate, number)

    def derivatives(self):
        psi_T = self.derivative(lambda horizon: self.psi(horizon - self.sigma, self.x), self.time)
        V_T = self.derivative(lambda horizon: self.value(horizon - self.sigma, self.x), self.time)
        fields = dict(psi_T=psi_T, V_T=V_T)
        if self.kind == "active":
            psi_x = self.derivative(lambda x: self.psi(self.time, x), self.x)
            psi_xx = self.derivative(lambda x: self.psi(self.time, x), self.x, 2)
            V_x = self.derivative(lambda x: self.value(self.time, x), self.x)
            V_xx = self.derivative(lambda x: self.value(self.time, x), self.x, 2)
            fields.update(psi_x=psi_x, psi_xx=psi_xx, V_x=V_x, V_xx=V_xx,
                psi_z=None, V_z=None, u_star=-2 * self.D * V_x / self.lam,
                Z=mp.sqrt(2 * self.D) * V_x,
                linear_residual=psi_T + self.beta * psi_x - self.D * psi_xx,
                hjb_residual=V_T + self.beta * V_x - self.D * V_xx
                             + self.D * V_x ** 2 / self.lam)
        else:
            psi_z = self.derivative(lambda z: self.psi(self.time - self.h + z, self.a), self.coordinate)
            V_z = self.derivative(lambda z: self.value(self.time - self.h + z, self.a), self.coordinate)
            fields.update(psi_x=None, psi_xx=None, V_x=None, V_xx=None,
                psi_z=psi_z, V_z=V_z, u_star=mp.mpf(0), Z=mp.mpf(0),
                linear_residual=psi_T - psi_z, hjb_residual=V_T - V_z)
        return fields


def run_reference(case):
    """Return decimal strings and exact JSON structure; execute calls serially."""
    with mp.workdps(DIGITS):
        law = Reference(case)
        probabilities = law.probabilities(law.time - law.sigma, law.x)
        weights = [p * mp.exp(-law.kappa * n / law.lam)
                   for n, p in enumerate(probabilities)]
        psi = mp.mpf(1) if law.kappa == 0 else mp.fsum(weights)
        optimal = [weight / psi for weight in weights]
        passive_mean = mp.fsum(n * p for n, p in enumerate(probabilities))
        passive_second = mp.fsum(n * n * p for n, p in enumerate(probabilities))
        optimal_mean = mp.fsum(n * p for n, p in enumerate(optimal))
        optimal_second = mp.fsum(n * n * p for n, p in enumerate(optimal))
        kl = mp.fsum(q * mp.log(q / p) for p, q in zip(probabilities, optimal) if p > 0)
        reverse_kl = mp.fsum(p * mp.log(p / q) for p, q in zip(probabilities, optimal) if p > 0)
        fields = dict(psi=psi, log_psi=mp.log(psi), value=law.g - law.lam * mp.log(psi),
            baseline=law.g + law.kappa * passive_mean, kl=kl,
            energy_cost=law.lam * kl, passive_regret=law.lam * reverse_kl,
            objective=law.g + law.kappa * optimal_mean + law.lam * kl)
        fields.update(law.derivatives())

        def decimal(value):
            if not mp.isfinite(value):
                raise ArithmeticError("nonfinite high-precision reference output")
            return mp.nstr(value, n=DIGITS, strip_zeros=False)

        result = dict(id=case["id"], method="mpmath_100_digit_direct_cdf_mp_diff",
            precision_digits=DIGITS, complete_event_bound=law.number, atoms=law.atoms,
            counts=[dict(number=n, passive=decimal(p), optimal=decimal(q))
                    for n, (p, q) in enumerate(zip(probabilities, optimal))],
            passive_moments=dict(mean=decimal(passive_mean), second_moment=decimal(passive_second)),
            optimal_moments=dict(mean=decimal(optimal_mean), second_moment=decimal(optimal_second)))
        result.update({name: None if value is None else decimal(value) for name, value in fields.items()})
        result["counters"] = dict(law.counters)
        return result
