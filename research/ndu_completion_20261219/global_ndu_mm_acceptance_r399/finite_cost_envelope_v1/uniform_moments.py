"""Bounded paired moments and uniform continuous NDU bounds.

Physical joint-law, fixed-cohort, affinity and measurement premises are external.
Arithmetic traces are retained for the active batch; completed batches retain
exact sufficient statistics and row commitments. No observations are collected.
"""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

from finite_cost_envelope import _Arithmetic, _identifier, _require

MAX_ROWS = 16_384
MAX_DIMENSION = 16
BATCH_ROWS = 64
MAX_TOTAL_OPERATIONS = 5_100_000


@dataclass(frozen=True)
class JointReading:
    row_id: str
    evidence_id: str
    values: tuple
    error_radii: tuple


@dataclass(frozen=True)
class UniformPortfolioRequest:
    law_id: str
    encoder_id: str
    cohort_id: str
    payoff_contract_id: str
    dimension: int
    fixed_n: int
    support_low: Fraction
    support_high: Fraction
    beta: Fraction
    delta: Fraction
    statistical_alpha: Fraction
    measurement_alpha: Fraction
    confidence_exponent: int
    confidence_radius: Fraction
    root_precision_bits: int
    readings: tuple


def _admit(request, weights, arithmetic):
    _require(type(request) is UniformPortfolioRequest, "expected UniformPortfolioRequest")
    for field in ("law_id", "encoder_id", "cohort_id", "payoff_contract_id"):
        _identifier(getattr(request, field), field)
    for field, low, high in (("dimension", 1, MAX_DIMENSION),
                             ("fixed_n", 1, MAX_ROWS),
                             ("confidence_exponent", 0, 512),
                             ("root_precision_bits", 0, 64)):
        value = getattr(request, field)
        _require(type(value) is int and low <= value <= high, field + " outside cap")
    for field in ("support_low", "support_high", "beta", "delta",
                  "statistical_alpha", "measurement_alpha", "confidence_radius"):
        arithmetic.check(getattr(request, field), field)
    _require(request.support_low <= request.support_high, "reversed common support")
    _require(request.beta >= 0 and request.delta > 0, "invalid risk parameters")
    _require(0 < request.statistical_alpha < 1 and request.measurement_alpha >= 0,
             "invalid failure budgets")
    alpha = arithmetic.add(request.statistical_alpha, request.measurement_alpha)
    _require(alpha < 1, "joint failure budget reaches one")
    _require(request.confidence_radius >= 0, "negative confidence radius")
    d = request.dimension
    coordinate_count = d + d * (d + 1) // 2
    _require((1 << request.confidence_exponent) * request.statistical_alpha.numerator
             >= 2 * coordinate_count * request.statistical_alpha.denominator,
             "exponent does not cover every joint-moment coordinate")
    witness = arithmetic.mul(Fraction(2 * request.fixed_n),
                             arithmetic.mul(request.confidence_radius,
                                            request.confidence_radius))
    _require(witness >= request.confidence_exponent, "insufficient confidence radius")
    _require(type(request.readings) is tuple and len(request.readings) == request.fixed_n,
             "complete frozen row denominator required")
    _require(type(weights) is tuple and len(weights) == d, "wrong simplex dimension")
    total = Fraction(0)
    for weight in weights:
        arithmetic.check(weight, "weight")
        _require(weight >= 0, "negative simplex weight")
        total = arithmetic.add(total, weight)
    _require(total == 1, "weights do not sum exactly to one")
    _require(request.fixed_n * (d * d + 3 * d + 3) + 2000
             <= MAX_TOTAL_OPERATIONS, "total operation budget exceeded")
    return coordinate_count, alpha


def _row_bytes(row):
    return json.dumps(
        [row.row_id, row.evidence_id,
         [[str(x.numerator), str(x.denominator)] for x in row.values],
         [[str(x.numerator), str(x.denominator)] for x in row.error_radii]],
        ensure_ascii=True, separators=(",", ":"),
    ).encode("ascii")


def _operation_total(journal):
    return (sum(batch["checked_operations"] for batch in journal["completed_batches"])
            + sum(journal.get(stage, {}).get("checked_operations", 0)
                  for stage in ("admission", "active_batch", "final_arithmetic")))


