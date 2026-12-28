"""Bounded exact local algebra, supplied positive exponential factors only.

No exp/log/root, model, codec, data reader or gradient estimator is executed
by this module. Factors must come from an independently specified real CE.
"""
from fractions import Fraction as F

MAX_BITS = 256


def exact(x, label):
    if type(x) is not F or max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError(label + ": bounded exact Fraction")
    return x


def two_law(prior, factors, eta, root_seed):
    """The complete normalized-logit and payoff bars at a fixed real point."""
    if type(prior) is not tuple or type(factors) is not tuple or len(prior) != 2 or len(factors) != 2:
        raise ValueError("Exactly two fixed supported outcomes")
    for x in (*prior, *factors, eta, root_seed):
        exact(x, "Input")
    if sum(prior) != 1 or min(prior) <= 0 or min(factors) <= 0 or eta <= 0:
        raise ValueError("Positive normalized finite law and temperature")
    mass = sum((p * f for p, f in zip(prior, factors)), F())
    posterior = tuple(p * f / mass for p, f in zip(prior, factors))
    return {
        "prior": prior, "factors": factors, "factor_mean": mass,
        "posterior": posterior,
        "payoff_bar": tuple(root_seed * w for w in posterior),
        "normalized_logit_bar": tuple(root_seed * (p - w) / eta for p, w in zip(prior, posterior)),
        "raw_logit_bar": tuple(-root_seed * w / eta for w in posterior),
        "raw_to_normalized_mass_bar": tuple(root_seed * p / eta for p in prior),
        "score_multiplier": tuple(root_seed * (1 - f / mass) / eta for f in factors),
        "eta_fixed": eta, "root_seed": root_seed,
        "exact_exp_factor_origin_not_verified_by_this_function": True,
    }


def joint_quality(q):
    if type(q) is not tuple or len(q) != 4:
        raise ValueError("Four modalities")
    for x in q:
        exact(x, "Quality")
        if not 0 <= x <= 1:
            raise ValueError("Gross quality common box")
    return (sum(q, F()) / 4 + min(q)) / 2


def affine_ndu(gross, rho):
    exact(gross, "Gross"); exact(rho, "Rho")
    if not 0 <= gross <= 1 or not 0 <= rho <= 1:
        raise ValueError("The explicit zero-kappa/zero-risk NDU submodel")
    return gross / (1 + rho)


def held_state_preference_derivative(gross, rho):
    """Only rho(theta)=1/10-theta/20, holding gross fixed; no finite-step claim."""
    exact(gross, "Gross"); exact(rho, "Rho")
    return gross / (20 * (1 + rho) ** 2)
