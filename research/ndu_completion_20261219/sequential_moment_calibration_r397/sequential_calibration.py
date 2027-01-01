"""Bounded rational calibration algebra. Statistical and receipt admission are external.
Groups describe a submitted prefix; counts are claims, not verified physical identities.
Anchors are numerical witnesses and never settle unknown execution costs.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt

from joint_moment_state import Atom, Work, reduce_atoms, support, validate_moments

MAX_GROUPS = 64
MAX_COUNT = 1_000_000
MAX_DIMENSION = 8
MAX_PRECISION = 32
MAX_Q = 256


@dataclass(frozen=True)
class ReceiptGroup:
    count: int
    next_state: int
    discount_anchor: F
    fee_anchor: F
    lower: tuple
    upper: tuple
    settled: bool


@dataclass(frozen=True)
class CalibratedMoments:
    moments: object
    errors: tuple
    radius: tuple
    unresolved_width: tuple
    submitted_count: int
    unsettled_count: int
    allocation: F
    q: int
    normalized_outward_radius: F


def integer(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(label)
    return value


def vector(work, value, size, label):
    if type(value) is not tuple or len(value) != size:
        raise ValueError(label)
    for item in value:
        work.number(item)


def bounds(work, dimension, gamma_max, fee_max):
    integer(dimension, 1, MAX_DIMENSION, "dimension bound")
    support(work, gamma_max, fee_max)
    ga = work.op("mul", gamma_max, gamma_max)
    gb = work.op("mul", gamma_max, fee_max)
    cc = work.op("mul", fee_max, fee_max)
    return ((gamma_max,) * dimension + (ga,) * dimension
            + (gb,) * dimension + (fee_max, cc))


def outward_radius(alpha, epoch, key_count, positive_coordinates, count, precision, journal):
    with Work(journal, "sequential_outward_radius") as work:
        work.number(alpha)
        if not 0 < alpha < 1:
            raise ValueError("alpha outside (0,1)")
        integer(epoch, 1, MAX_COUNT, "epoch bound")
        integer(key_count, 1, MAX_COUNT, "key count bound")
        integer(positive_coordinates, 1, 3 * MAX_DIMENSION + 2, "coordinate count bound")
        integer(count, 1, MAX_COUNT, "submitted count; zero is not identified")
        integer(precision, 0, MAX_PRECISION, "precision bound")
        allocation = alpha
        for divisor in (epoch, epoch + 1, key_count, positive_coordinates, count, count + 1):
            allocation = work.op("div", allocation, F(divisor))
        q = 1
        while allocation.numerator * (1 << (q - 1)) < allocation.denominator:
            q += 1
            if q > MAX_Q:
                raise ValueError("integer logarithm iteration bound")
        numerator = q * (1 << (2 * precision))
        denominator = 2 * count
        root = isqrt(numerator // denominator)
        if root * root * denominator < numerator:
            root += 1
        normalized = work.number(min(F(1), F(root, 1 << precision)))
        journal.update(q=q, ceil_sqrt=root, sqrt_numerator=numerator,
                       sqrt_denominator=denominator, allocation=allocation,
                       integer_log_iterations=q - 1,
                       input_integer_bit_cap=256, internal_integer_bit_cap=513)
        return work.finish((allocation, q, normalized))


def calibrate(groups, dimension, gamma_max, fee_max, alpha, epoch,
              key_count, precision, sampling_bias, deployment_bias, journal):
    with Work(journal, "joint_moment_sequential_calibration") as work:
        upper = bounds(work, dimension, gamma_max, fee_max)
        size = len(upper)
        vector(work, sampling_bias, size, "sampling bias vector dimension")
        vector(work, deployment_bias, size, "deployment bias vector dimension")
        if any(value < 0 for value in sampling_bias):
            raise ValueError("negative sampling conditional-mean bias")
        if any(value < 0 for value in deployment_bias):
            raise ValueError("negative deployment conditional-mean bias")
        if type(groups) is not tuple or not 1 <= len(groups) <= MAX_GROUPS:
            raise ValueError("receipt group bound")
        atoms, widths = [], [F(0) for _ in upper]
        count, unsettled = 0, 0
        for group in groups:
            if type(group) is not ReceiptGroup or type(group.settled) is not bool:
                raise ValueError("exact ReceiptGroup and boolean status required")
            integer(group.count, 1, MAX_COUNT, "positive grouped physical count")
            integer(group.next_state, 0, dimension - 1, "anchor state index")
            work.number(group.discount_anchor)
            work.number(group.fee_anchor)
            if not (0 <= group.discount_anchor <= gamma_max
                    and 0 <= group.fee_anchor <= fee_max):
                raise ValueError("anchor outside support")
            count += group.count
            if count > MAX_COUNT:
                raise ValueError("total submitted count bound")
            if not group.settled:
                unsettled += group.count
            vector(work, group.lower, size, "lower dimension")
            vector(work, group.upper, size, "upper dimension")
            g, c = group.discount_anchor, group.fee_anchor
            gg, gc, cc = (work.op("mul", g, g), work.op("mul", g, c), work.op("mul", c, c))
            feature = tuple(v if j == group.next_state else F(0)
                            for v in (g, gg, gc) for j in range(dimension)) + (c, cc)
            for j, (x, lo, hi, cap) in enumerate(zip(feature, group.lower, group.upper, upper)):
                if not 0 <= lo <= x <= hi <= cap:
                    raise ValueError("joint anchor or interval outside feature support")
                if group.settled and (lo != x or hi != x):
                    raise ValueError("settled receipt must be an exact observed joint atom")
                width = max(work.op("sub", x, lo), work.op("sub", hi, x))
                widths[j] = work.op("add", widths[j], work.op("mul", F(group.count), width))
            atoms.append(Atom(group.count, group.next_state, g, c))
        reduction_journal = {}
        journal["reduction"] = reduction_journal
        moments = reduce_atoms(tuple(atoms), dimension, gamma_max, fee_max, reduction_journal)
        positive = sum(value > 0 for value in upper)
        radius_journal = {}
        journal["radius_work"] = radius_journal
        allocation, q, normalized = outward_radius(
            alpha, epoch, key_count, max(1, positive), count, precision, radius_journal)
        radius_journal["used_for_statistical_coordinates"] = positive > 0
        if not positive:
            allocation, q, normalized = F(0), 0, F(0)
        radius, unresolved, errors = [], [], []
        for cap, total_width, sample_error, deploy_error in zip(upper, widths, sampling_bias, deployment_bias):
            r = work.op("mul", cap, normalized)
            w = work.op("div", total_width, F(count))
            systematic = work.op("add", sample_error, deploy_error)
            error = min(cap, work.op("add", work.op("add", r, systematic), w))
            radius.append(r)
            unresolved.append(w)
            errors.append(error)
        journal.update(submitted_count=count, unsettled_count=unsettled,
                       coordinate_count=size, positive_coordinate_count=positive,
                       sampling_bias=sampling_bias, deployment_bias=deployment_bias,
                       counts_are_external_claims=True, physical_attempts_verified=False,
                       statistical_assumptions_verified=False, receipt_intervals_verified=False,
                       unknown_costs_settled=False, calibration_scope="CONDITIONAL_ARITHMETIC")
        result = CalibratedMoments(moments, tuple(errors), tuple(radius), tuple(unresolved),
                                   count, unsettled, allocation, q, normalized)
        return work.finish(result)


def backup_error(calibrated, value_bound, beta, minimum_h_slope, journal):
    with Work(journal, "conditional_calibration_to_ndu_bound") as work:
        if type(calibrated) is not CalibratedMoments:
            raise ValueError("exact CalibratedMoments required")
        moment = calibrated.moments
        dimension = validate_moments(work, moment)
        vector(work, calibrated.errors, 3 * dimension + 2, "error dimension")
        if any(error < 0 for error in calibrated.errors):
            raise ValueError("negative coordinate error")
        for value in (value_bound, beta, minimum_h_slope):
            work.number(value)
        if not (0 <= value_bound <= 4 and 0 <= beta <= 4 and 0 < minimum_h_slope <= 4):
            raise ValueError("backup profile outside bounded reference domain")
        width = work.op("add", work.op("mul", moment.gamma_max, value_bound), moment.fee_max)
        center_abs = work.op("div", width, F(2))
        em, ea, eb = [work.total(calibrated.errors[i * dimension:(i + 1) * dimension])
                      for i in range(3)]
        ec, ed = calibrated.errors[-2:]
        mean_error = work.op("add", work.op("mul", value_bound, em), ec)
        second_error = work.op("add",
            work.op("mul", work.op("mul", value_bound, value_bound), ea),
            work.op("mul", work.op("mul", F(2), value_bound),
                    work.op("add", eb, work.op("mul", center_abs, em))))
        second_error = work.op("add", second_error,
            work.op("add", ed, work.op("mul", work.op("mul", F(2), center_abs), ec)))
        variance_error = work.op("add", second_error, work.op("mul", width, mean_error))
        risk_error = work.op("add", mean_error,
            work.op("mul", work.op("div", beta, F(2)), variance_error))
        answer = dict(mean_error=mean_error, centered_second_error=second_error,
                      variance_error=variance_error, risk_function_error=risk_error,
                      backup_error=work.op("div", risk_error, minimum_h_slope),
                      common_payoff_lower=-width, common_payoff_upper=F(0),
                      monotone_profile=work.op("mul", beta, width) <= 1,
                      continuation_lipschitz=work.op("div", moment.gamma_max, minimum_h_slope))
        journal.update(root_existence_verified=False, actual_h_slope_verified=False,
                       statistical_coverage_verified=False, policy_bound_admitted=False,
                       source_term_error_included=False, numerical_solver_error_included=False)
        return work.finish(answer)


def one_observation_value(prior_shape, observation_fee, journal):
    """Beta(a,a), safe mean 1/2 versus unknown Bernoulli arm, risk-neutral horizon two."""
    with Work(journal, "exact_beta_information_value") as work:
        for value in (prior_shape, observation_fee):
            work.number(value)
        if not 0 < prior_shape <= 1024 or not 0 <= observation_fee <= 4:
            raise ValueError("bounded positive prior and nonnegative fee required")
        denominator = work.op("mul", F(4),
            work.op("add", work.op("mul", F(2), prior_shape), F(1)))
        improvement = work.op("sub", work.op("div", F(1), denominator), observation_fee)
        return work.finish(dict(stop_value=F(-1, 2),
                                observe_value=work.op("add", F(-1, 2), improvement),
                                net_information_value=improvement,
                                prefer_observation=improvement > 0))