def bound_uniform_portfolio(request, weights, *, journal):
    """Accumulate a complete paired cohort; bound an adaptively chosen weight."""
    _require(type(journal) is dict and not journal, "a fresh empty journal is required")
    journal.update(status="STARTED", request=request, weights=weights,
                   completed_batches=[], completed_rows=0, arithmetic_total=0,
                   physical_law_admitted=False, physical_affinity_admitted=False,
                   fixed_iid_cohort_admitted=False, measurement_coverage_admitted=False,
                   paid_cost_admitted=False)
    try:
        journal["admission"] = {}
        arithmetic = _Arithmetic(journal["admission"])
        coordinate_count, alpha = _admit(request, weights, arithmetic)
        width = arithmetic.sub(request.support_high, request.support_low)
        center = arithmetic.div(arithmetic.add(request.support_low, request.support_high),
                                Fraction(2))
        d, n = request.dimension, request.fixed_n
        pairs = tuple((i, j) for i in range(d) for j in range(i, d))
        sums = [Fraction(0) for _ in range(d)]
        products = [Fraction(0) for _ in pairs]
        radius_sum = radius_square_sum = Fraction(0)
        seen = set()
        cohort_hash = hashlib.sha256()
        for start in range(0, n, BATCH_ROWS):
            journal["active_batch"] = {"start": start, "completed_rows": 0}
            arithmetic = _Arithmetic(journal["active_batch"])
            end = min(n, start + BATCH_ROWS)
            for row in request.readings[start:end]:
                _require(type(row) is JointReading, "invalid paired reading")
                _identifier(row.row_id, "row_id")
                _identifier(row.evidence_id, "evidence_id")
                _require(row.row_id not in seen, "duplicate paired row")
                _require(type(row.values) is tuple and len(row.values) == d
                         and type(row.error_radii) is tuple and len(row.error_radii) == d,
                         "incomplete paired columns")
                for value, radius in zip(row.values, row.error_radii):
                    arithmetic.check(value, "observed value")
                    arithmetic.check(radius, "measurement radius")
                    _require(request.support_low <= value <= request.support_high,
                             "observed value outside common support")
                    _require(radius >= 0, "negative measurement radius")
                centered = tuple(arithmetic.sub(value, center) for value in row.values)
                for i in range(d):
                    sums[i] = arithmetic.add(sums[i], centered[i])
                for index, (i, j) in enumerate(pairs):
                    products[index] = arithmetic.add(
                        products[index], arithmetic.mul(centered[i], centered[j]))
                radius = max(row.error_radii)
                radius_sum = arithmetic.add(radius_sum, radius)
                radius_square_sum = arithmetic.add(
                    radius_square_sum, arithmetic.mul(radius, radius))
                raw = _row_bytes(row)
                cohort_hash.update(len(raw).to_bytes(8, "big"))
                cohort_hash.update(raw)
                seen.add(row.row_id)
                journal["active_batch"]["completed_rows"] += 1
            operations = journal["active_batch"]["checked_operations"]
            _require(operations == (end - start) * (2 * d + 2 * len(pairs) + 3),
                     "unexpected paired-moment operation count")
            journal["completed_batches"].append({
                "start": start, "end": end, "checked_operations": operations,
                "cohort_prefix_sha256": cohort_hash.hexdigest(),
                "centered_sums": tuple(sums), "upper_triangle_sums": tuple(products),
                "radius_sum": radius_sum, "radius_square_sum": radius_square_sum,
            })
            journal["completed_rows"] = end
            del journal["active_batch"]
        journal["final_arithmetic"] = {}
        arithmetic = _Arithmetic(journal["final_arithmetic"])
        divisor = Fraction(n)
        mean_z = tuple(arithmetic.div(value, divisor) for value in sums)
        matrix = [[Fraction(0) for _ in range(d)] for _ in range(d)]
        for (i, j), value in zip(pairs, products):
            matrix[i][j] = matrix[j][i] = arithmetic.div(value, divisor)
        weighted_mean = Fraction(0)
        for weight, value in zip(weights, mean_z):
            weighted_mean = arithmetic.add(weighted_mean, arithmetic.mul(weight, value))
        projected = []
        for row in matrix:
            value = Fraction(0)
            for weight, entry in zip(weights, row):
                value = arithmetic.add(value, arithmetic.mul(weight, entry))
            projected.append(value)
        second = Fraction(0)
        for weight, value in zip(weights, projected):
            second = arithmetic.add(second, arithmetic.mul(weight, value))
        variance = arithmetic.sub(second, arithmetic.mul(weighted_mean, weighted_mean))
        _require(variance >= 0, "negative exact empirical variance")
        mean = arithmetic.add(center, weighted_mean)
        means = tuple(arithmetic.add(center, value) for value in mean_z)
        covariance = tuple(arithmetic.sub(value, arithmetic.mul(mu, weighted_mean))
                           for value, mu in zip(projected, mean_z))
        r1 = arithmetic.div(radius_sum, divisor)
        r2_squared = arithmetic.div(radius_square_sum, divisor)
        r2 = arithmetic.root(r2_squared, request.root_precision_bits)
        width2 = arithmetic.mul(width, width)
        tau = min(Fraction(1), request.confidence_radius)
        mean_error = min(width, arithmetic.add(arithmetic.mul(width, tau), r1))
        variance_error = min(
            arithmetic.div(width2, Fraction(4)),
            arithmetic.add(
                arithmetic.mul(Fraction(3, 2), arithmetic.mul(width2, tau)),
                arithmetic.mul(width, r2[1])),
        )
        if request.beta == 0:
            risk_root = None
            value_interval = (mean, mean)
            gradients = tuple((mu, mu) for mu in means)
            error_upper = mean_error
        else:
            risk_root = arithmetic.root(
                arithmetic.add(Fraction(1), arithmetic.div(variance, request.delta)),
                request.root_precision_bits)
            _require(risk_root[0] >= 1, "invalid positive risk root")
            scale = arithmetic.mul(request.beta, request.delta)
            penalties = tuple(arithmetic.mul(scale, arithmetic.sub(root, Fraction(1)))
                              for root in risk_root)
            value_interval = (arithmetic.sub(mean, penalties[1]),
                              arithmetic.sub(mean, penalties[0]))
            gradients = []
            for mu, cov in zip(means, covariance):
                numerator = arithmetic.mul(request.beta, cov)
                quotient = tuple(arithmetic.div(numerator, root) for root in risk_root)
                gradients.append((arithmetic.sub(mu, max(quotient)),
                                  arithmetic.sub(mu, min(quotient))))
            error_root = arithmetic.root(
                arithmetic.add(Fraction(1), arithmetic.div(variance_error, request.delta)),
                request.root_precision_bits)
            error_upper = arithmetic.add(
                mean_error, arithmetic.mul(scale, arithmetic.sub(error_root[1], Fraction(1))))
            gradients = tuple(gradients)
        support = Fraction(0)
        for weight, interval in zip(weights, gradients):
            support = arithmetic.add(support, arithmetic.mul(weight, interval[0]))
        gap = arithmetic.sub(max(interval[1] for interval in gradients), support)
        _require(gap >= 0, "negative empirical simplex gap")
        population_regret = arithmetic.add(gap, arithmetic.mul(Fraction(2), error_upper))
        journal.update(
            status="CONDITIONAL_UNIFORM_PORTFOLIO_BOUND_COMPLETE",
            coordinate_count=coordinate_count, joint_failure_budget=alpha,
            cohort_sha256=cohort_hash.hexdigest(), empirical_mean=mean,
            empirical_variance=variance, empirical_asset_means=means,
            centered_raw_moments=tuple(tuple(row) for row in matrix),
            covariance_with_payoff=covariance, empirical_risk_root=risk_root,
            gradient_intervals=gradients, empirical_ndu_interval=value_interval,
            empirical_regret_upper=gap, measurement_radius_mean=r1,
            measurement_radius_rms_interval=r2, mean_error_upper=mean_error,
            variance_error_upper=variance_error, uniform_ndu_error_upper=error_upper,
            population_regret_upper=population_regret,
            selected_population_ndu_interval=(
                arithmetic.sub(value_interval[0], error_upper),
                arithmetic.add(value_interval[1], error_upper)),
        )
        journal["arithmetic_total"] = _operation_total(journal)
        _require(journal["arithmetic_total"] <= MAX_TOTAL_OPERATIONS,
                 "total operation budget exceeded")
        return journal
    except Exception as error:
        journal.update(status="FAILED_PREFIX_RETAINED",
                       arithmetic_total=_operation_total(journal),
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
