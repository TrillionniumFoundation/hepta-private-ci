"""Exact, conditional NDU enclosures for a complete frozen finite policy class."""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt
import re

MAX_POLICIES = 16
MAX_ATTEMPTS = 256
MAX_FRACTION_BITS = 256
MAX_OPERATIONS = 50_000
_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,128}\Z")


class EnvelopeError(ValueError):
    pass


@dataclass(frozen=True)
class AttemptInterval:
    attempt_id: str
    evidence_id: str
    lower: Fraction
    upper: Fraction


@dataclass(frozen=True)
class Candidate:
    policy_id: str
    attempts: tuple


@dataclass(frozen=True)
class EnvelopeRequest:
    law_id: str
    policy_class_id: str
    beta: Fraction
    delta: Fraction
    support_low: Fraction
    support_high: Fraction
    fixed_n: int
    statistical_alpha: Fraction
    interval_failure_budget: Fraction
    confidence_exponent: int
    confidence_radius: Fraction
    root_precision_bits: int
    candidates: tuple
    selected_policy_id: str


def _require(condition, message):
    if not condition:
        raise EnvelopeError(message)


def _identifier(value, name):
    _require(type(value) is str and _ID.fullmatch(value) is not None,
             name + " must be a bounded ASCII identifier")


def _rational(value, name):
    _require(type(value) is Fraction, name + " must be an exact Fraction")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    _require(bits <= MAX_FRACTION_BITS, name + " exceeds the fraction bit cap")
    return bits


class _Arithmetic:
    def __init__(self, journal):
        self.journal = journal
        journal.update(operations=[], checked_operations=0,
                       max_fraction_bits=0, root_calls=0)

    def check(self, value, name):
        bits = _rational(value, name)
        self.journal["max_fraction_bits"] = max(
            self.journal["max_fraction_bits"], bits)
        return value

    def begin(self, operation, operands):
        _require(self.journal["checked_operations"] < MAX_OPERATIONS,
                 "arithmetic operation cap exhausted")
        entry = {"operation": operation, "operands": operands}
        self.journal["operations"].append(entry)
        self.journal["checked_operations"] += 1
        return entry

    def binary(self, operation, left, right):
        self.check(left, "left operand")
        self.check(right, "right operand")
        entry = self.begin(operation, (left, right))
        if operation == "add":
            value = left + right
        elif operation == "sub":
            value = left - right
        elif operation == "mul":
            value = left * right
        elif operation == "div":
            _require(right != 0, "zero divisor")
            value = left / right
        else:
            raise EnvelopeError("unknown arithmetic operation")
        entry["result"] = value
        return self.check(value, "arithmetic result")

    def add(self, left, right):
        return self.binary("add", left, right)

    def sub(self, left, right):
        return self.binary("sub", left, right)

    def mul(self, left, right):
        return self.binary("mul", left, right)

    def div(self, left, right):
        return self.binary("div", left, right)

    def root(self, value, precision):
        self.check(value, "root radicand")
        _require(value >= 0, "negative root radicand")
        entry = self.begin("sqrt_dyadic_enclosure", (value, precision))
        self.journal["root_calls"] += 1
        scale = 1 << precision
        numerator = value.numerator << (2 * precision)
        quotient = numerator // value.denominator
        root = isqrt(quotient)
        low = self.check(Fraction(root, scale), "root lower")
        exact = root * root * value.denominator == numerator
        high = self.check(Fraction(root if exact else root + 1, scale), "root upper")
        entry.update(scaled_integer_quotient=quotient, result=(low, high))
        return low, high


def _admit(request, arithmetic):
    _require(type(request) is EnvelopeRequest, "expected EnvelopeRequest")
    for name in ("law_id", "policy_class_id", "selected_policy_id"):
        _identifier(getattr(request, name), name)
    for name in ("beta", "delta", "support_low", "support_high",
                 "statistical_alpha", "interval_failure_budget", "confidence_radius"):
        arithmetic.check(getattr(request, name), name)
    for name, low, high in (("fixed_n", 1, MAX_ATTEMPTS),
                            ("root_precision_bits", 0, 64),
                            ("confidence_exponent", 0, 512)):
        value = getattr(request, name)
        _require(type(value) is int and low <= value <= high, name + " outside cap")
    _require(type(request.candidates) is tuple and
             1 <= len(request.candidates) <= MAX_POLICIES, "invalid candidate tuple")
    _require(request.beta >= 0 and request.delta > 0, "invalid risk parameters")
    _require(request.support_low <= request.support_high, "reversed support")
    width = arithmetic.sub(request.support_high, request.support_low)
    _require(arithmetic.mul(request.beta, width) <= 1, "beta times support width exceeds one")
    alpha, cost_alpha = request.statistical_alpha, request.interval_failure_budget
    _require(0 < alpha < 1 and cost_alpha >= 0 and
             arithmetic.add(alpha, cost_alpha) < 1, "invalid joint failure budget")
    exponent, radius = request.confidence_exponent, request.confidence_radius
    _require(radius >= 0, "negative confidence radius")
    _require((1 << exponent) * alpha.numerator >=
             4 * len(request.candidates) * alpha.denominator,
             "confidence exponent does not cover the complete candidate class")
    _require(arithmetic.mul(Fraction(2 * request.fixed_n),
                            arithmetic.mul(radius, radius)) >= exponent,
             "confidence radius does not cover the exponent witness")
    policies, attempts = set(), set()
    for candidate in request.candidates:
        _require(type(candidate) is Candidate, "invalid candidate type")
        _identifier(candidate.policy_id, "policy_id")
        _require(candidate.policy_id not in policies, "duplicate policy identifier")
        policies.add(candidate.policy_id)
        _require(type(candidate.attempts) is tuple and
                 len(candidate.attempts) == request.fixed_n, "incomplete attempt denominator")
        for attempt in candidate.attempts:
            _require(type(attempt) is AttemptInterval, "invalid attempt type")
            _identifier(attempt.attempt_id, "attempt_id")
            _identifier(attempt.evidence_id, "evidence_id")
            _require(attempt.attempt_id not in attempts, "duplicate original attempt identifier")
            attempts.add(attempt.attempt_id)
            arithmetic.check(attempt.lower, "interval lower")
            arithmetic.check(attempt.upper, "interval upper")
            _require(request.support_low <= attempt.lower <= attempt.upper <= request.support_high,
                     "attempt interval outside support or reversed")
    _require(request.selected_policy_id in policies, "selected policy is not completely evaluated")
    return width


