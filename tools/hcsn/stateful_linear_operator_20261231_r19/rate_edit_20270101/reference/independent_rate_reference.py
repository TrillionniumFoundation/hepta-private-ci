"""Independent 100-digit rate editing and cost sensitivity reference.

Only direct mpmath Gaussian functions and numerical mp.diff are used.
No rate/control candidate or R19 implementation is imported.
"""
from fractions import Fraction
import math
import mpmath as mp


DIGITS = 100
MAX_TERMS = 64
MAX_LOG_SPAN = 512
MAX_KERNEL_CALLS = 1_000_000


def exact_input(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite real scalar")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    ratio = Fraction(value)
    return mp.mpf(ratio.numerator) / ratio.denominator


def decimal(value):
    if not mp.isfinite(value):
        raise ArithmeticError("nonfinite independent reference output")
    return mp.nstr(value, n=DIGITS, strip_zeros=False)


class Physical:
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
            raise ValueError("positive D,a,h,temperature and nonnegative time required")
        self.kind = case["kind"]
        if self.kind == "active" and self.coordinate > 0:
            self.sigma, self.x = mp.mpf(0), self.coordinate
        elif self.kind == "refractory" and 0 <= self.coordinate < self.h:
            self.sigma, self.x = self.h - self.coordinate, self.a
        else:
            raise ValueError("invalid physical initial state")
        self.duration = self.time - self.sigma
        self.number = 0 if self.duration <= 0 else 1 + int(mp.floor(self.duration / self.h))
        if self.number > MAX_TERMS:
            raise ValueError("complete event bound exceeds the reference budget")
        self.counters = dict(cdf_calls=0, survival_calls=0, probability_calls=0,
                             value_calls=0, mp_diff_calls=0)

    def kernel_tick(self, name):
        self.counters[name] += 1
        if self.counters["cdf_calls"] + self.counters["survival_calls"] > MAX_KERNEL_CALLS:
            raise ValueError("kernel budget exceeded; no truncated reference")

    def passage(self, distance, duration, survival=False):
        self.kernel_tick("survival_calls" if survival else "cdf_calls")
        if duration <= 0:
            return mp.mpf(1 if survival else 0)
        sigma = mp.sqrt(2 * self.D * duration)
        z, w = (self.beta * duration - distance) / sigma, (self.beta * duration + distance) / sigma
        second = mp.exp(self.beta * distance / self.D) * mp.erfc(w / mp.sqrt(2)) / 2
        if survival:
            return mp.erfc(z / mp.sqrt(2)) / 2 - second
        return mp.erfc(-z / mp.sqrt(2)) / 2 + second

    def probabilities(self):
        self.counters["probability_calls"] += 1
        if self.number == 0:
            return [mp.mpf(1)]
        tails = [mp.mpf(1)] + [self.passage(self.x + (n - 1) * self.a,
            self.duration - (n - 1) * self.h) for n in range(1, self.number + 1)] + [mp.mpf(0)]
        values = [self.passage(self.x, self.duration, survival=True)]
        values += [tails[n] - tails[n + 1] for n in range(1, self.number + 1)]
        for n, value in enumerate(values):
            supported = n == 0 or self.duration > (n - 1) * self.h
            if not mp.isfinite(value) or (supported and value <= 0) or (not supported and value != 0):
                raise ArithmeticError("count probability violates its exact support")
        return values

    def tilted(self, kappa, temperature):
        if temperature <= 0 or abs(kappa / temperature) * self.number > MAX_LOG_SPAN:
            raise ValueError("temperature or complete log-weight span outside reference domain")
        probabilities = self.probabilities()
        weights = [p * mp.exp(-kappa * n / temperature) for n, p in enumerate(probabilities)]
        psi = mp.mpf(1) if kappa == 0 else mp.fsum(weights)
        if psi <= 0 or not mp.isfinite(psi):
            raise ArithmeticError("invalid positive desirability")
        return probabilities, [weight / psi for weight in weights], psi

    def value_at(self, kappa, temperature):
        self.counters["value_calls"] += 1
        if temperature <= 0:
            raise ValueError("positive temperature required")
        if kappa == 0 or self.number == 0:
            return self.g
        return self.g - temperature * mp.log(self.tilted(kappa, temperature)[2])

    def diff(self, function, point, number=1):
        self.counters["mp_diff_calls"] += 1
        return mp.diff(function, point, number)


def run_rate_reference(case):
    with mp.workdps(DIGITS):
        law = Physical(case)
        target = exact_input(case["target"], "target")
        if not 0 < law.duration <= law.h or not 0 < target < 1:
            raise ValueError("nondegenerate single-event horizon and target in (0,1) required")
        probabilities = law.probabilities()
        s, p = probabilities[0], probabilities[1]
        if not 0 < p < 1 or not 0 < s < 1:
            raise ArithmeticError("unresolved Bernoulli probability")
        logp, logs = mp.log1p(-s), mp.log(s)
        ratio = logp - logs + mp.log1p(-target) - mp.log(target)
        if abs(ratio) * law.number > MAX_LOG_SPAN:
            raise ValueError("ideal edit exceeds the frozen complete log-weight span")
        kappa = law.lam * ratio
        target_energy = law.lam * (target * (mp.log(target) - logp)
            + (1 - target) * (mp.log1p(-target) - logs))
        ideal_value = law.g - law.lam * (logs - mp.log1p(-target))
        rounded_kappa = float(kappa)
        rounded = exact_input(rounded_kappa, "rounded_kappa")
        rounded_ratio = rounded / law.lam
        weighted_success = p * mp.exp(-rounded_ratio)
        psi = s + weighted_success
        mean, no_event = weighted_success / psi, s / psi
        rounded_energy = law.lam * (mean * (mp.log(mean) - logp)
            + no_event * (mp.log(no_event) - logs))
        values = dict(effective_time=law.duration, target=target, p=p, s=s,
            logp=logp, logs=logs, ideal_ratio=ratio, ideal_kappa=kappa,
            target_energy=target_energy, ideal_value=ideal_value,
            rounded_ratio=rounded_ratio, rounded_mean=mean, rounded_energy=rounded_energy,
            rounded_value=law.g - law.lam * mp.log(psi), rounding_mean_error=mean - target)
        result = dict(id=case["id"], method="mpmath_100_digit_single_event_rate_edit",
            precision_digits=DIGITS, complete_event_bound=law.number, true_max_count=1,
            current_phase=law.kind, rounded_kappa=rounded_kappa)
        result.update({key: decimal(value) for key, value in values.items()})
        result["counters"] = dict(law.counters)
        return result


def run_sensitivity_reference(case):
    with mp.workdps(DIGITS):
        law = Physical(case)
        kappa, temperature = law.kappa, law.lam
        value = law.value_at(kappa, temperature)
        gradient_kappa = law.diff(lambda k: law.value_at(k, temperature), kappa)
        gradient_temperature = law.diff(lambda l: law.value_at(kappa, l), temperature)
        h00 = law.diff(lambda k: law.value_at(k, temperature), kappa, 2)
        h11 = law.diff(lambda l: law.value_at(kappa, l), temperature, 2)
        h01 = law.diff(lambda k: law.diff(lambda l: law.value_at(k, l), temperature), kappa)
        h10 = law.diff(lambda l: law.diff(lambda k: law.value_at(k, l), kappa), temperature)
        probabilities, optimal, _ = law.tilted(kappa, temperature)
        mean = mp.fsum(n * q for n, q in enumerate(optimal))
        variance = mp.fsum(q * (n - mean) ** 2 for n, q in enumerate(optimal))
        kl = mp.fsum(q * mp.log(q / p) for p, q in zip(probabilities, optimal) if p > 0)
        return dict(id=case["id"], method="mpmath_100_digit_cost_sensitivities",
            precision_digits=DIGITS, parameter_order=["hit_cost", "temperature"], value=decimal(value),
            gradient=dict(hit_cost=decimal(gradient_kappa), temperature=decimal(gradient_temperature)),
            hessian=[[decimal(h00), decimal(h01)], [decimal(h10), decimal(h11)]],
            optimal_mean=decimal(mean), optimal_variance=decimal(variance), kl=decimal(kl),
            counters=dict(law.counters))
