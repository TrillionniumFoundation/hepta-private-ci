"""Conditional continuous-simplex bounds for an actual affine finite-scenario law.

The caller establishes the physical law, paired scenarios and affine execution.
The exact arithmetic and dyadic roots are shared with finite_cost_envelope.py.
"""

from dataclasses import dataclass
from fractions import Fraction

from finite_cost_envelope import _Arithmetic, _identifier, _require


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    probability: Fraction
    offset: Fraction
    returns: tuple


@dataclass(frozen=True)
class AffineSimplexRequest:
    law_id: str
    beta: Fraction
    delta: Fraction
    weights: tuple
    scenarios: tuple
    root_precision_bits: int = 32
    exact_risk_root: object = None


def _admit(request, arithmetic):
    _require(type(request) is AffineSimplexRequest, "expected AffineSimplexRequest")
    _identifier(request.law_id, "law_id")
    arithmetic.check(request.beta, "beta")
    arithmetic.check(request.delta, "delta")
    _require(request.beta >= 0 and request.delta > 0, "invalid risk parameters")
    _require(type(request.root_precision_bits) is int
             and 0 <= request.root_precision_bits <= 64, "invalid root precision")
    _require(type(request.weights) is tuple and 1 <= len(request.weights) <= 16,
             "invalid simplex dimension")
    _require(type(request.scenarios) is tuple and 1 <= len(request.scenarios) <= 256,
             "invalid finite scenario population")
    total = Fraction(0)
    for weight in request.weights:
        arithmetic.check(weight, "weight")
        _require(weight >= 0, "negative simplex weight")
        total = arithmetic.add(total, weight)
    _require(total == 1, "simplex weights do not sum exactly to one")
    probability = Fraction(0)
    names = set()
    for row in request.scenarios:
        _require(type(row) is Scenario, "invalid scenario type")
        _identifier(row.scenario_id, "scenario_id")
        _require(row.scenario_id not in names, "duplicate paired scenario")
        names.add(row.scenario_id)
        arithmetic.check(row.probability, "probability")
        arithmetic.check(row.offset, "offset")
        _require(row.probability > 0, "nonpositive scenario probability")
        _require(type(row.returns) is tuple
                 and len(row.returns) == len(request.weights), "scenario dimension mismatch")
        for value in row.returns:
            arithmetic.check(value, "scenario return")
        probability = arithmetic.add(probability, row.probability)
    _require(probability == 1, "scenario probabilities do not sum exactly to one")
    if request.exact_risk_root is not None:
        arithmetic.check(request.exact_risk_root, "exact risk root")
        _require(request.beta > 0 and request.exact_risk_root >= 1,
                 "risk root witness requires positive beta and root at least one")


def bound_affine_simplex(request, *, journal):
    """Enclose a candidate NDU and its gap to the whole fixed-law simplex optimum."""
    _require(type(journal) is dict and not journal, "a fresh empty journal is required")
    journal.update(status="STARTED", request=request, scenario_results=[],
                   physical_law_admitted=False, paid_cost_admitted=False,
                   physical_affine_execution_admitted=False,
                   scope="continuous_simplex_fixed_joint_finite_scenario_affine_law")
    arithmetic = _Arithmetic(journal)
    try:
        _admit(request, arithmetic)
        count = len(request.weights)
        mean = second = Fraction(0)
        returns_mean = [Fraction(0) for _ in range(count)]
        raw_cross = [Fraction(0) for _ in range(count)]
        for row in request.scenarios:
            payoff = row.offset
            for weight, value in zip(request.weights, row.returns):
                payoff = arithmetic.add(payoff, arithmetic.mul(weight, value))
            weighted_payoff = arithmetic.mul(row.probability, payoff)
            mean = arithmetic.add(mean, weighted_payoff)
            second = arithmetic.add(second, arithmetic.mul(weighted_payoff, payoff))
            for i, value in enumerate(row.returns):
                weighted_return = arithmetic.mul(row.probability, value)
                returns_mean[i] = arithmetic.add(returns_mean[i], weighted_return)
                raw_cross[i] = arithmetic.add(
                    raw_cross[i], arithmetic.mul(weighted_return, payoff))
            journal["scenario_results"].append(
                {"scenario_id": row.scenario_id, "payoff": payoff})
        variance = arithmetic.sub(second, arithmetic.mul(mean, mean))
        _require(variance >= 0, "negative exact variance")
        covariance = tuple(arithmetic.sub(raw_cross[i],
                           arithmetic.mul(returns_mean[i], mean))
                           for i in range(count))
        journal.update(mean=mean, raw_second_moment=second, variance=variance,
                       returns_mean=tuple(returns_mean), raw_cross=tuple(raw_cross),
                       covariance_with_payoff=covariance)
        if request.beta == 0:
            roots = None
            value_interval = (mean, mean)
            gradients = [(value, value) for value in returns_mean]
        else:
            radicand = arithmetic.add(Fraction(1), arithmetic.div(variance, request.delta))
            if request.exact_risk_root is None:
                roots = arithmetic.root(radicand, request.root_precision_bits)
            else:
                witness = request.exact_risk_root
                _require(arithmetic.mul(witness, witness) == radicand,
                         "incorrect exact risk root witness")
                roots = (witness, witness)
            _require(roots[0] >= 1, "positive normalized risk root required")
            scale = arithmetic.mul(request.beta, request.delta)
            penalties = tuple(arithmetic.mul(scale, arithmetic.sub(root, Fraction(1)))
                              for root in roots)
            value_interval = (arithmetic.sub(mean, penalties[1]),
                              arithmetic.sub(mean, penalties[0]))
            gradients = []
            for mu, cov in zip(returns_mean, covariance):
                numerator = arithmetic.mul(request.beta, cov)
                endpoints = tuple(arithmetic.div(numerator, root) for root in roots)
                gradients.append((arithmetic.sub(mu, max(endpoints)),
                                  arithmetic.sub(mu, min(endpoints))))
        support_lower = Fraction(0)
        for weight, gradient in zip(request.weights, gradients):
            support_lower = arithmetic.add(
                support_lower, arithmetic.mul(weight, gradient[0]))
        gap = arithmetic.sub(max(x[1] for x in gradients), support_lower)
        _require(gap >= 0, "negative simplex linearization upper bound")
        journal.update(root_interval=roots, gradient_intervals=tuple(gradients),
                       ndu_interval=value_interval, regret_upper=gap,
                       optimum_ndu_interval=(
                           value_interval[0], arithmetic.add(value_interval[1], gap)),
                       exact_optimality=(gap == 0),
                       status="CONDITIONAL_AFFINE_SIMPLEX_BOUND_COMPLETE")
        return journal
    except Exception as error:
        journal.update(status="FAILED_PREFIX_RETAINED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
