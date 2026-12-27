"""Exact fixed-boundary regenerative rewards, evaluated with stable remainders.

This is a floating-point implementation of analytic stationary formulas. It is
not an outward-rounded enclosure or a nonstationary population closure.
"""

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class Parameters:
    v: float
    diffusion: float
    lam: float
    call_scale: float
    refractory: float

    def validate(self):
        for key, value in asdict(self).items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{key} must be positive and finite")


def parameters_from_qvi(mu, sigma, rho, reward, refractory):
    """Map fixed negative-drift QVI physics to lambda and g=a/rho."""
    if not math.isfinite(mu) or mu >= 0:
        raise ValueError("stationarity here requires fixed mu < 0")
    for value in (sigma, rho, reward, refractory):
        if not math.isfinite(value) or value <= 0:
            raise ValueError("QVI parameters must be positive and finite")
    v = -mu
    diffusion = 0.5 * sigma * sigma
    discriminant = math.hypot(v, 2.0 * math.sqrt(diffusion) * math.sqrt(rho))
    lam = 2.0 * rho / (v + discriminant)
    result = Parameters(v, diffusion, lam, reward / rho, refractory)
    result.validate()
    return result


def _remainders(z):
    """Return normalized N, R2, H3, Q2, K3, Kp3 and (R2-Q2).

    On 0 <= z <= 1/2, 26-term alternating series avoid subtracting
    quantities whose difference is O(z^2) or O(z^3).
    """
    if z <= 0.5:
        powers = [(-z) ** k for k in range(26)]
        n1 = math.fsum(powers[k] / math.factorial(k + 1) for k in range(26))
        r2 = math.fsum(powers[k] / math.factorial(k + 2) for k in range(26))
        h3 = math.fsum(powers[k] / math.factorial(k + 3) for k in range(26))
        q2 = math.fsum(
            powers[k] / (math.factorial(k) * (k + 2)) for k in range(26)
        )
        k3 = math.fsum(
            powers[k] / (math.factorial(k + 1) * (k + 3))
            for k in range(26)
        )
        kp3 = math.fsum(
            powers[k] / (math.factorial(k) * (k + 3)) for k in range(26)
        )
        m3 = math.fsum(
            (k + 1) * powers[k] / math.factorial(k + 3) for k in range(26)
        )
        return n1, r2, h3, q2, k3, kp3, m3
    exponential = math.exp(-z)
    n = -math.expm1(-z)
    z2 = z * z
    z3 = z2 * z
    q2 = math.fsum((n, -z * exponential))
    return (
        n / z,
        math.fsum((z, -n)) / z2,
        math.fsum((n, -z, 0.5 * z2)) / z3,
        q2 / z2,
        math.fsum((0.5 * z2, -q2)) / z3,
        math.fsum((2.0 * q2, -z2 * exponential)) / z3,
        math.fsum((z, -2.0 * n, z * exponential)) / z3,
    )


def evaluate(parameters, gap):
    """Stationary unconditional active-channel means and analytic derivatives.

    The gap d=H-b is the primary input. All *_d derivatives hold physics and
    refractory time fixed. *_b derivatives additionally hold H fixed.
    Refractory channel values are zero. No output is clipped.
    """
    parameters.validate()
    if not math.isfinite(gap) or gap <= 0:
        raise ValueError("gap must be positive and finite")
    v = parameters.v
    diffusion = parameters.diffusion
    lam = parameters.lam
    g = parameters.call_scale
    r = parameters.refractory
    d = gap
    z = lam * d
    ell = diffusion / v
    alpha = ell * lam
    length = d + v * r
    gl = g * lam
    scaled = (z, ell, alpha, length, gl)
    if any(not math.isfinite(value) or value <= 0 for value in scaled):
        raise ValueError("scaled intermediates underflow or overflow")
    n1, r2, h3, q2, k3, kp3, m3 = _remainders(z)
    e = math.exp(-z)
    a1 = 1.0 + alpha
    base = math.fsum((d**3 * h3, 0.5 * ell * d * d, ell * ell * d))
    base_d = math.fsum((d * d * r2, ell * d, ell * ell))
    call_cycle = gl * base / (v * a1)
    call_cycle_d = gl * base_d / (v * a1)
    call_cycle_dd = gl * (d * n1 + ell) / (v * a1)
    risk_base = math.fsum(((1.0 + 2.0 * alpha) * d * n1, a1 * lam * d * d * q2))
    risk_cycle = risk_base / (v * a1 * a1)
    risk_cycle_d = e * (1.0 + 2.0 * alpha + a1 * z) / (v * a1 * a1)
    risk_cycle_dd = -lam * e * (alpha + a1 * z) / (v * a1 * a1)
    call_mean = gl * base / (a1 * length)
    call_mean_d = gl * math.fsum(
        (d**3 * k3, 0.5 * ell * d * d, v * r * base_d)
    ) / (a1 * length * length)
    risk_mean = risk_base / (a1 * a1 * length)
    deficit = math.fsum((alpha * alpha, alpha * z * r2, a1 * z * z * m3)) / (a1 * a1)
    if 0.0 <= deficit <= 0.5:
        conditional_risk = 1.0 - deficit
        risk_cycle = (d / v) * conditional_risk
        risk_mean = (d / length) * conditional_risk
    risk_mean_d = math.fsum(
        (
            v * r * e * (1.0 + 2.0 * alpha + a1 * z),
            -alpha * lam * d * d * q2,
            -a1 * lam * lam * d**3 * kp3,
        )
    ) / (a1 * a1 * length * length)
    result = {
        "gap": d,
        "cycle_active_time": d / v,
        "cycle_total_time": length / v,
        "firing_rate": v / length,
        "active_mass": d / length,
        "refractory_mass": v * r / length,
        "occupation_x": d * d / (2.0 * v) + diffusion * d / (v * v),
        "occupation_exp": d * n1 / (v * a1),
        "occupation_call": call_cycle,
        "occupation_risk": risk_cycle,
        "occupation_call_d": call_cycle_d,
        "occupation_call_dd": call_cycle_dd,
        "occupation_risk_d": risk_cycle_d,
        "occupation_risk_dd": risk_cycle_dd,
        "call_mean": call_mean,
        "risk_mean": risk_mean,
        "call_mean_d": call_mean_d,
        "risk_mean_d": risk_mean_d,
        "call_mean_b": -call_mean_d,
        "risk_mean_b": -risk_mean_d,
        "firing_rate_b": v / (length * length),
        "active_mass_b": -v * r / (length * length),
    }
    if any(not math.isfinite(value) for value in result.values()):
        raise ValueError("result exceeds the supported floating-point range")
    return result


def evaluate_boundary(parameters, reset, boundary):
    """Convenience wrapper; subtraction accuracy of the supplied H,b is inherited."""
    if not math.isfinite(reset) or not math.isfinite(boundary):
        raise ValueError("reset and boundary must be finite")
    return evaluate(parameters, reset - boundary)


def occupation_density(parameters, gap, x):
    """Exact real Green occupation density in floating point, per active cycle."""
    parameters.validate()
    if not math.isfinite(gap) or gap <= 0 or not math.isfinite(x) or x < 0:
        raise ValueError("need finite gap > 0 and x >= 0")
    v = parameters.v
    diffusion = parameters.diffusion
    if x <= gap:
        return -math.expm1(-v * x / diffusion) / v
    return (
        -math.expm1(-v * gap / diffusion)
        * math.exp(-v * (x - gap) / diffusion)
        / v
    )
