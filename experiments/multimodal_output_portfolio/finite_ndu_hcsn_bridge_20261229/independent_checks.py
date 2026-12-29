"""Independent scalar roots, full action trees, projection and utility checks."""
from dataclasses import replace
from itertools import product
import math

import numpy as np
from scipy.optimize import brentq

from .finite_control import Profile, event_law, projection, roots, solve, admissible_law


def brent_root(mean, reward, norm, p):
    a, b = 1+p.dt*p.discount, p.dt*p.utility_curvature
    penalty = norm*norm/(math.hypot(1, norm)+1)
    v = mean+p.dt*(reward-p.risk_weight*penalty)
    radius = abs(v)/(a-b)+1

    def residual(u):
        absolute = abs(u)
        lc = absolute+math.log1p(math.exp(-2*absolute))-math.log(2)
        return a*u+b*lc-v

    return brentq(residual, -radius, radius, xtol=2e-14, rtol=4*np.finfo(float).eps)


def independent_roots():
    rng = np.random.default_rng(291101); error = []; residual = []
    for _ in range(256):
        p = replace(Profile(), discount=float(rng.uniform(.25, 1.5)),
                    utility_curvature=float(rng.uniform(0, .2)), dt=float(rng.uniform(.05, .8)))
        m, r = rng.normal(size=2)*3; z = float(abs(rng.normal()))
        value, res, _ = roots(m, r, z, p)
        error.append(abs(float(value)-brent_root(m, r, z, p))); residual.append(res)
    assert max(error) < 5e-12
    return {"cases": 256, "max_brent_error": max(error), "max_residual": max(residual)}


def projection_checks():
    p = Profile(); probability, xi = event_law(p); rng = np.random.default_rng(291102)
    y = rng.normal(size=(128, 8))
    m, z, remainder, covariance, _ = projection(y, probability, xi)
    _, _, scalar_remainder, _, _ = projection(y, probability, xi[:, :1])
    scale = np.array([.5, .75, 1, 1.25, 1.5, 1.75, 2])
    _, scaled_z, scaled_remainder, _, _ = projection(y, probability, xi*scale)
    wrong_z = y@(probability[:, None]*xi*scale)/p.dt
    wrong_remainder = y-m[:, None]-wrong_z@(xi*scale).T
    variance_error = float(abs((z*z).sum(1)-((y-m[:, None])**2)@probability/p.dt).max())
    assert abs(remainder).max() < 1e-13 and abs(scaled_remainder).max() < 1e-13
    assert abs(scaled_z-z/scale).max() < 1e-13 and variance_error < 1e-12
    assert ((scalar_remainder**2)@probability).max() > .1 and abs(wrong_remainder).max() > .1
    return {"cases": len(y), "complete_max_remainder": float(abs(remainder).max()),
            "covariance_identity_error": float(abs(covariance-p.dt*np.eye(7)).max()),
            "complete_norm_variance_identity_error": variance_error,
            "scalar_max_remainder_variance": float(((scalar_remainder**2)@probability).max()),
            "nonorthonormal_scaled_z_error": float(abs(scaled_z-z/scale).max()),
            "scaled_basis_wrong_dt_reconstruction_error": float(abs(wrong_remainder).max())}


