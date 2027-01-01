"""Finite-count analytic drift control with a physical deterministic refractory age.

Research binary64 reference. No sampled paths, time grid, learned model or
policy iteration is used. The complete R19 count law is retained.
"""

import math
import sys

from scipy.special import erfcx, ndtr
import transient_reference as core


FIELDS = {"id", "beta", "diffusion", "reset", "refractory", "kind",
          "coordinate", "time", "temperature", "hit_cost", "terminal_cost"}


def positive_difference(left, right):
    """Reject severely unresolved subtraction; do not create a zero probability."""
    difference = left-right
    if (not all(math.isfinite(v) for v in (left, right, difference))
            or right < 0 or difference <= 0
            or difference <= 2**-20*(left+right)):
        raise ArithmeticError("positive probability difference is underresolved")
    return difference


def passage_survival(model, distance, time):
    """Evaluate the positive finite-time survival without subtracting CDF from 1."""
    if time <= 0:
        return 1.0
    sigma = math.sqrt(2*model.diffusion*time)
    travel = model.beta*time
    if not 0 < sigma < math.inf or not math.isfinite(travel):
        raise ArithmeticError("first-passage scale is not representable")
    z, w = (travel-distance)/sigma, (travel+distance)/sigma
    if z >= 0:
        difference = positive_difference(erfcx(z/math.sqrt(2)), erfcx(w/math.sqrt(2)))
        result = .5*math.exp(-.5*z*z)*difference
    else:
        tail = (.5*math.exp(-.5*z*z)*erfcx(w/math.sqrt(2)) if model.beta >= 0
                else math.exp(model.beta*distance/model.diffusion)*ndtr(-w))
        result = positive_difference(ndtr(-z), tail)
    if not math.isfinite(result) or not 0 < result <= 1:
        raise ArithmeticError("positive survival probability is not representable")
    return float(result)


def count_probabilities(law):
    count, model = law.terms, law.model
    tails = [1.0] + [law.count_tail(n) for n in range(1, count+1)] + [0.0]
    survivals = [0.0] + [passage_survival(model, law.x+(n-1)*model.reset,
        law.time-(n-1)*model.refractory) for n in range(1, count+1)] + [1.0]
    result = []
    for n in range(count+1):
        if n and law.time-(n-1)*model.refractory <= 0:
            result.append(0.0)
        elif tails[n]+tails[n+1] <= survivals[n]+survivals[n+1]:
            result.append(positive_difference(tails[n], tails[n+1]))
        else:
            result.append(positive_difference(survivals[n+1], survivals[n]))
    if not all(0 <= p <= 1 for p in result):
        raise ArithmeticError("invalid unrenormalized count probabilities")
    return result


def entropy_kernel(log_ratio):
    """exp(t)*t-exp(t)+1, using its stable local power series."""
    if abs(log_ratio) < .01:
        term = .5*log_ratio*log_ratio
        terms = [term]
        for n in range(2, 18):
            term *= log_ratio*n/((n+1)*(n-1))
            terms.append(term)
        return math.fsum(terms)
    return math.exp(log_ratio)*log_ratio-math.expm1(log_ratio)


def cdf_derivatives(model, distance, time):
    if time <= 0:
        return 0.0, 0.0, 0.0
    beta, diffusion = model.beta, model.diffusion
    sigma = math.sqrt(2*diffusion*time)
    if not 0 < sigma < math.inf:
        raise ArithmeticError("first-passage scale is not representable")
    z = (beta*time-distance)/sigma
    phi = math.exp(-.5*z*z)/math.sqrt(2*math.pi)
    if beta >= 0:
        tail = .5*math.exp(-.5*z*z)*erfcx(
            (beta*time+distance)/(math.sqrt(2)*sigma))
    else:
        tail = math.exp(beta*distance/diffusion)*ndtr(-(beta*time+distance)/sigma)
    b = beta/diffusion
    first = b*tail-2*phi/sigma
    second = b*b*tail-b*phi/sigma-2*z*phi/(sigma*sigma)
    temporal = core.passage_density(model, distance, time)
    if not all(math.isfinite(x) for x in (first, second, temporal)):
        raise ArithmeticError("analytic CDF derivatives are not representable")
    return first, second, temporal