def _endpoint(candidate, field, request, center, risk_scale, arithmetic):
    total = square_total = Fraction(0)
    for attempt in candidate.attempts:
        value = getattr(attempt, field)
        total = arithmetic.add(total, value)
        centered = arithmetic.sub(value, center)
        square_total = arithmetic.add(square_total, arithmetic.mul(centered, centered))
    mean = arithmetic.div(total, Fraction(request.fixed_n))
    second = arithmetic.div(square_total, Fraction(request.fixed_n))
    offset = arithmetic.sub(mean, center)
    variance = arithmetic.sub(second, arithmetic.mul(offset, offset))
    _require(variance >= 0, "negative exact empirical variance")
    roots = arithmetic.root(arithmetic.add(Fraction(1), arithmetic.div(variance, request.delta)),
                            request.root_precision_bits)
    penalties = tuple(arithmetic.mul(risk_scale, arithmetic.sub(root, Fraction(1)))
                      for root in roots)
    return {"mean": mean, "centered_second_moment": second, "variance": variance,
            "root_interval": roots,
            "ndu_interval": (arithmetic.sub(mean, penalties[1]),
                             arithmetic.sub(mean, penalties[0]))}


def enclose_candidates(request, *, journal):
    """Return conditional intervals; preserve the first failure and computed prefix."""
    _require(type(journal) is dict and not journal, "a fresh empty journal is required")
    journal.update(status="STARTED", request=request, policy_results=[],
                   physical_law_admitted=False, paid_cost_admitted=False,
                   physical_information_admitted=False)
    arithmetic = _Arithmetic(journal)
    try:
        width = _admit(request, arithmetic)
        center = arithmetic.div(arithmetic.add(request.support_low, request.support_high), Fraction(2))
        variance_max = arithmetic.div(arithmetic.mul(width, width), Fraction(4))
        risk_scale = arithmetic.mul(request.beta, request.delta)
        radius = request.confidence_radius
        mean_radius = min(width, arithmetic.mul(width, radius))
        second_radius = min(variance_max, arithmetic.mul(variance_max, radius))
        variance_radius = min(variance_max, arithmetic.add(
            second_radius, arithmetic.mul(width, mean_radius)))
        roots = arithmetic.root(arithmetic.add(Fraction(1),
                                arithmetic.div(variance_radius, request.delta)),
                                request.root_precision_bits)
        error = arithmetic.add(mean_radius, arithmetic.mul(
            risk_scale, arithmetic.sub(roots[1], Fraction(1))))
        journal.update(statistical_error_upper=error, mean_radius=mean_radius,
                       centered_second_moment_radius=second_radius,
                       variance_radius=variance_radius, statistical_root_interval=roots)
        for candidate in request.candidates:
            lower = _endpoint(candidate, "lower", request, center, risk_scale, arithmetic)
            upper = _endpoint(candidate, "upper", request, center, risk_scale, arithmetic)
            population_low = max(request.support_low,
                                 arithmetic.sub(lower["ndu_interval"][0], error))
            population_high = min(request.support_high,
                                  arithmetic.add(upper["ndu_interval"][1], error))
            _require(population_low <= population_high, "empty population enclosure")
            journal["policy_results"].append({"policy_id": candidate.policy_id,
                "empirical_lower_endpoint": lower, "empirical_upper_endpoint": upper,
                "population_interval": (population_low, population_high)})
        rows = journal["policy_results"]
        selected = next(row for row in rows if row["policy_id"] == request.selected_policy_id)
        best_upper = max(row["population_interval"][1] for row in rows)
        journal.update(regret_upper=arithmetic.sub(best_upper, selected["population_interval"][0]),
            lower_bound_winner_id=max(rows, key=lambda row: row["population_interval"][0])["policy_id"],
            joint_failure_budget=arithmetic.add(request.statistical_alpha, request.interval_failure_budget),
            comparison_scope="complete_frozen_evaluated_finite_class",
            sampling_contract="fixed_n_target_law_iid_within_each_policy_column",
            status="CONDITIONAL_ENCLOSURES_COMPLETE")
        return journal
    except Exception as error:
        journal.update(status="FAILED_PREFIX_RETAINED",
                       first_error={"type": type(error).__name__, "message": str(error)})
        raise
