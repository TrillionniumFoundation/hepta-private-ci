"""Fixed-horizon survivor endpoint tilts and a Chapman–Kolmogorov counterexample."""
import json
from math import exp, expm1, inf, log, pi, sqrt

from scipy.integrate import quad
from scipy.special import log_ndtr, ndtr


def integrate(f):
    return quad(f, 0, inf, epsabs=3e-13, epsrel=3e-13)[0]


def survivor_mass(t, x, mu, sigma):
    s = sigma * sqrt(t)
    return ndtr((x + mu * t) / s) - exp(-2 * mu * x / sigma**2 + log_ndtr((-x + mu * t) / s))


def killed(t, x, y, mu, sigma):
    variance = sigma**2 * t
    first = exp(-(y - x - mu * t) ** 2 / (2 * variance)) / sqrt(2 * pi * variance)
    return first * (-expm1(-2 * x * y / variance))


def example(x, first, second, mu_b, mu_e, sigma):
    T = first + second
    sb = lambda t, z: survivor_mass(t, z, mu_b, sigma)
    se = lambda t, z: survivor_mass(t, z, mu_e, sigma)
    kb = lambda t, z, y: killed(t, z, y, mu_b, sigma)
    ke = lambda t, z, y: killed(t, z, y, mu_e, sigma)
    direct = sb(T, x)
    composed = sb(first, x) / se(first, x) * integrate(lambda y: ke(first, x, y) * sb(second, y))
    base_composed = integrate(lambda y: kb(first, x, y) * sb(second, y))

    # Split the T-horizon law at t=first. Under the tilt, all paths hitting
    # before T retain their base density. Surviving-through-T paths use the
    # terminal exponential tilt. This expression integrates both contributions.
    def at_intermediate(y):
        return (kb(first, x, y) * (1 - sb(second, y))
                + direct / se(T, x) * ke(first, x, y) * se(second, y))

    intermediate_mass = integrate(at_intermediate)
    long_view_mean = integrate(lambda y: y * at_intermediate(y)) / intermediate_mass
    short_view_mean = integrate(lambda y: y * ke(first, x, y)) / se(first, x)
    # The conditional hitting probability at the specific intermediate state y=x.
    # ke/kb is the exact exponential change in drift of a surviving Brownian path.
    beta = (mu_e - mu_b) / sigma**2
    correction = (mu_e**2 - mu_b**2) / (2 * sigma**2)
    h_mid = ((1 - sb(second, x)) + direct / se(T, x) * exp(-correction * first) * se(second, x))
    base_hit_risk = 1 - sb(second, x)
    conditional_hit_risk = base_hit_risk / h_mid
    mean_terminal = integrate(lambda y: y * ke(T, x, y)) / se(T, x)
    log_norm = log(direct / se(T, x)) - beta * x - correction * T
    endpoint_kl = beta * mean_terminal + log_norm
    path_kl = direct * endpoint_kl
    if abs(base_composed - direct) > 1e-11 or abs(intermediate_mass - sb(first, x)) > 1e-11:
        raise AssertionError("Base semigroup or common-horizon hit-marginal identity failed.")
    if mu_e > mu_b and composed <= direct:
        raise AssertionError("Expected strict stochastic ordering failed.")
    if mu_e == mu_b and (abs(composed - direct) > 1e-11 or abs(path_kl) > 1e-11):
        raise AssertionError("Identity tilt control failed.")
    return dict(start=x, first_duration=first, second_duration=second, base_drift=mu_b,
                endpoint_drift=mu_e, sigma=sigma, direct_survival=direct,
                base_semigroup_survival=base_composed, stitched_survival=composed,
                survival_gap=composed - direct, horizon_T_intermediate_survivor_mass=intermediate_mass,
                base_intermediate_survivor_mass=sb(first, x),
                horizon_T_intermediate_survivor_mean=long_view_mean,
                horizon_t_survivor_mean=short_view_mean,
                base_second_period_hit_probability_at_y_equals_start=base_hit_risk,
                horizon_T_second_period_hit_probability_at_y_equals_start=conditional_hit_risk,
                endpoint_kl_nats=endpoint_kl, minimum_path_kl_nats=path_kl)


if __name__ == "__main__":
    rows = [example(.24, .4, .6, .03355, comparator, .23)
            for comparator in (.03355, .11355, -.04645)]
    print(json.dumps(rows, indent=2, allow_nan=False))