def utility_checks():
    rng = np.random.default_rng(291103); derivative_errors = []; minimum_derivative = math.inf
    concavity_gaps = []; recursive_gaps = []; premium = []
    for delta in (.2, .35, .8):
        p = replace(Profile(), deadline_probability=delta); probability, xi, _, _ = admissible_law(p)

        def one_step(y):
            m, z, _, _, inv = projection(y, probability, xi)
            u = roots(m, -.04, np.linalg.norm(z, axis=-1), p)[0]
            return u, m, z, inv

        def recursive(y):
            late = roots(y[:, 4:], -.03, 0.0, p)[0]
            return one_step(np.concatenate((y[:, :4], late), axis=1))[0]

        first, second = rng.normal(size=(2, 128, 8)); weight = rng.uniform(.05, .95, size=(128, 1))
        mixed = weight*first+(1-weight)*second
        u, mean, z, inverse_xi = one_step(first)
        mix_value = one_step(mixed)[0]
        concavity_gaps.extend(mix_value-weight[:, 0]*u-(1-weight[:, 0])*one_step(second)[0])
        recursive_gaps.extend(recursive(mixed)-weight[:, 0]*recursive(first)-(1-weight[:, 0])*recursive(second))
        constant = np.broadcast_to(mean[:, None], first.shape)
        premium.extend(one_step(constant)[0]-u)
        fz = -p.risk_weight*z/np.hypot(1, np.linalg.norm(z, axis=1))[:, None]
        derivative = probability*(1+p.dt*(fz@inverse_xi.T))
        derivative /= (1+p.dt*(p.discount+p.utility_curvature*np.tanh(u)))[:, None]
        minimum_derivative = min(minimum_derivative, float(derivative.min()))
        for j in range(8):
            perturb = np.zeros(8); perturb[j] = 1e-5
            numerical = (one_step(first+perturb)[0]-one_step(first-perturb)[0])/(2e-5)
            derivative_errors.extend(abs(numerical-derivative[:, j]))
    assert min(concavity_gaps) >= -2e-12 and min(recursive_gaps) >= -2e-12
    assert min(premium) > 0 and minimum_derivative >= 0 and max(derivative_errors) < 2e-8
    rejected = []
    for label, operation in (
        ("full_basis_beta_too_large", lambda: admissible_law(replace(Profile(), risk_weight=.45))),
        ("extreme_deadline", lambda: admissible_law(replace(Profile(), deadline_probability=.001))),
        ("singular_covariance", lambda: projection(np.zeros(8), np.full(8, .125), np.zeros((8, 2)))),
        ("nonconcave_declared_driver", lambda: replace(Profile(), utility_curvature=.5)),
    ):
        try:
            operation()
        except ValueError as exc:
            rejected.append({"case": label, "message": str(exc)})
        else:
            raise AssertionError("inadmissible profile accepted")
    return {"coordinate_derivatives": len(derivative_errors), "max_derivative_error": float(max(derivative_errors)),
            "minimum_derivative": minimum_derivative, "mixture_cases": len(concavity_gaps),
            "minimum_single_step_concavity_gap": float(min(concavity_gaps)),
            "minimum_fixed_policy_concavity_gap": float(min(recursive_gaps)),
            "minimum_conditional_risk_premium": float(min(premium)), "rejections": rejected}


def full_tree_check(p):
    """No solver transitions, DP, root function or terminal helper are used."""
    states = [k for k in product(range(p.units+1), repeat=4) if sum(k) <= p.units]
    alpha = 51*p.budget/160; denominator = -math.expm1(-alpha)
    d = p.deadline_probability; probability = [d/4]*4+[(1-d)/4]*4
    chi = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
    noises = []
    for deadline in (1, 0):
        b = (deadline-d)/math.sqrt(d*(1-d))
        for target in range(4):
            vector = [b]+list(chi[target])+[b*v for v in chi[target]]
            noises.append([math.sqrt(p.dt)*v for v in (vector if p.noise_profile == "complete" else vector[:1])])

    def terminal(counts, target):
        output = [-math.expm1(-alpha*n/p.units)/denominator for n in counts]
        return -sum((v-(i == target))**2 for i, v in enumerate(output))

    values = {}; root_count = 0
    for early in states:
        successor = [terminal(early, j) for j in range(4)]
        for target in range(4):
            candidates = []
            for final in states:
                if all(a >= b for a, b in zip(final, early)):
                    r = -p.service_cost*p.budget*(sum(final)-sum(early))/(p.units*p.dt)
                    candidates.append(brent_root(terminal(final, target), r, 0, p)); root_count += 1
            successor.append(max(candidates))
        mean = sum(w*y for w, y in zip(probability, successor))
        z = [sum(w*y*noise[j] for w, y, noise in zip(probability, successor, noises))/p.dt
             for j in range(len(noises[0]))]
        r = -p.service_cost*p.budget*sum(early)/(p.units*p.dt)
        values[early] = brent_root(mean, r, math.sqrt(sum(v*v for v in z)), p); root_count += 1
    actual = solve(p)
    error = max(abs(values[tuple(k)]-v) for k, v in zip(actual["states"], actual["root_values"]))
    assert error < 5e-12
    return {"units": p.units, "noise_profile": p.noise_profile, "early_actions": len(states),
            "independent_scalar_roots": root_count, "max_all_action_value_error": float(error),
            "tree_uses_solver_helpers": False}