def evaluate_control(case, *, max_terms=64):
    """Evaluate value, optimal count law and feedback at the supplied initial state."""
    if type(case) is not dict or set(case) != FIELDS:
        raise ValueError("exact declared case fields required")
    if type(case["id"]) is not str or not 1 <= len(case["id"]) <= 128:
        raise ValueError("bounded nonempty case id required")
    if type(max_terms) is not int or not 1 <= max_terms <= 64:
        raise ValueError("max_terms must be an integer in [1,64]")
    temperature = core.real(case["temperature"], "temperature")
    hit_cost = core.real(case["hit_cost"], "hit_cost")
    terminal = core.real(case["terminal_cost"], "terminal_cost")
    if temperature < sys.float_info.min:
        raise ValueError("positive normal binary64 temperature required")
    model = core.ConstantClockModel(case["beta"], case["diffusion"], 1.0,
                                   case["reset"], case["refractory"])
    if not math.isfinite(model.beta/model.diffusion):
        raise ArithmeticError("drift to diffusion ratio is not representable")
    law = core.TransientLaw(model, case["kind"], case["coordinate"], case["time"],
                           max_terms=max_terms)
    count = law.terms
    log_q = -hit_cost/temperature if count else 0.0
    if not math.isfinite(log_q) or abs(log_q)*count > 512:
        raise ValueError("complete log-weight span exceeds the fixed binary64 domain")
    if count and hit_cost != 0 and log_q == 0:
        raise ArithmeticError("nonzero cost ratio underflowed")
    probabilities = count_probabilities(law)
    if abs(log_q)*count <= .25:
        adjustment = math.fsum(p*math.expm1(n*log_q)
                              for n, p in enumerate(probabilities))
        log_psi = math.log1p(adjustment)
    else:
        shift = max(0.0, count*log_q)
        scaled = math.fsum(p*math.exp(n*log_q-shift)
                          for n, p in enumerate(probabilities))
        if not scaled > 0:
            raise ArithmeticError("positive partition is not representable")
        log_psi = shift+math.log(scaled)
    psi = math.exp(log_psi)
    log_ratios = [n*log_q-log_psi for n in range(count+1)]
    optimal = [p*math.exp(eta) for p, eta in zip(probabilities, log_ratios)]
    passive_moments = dict(mean=math.fsum(n*p for n, p in enumerate(probabilities)),
        second_moment=math.fsum(n*n*p for n, p in enumerate(probabilities)))
    optimal_moments = dict(mean=math.fsum(n*p for n, p in enumerate(optimal)),
        second_moment=math.fsum(n*n*p for n, p in enumerate(optimal)))
    kl = math.fsum(p*entropy_kernel(eta) for p, eta in zip(probabilities, log_ratios))
    reverse_kl = math.fsum(p*entropy_kernel(-eta) for p, eta in zip(optimal, log_ratios))
    passive_regret = temperature*reverse_kl
    if count and log_q and (min(kl, reverse_kl) <= 0 or min(
            temperature*kl, passive_regret) <= 0):
        raise ArithmeticError("strictly positive entropy or energy underflowed")
    derivative_rows = []
    if log_q:
        log_factor = math.log(abs(math.expm1(log_q)))
        sign = 1.0 if log_q > 0 else -1.0
        for n in range(1, count+1):
            distance = law.x+(n-1)*model.reset
            remaining = law.time-(n-1)*model.refractory
            partials = cdf_derivatives(model, distance, remaining)
            coefficient = sign*math.exp(log_factor+(n-1)*log_q-log_psi)
            derivative_rows.append(tuple(coefficient*x for x in partials))
    rx, rxx, rt = (math.fsum(row[i] for row in derivative_rows) for i in range(3))
    vx, vxx, vt = -temperature*rx, -temperature*(rxx-rx*rx), -temperature*rt
    value = terminal-temperature*log_psi
    baseline = terminal+hit_cost*passive_moments["mean"]
    energy = temperature*kl
    objective = terminal+hit_cost*optimal_moments["mean"]+energy
    active = case["kind"] == "active"
    result = dict(id=case["id"], complete_event_bound=count, atoms=law.atoms,
        counts=[dict(number=n, passive=p, optimal=optimal[n])
                for n, p in enumerate(probabilities)],
        psi=psi, log_psi=log_psi, value=value, baseline=baseline,
        passive_moments=passive_moments, optimal_moments=optimal_moments,
        kl=kl, energy_cost=energy, objective=objective, passive_regret=passive_regret,
        psi_T=psi*rt, V_T=vt,
        psi_x=psi*rx if active else None, psi_xx=psi*rxx if active else None,
        V_x=vx if active else None, V_xx=vxx if active else None,
        psi_z=None if active else psi*rt, V_z=None if active else vt,
        u_star=2*model.diffusion*rx if active else 0.0,
        Z=math.sqrt(2*model.diffusion)*vx if active else 0.0,
        linear_residual=psi*(rt+model.beta*rx-model.diffusion*rxx) if active else 0.0,
        hjb_residual=(vt+model.beta*vx-model.diffusion*vxx
            +model.diffusion/temperature*vx*vx) if active else 0.0,
        counters=dict(cdf_queries=count, survival_queries=count, derivative_terms=len(derivative_rows),
                      entropy_series_order=18, time_steps=0, sampled_paths=0,
                      dense_solves=0, policy_iterations=0))
    scalar_values = [v for v in result.values() if isinstance(v, (int, float))]
    scalar_values += list(passive_moments.values())+list(optimal_moments.values())
    scalar_values += probabilities+optimal
    if not all(math.isfinite(v) for v in scalar_values):
        raise ArithmeticError("control output is not representable")
    if kl < 0 or passive_regret < 0:
        raise ArithmeticError("negative entropy divergence")
    return result
