"""Exact conservative time-uniform joint-row radii under predictable sampling.

The probability guarantee is conditional on the accompanying sampling theorem.
No observations, model calls, generation, file writes or policy adoption occur.
"""
from fractions import Fraction
from math import isqrt

MAX_ROWS = 4096
MAX_LABELS = 256
MAX_COUNT = 1 << 40
DENOMINATOR = 1 << 24


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fraction(value, name):
    _require(type(value) is Fraction, name + ": exact Fraction required")
    _require(abs(value.numerator).bit_length() <= 64
             and value.denominator.bit_length() <= 64,
             name + ": 64-bit numerator and denominator required")
    return value


def joint_row_radius(counts, *, support_sizes, row_index, alpha, work, checkpoint):
    """Return a rational empirical center and time-uniform TV radius.

    support_sizes is the complete catalog frozen before this epoch's outcomes.
    The radius concerns the average full-history conditional laws at visited
    times. A future target needs a separate valid drift/state-alias bound.
    work is fresh and caller-owned; retain it and the original exception.
    """
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned work dictionary required")
    work.update(schema="hepta.adaptive-joint-law.work.v1", entered=1,
                stage="entry", checkpoints_attempted=0, profile_rows_admitted=0,
                count_prefix=[], center_prefix=[], total_count=0, center_coordinates=0,
                exponent_shift=None, exponent_mass=None, sqrt_radicand=None,
                radius_numerator=None, completed=False, first_failure=None)

    def check(stage):
        work["stage"] = stage
        work["checkpoints_attempted"] += 1
        checkpoint()

    try:
        _require(callable(checkpoint), "checkpoint required")
        check("admission")
        _fraction(alpha, "alpha")
        _require(0 < alpha < 1, "alpha must lie in (0,1)")
        _require(type(support_sizes) is tuple and 1 <= len(support_sizes) <= MAX_ROWS,
                 "complete bounded row catalog required")
        for index, size in enumerate(support_sizes):
            if index % 64 == 0:
                check("catalog")
            _require(type(size) is int and 2 <= size <= MAX_LABELS,
                     "each complete support has 2..256 categories")
            work["profile_rows_admitted"] += 1
        _require(type(row_index) is int and 0 <= row_index < len(support_sizes),
                 "declared row index required")
        labels = support_sizes[row_index]
        _require(type(counts) is tuple and len(counts) == labels,
                 "complete declared count axis required")
        total = 0
        for index, count in enumerate(counts):
            if index % 16 == 0:
                check("counts")
            _require(type(count) is int and 0 <= count <= MAX_COUNT,
                     "bounded nonnegative integer count required")
            work["count_prefix"].append(count)
            total += count
            work["total_count"] = total
            _require(total <= MAX_COUNT, "total count exceeds 2^40")
        common = dict(
            schema="hepta.adaptive-joint-law.row-radius.v1",
            row_index=row_index, support_sizes=support_sizes, counts=counts,
            sample_count=total, alpha=alpha,
            statistical_target="AVERAGE_VISITED_FULL_HISTORY_CONDITIONAL_LAW",
            time_uniform_under_predictable_sampling=True,
            external_sampling_assumptions_verified=False,
            future_target_drift_bound=None,
            conditional_range_only_bound=Fraction(1),
            actual_host_cost=None, execution_permission="DENY_ALL")
        if total == 0:
            result = dict(common, status="UNOBSERVED_ROW", center=None,
                          statistical_radius=None, exponent_mass=None,
                          dyadic_denominator=DENOMINATOR,
                          per_row_count_failure_allocation=None)
            check("return_unobserved")
            work["completed"] = True
            return result
        check("integer_boundary")
        numerator = len(support_sizes) * total * (total + 1) * alpha.denominator
        denominator = alpha.numerator
        _require(numerator.bit_length() <= 159, "boundary integer width")
        shift = max(0, numerator.bit_length() - denominator.bit_length())
        if (denominator << shift) < numerator:
            shift += 1
        _require((denominator << shift) >= numerator
                 and (shift == 0 or (denominator << (shift - 1)) < numerator),
                 "minimal dyadic exponent")
        mass = labels + shift
        work["exponent_shift"], work["exponent_mass"] = shift, mass
        squared_numerator = mass * DENOMINATOR * DENOMINATOR
        _require(squared_numerator.bit_length() <= 58, "square-root integer width")
        divisor = 2 * total
        radicand = (squared_numerator + divisor - 1) // divisor
        work["sqrt_radicand"] = radicand
        root = isqrt(radicand)
        if root * root < radicand:
            root += 1
        _require(2 * total * root * root >= squared_numerator
                 and (root == 0 or 2 * total * (root - 1) ** 2 < squared_numerator),
                 "outward minimal integer square root")
        work["radius_numerator"] = root
        radius = min(Fraction(1), Fraction(root, DENOMINATOR))
        allocation = alpha / (len(support_sizes) * total * (total + 1))
        center = work["center_prefix"]
        for index, count in enumerate(counts):
            if index % 16 == 0:
                check("empirical_center")
            center.append(Fraction(count, total))
            work["center_coordinates"] += 1
        _require(sum(center, Fraction(0)) == 1, "complete empirical normalization")
        result = dict(common, status="CONDITIONAL_TIME_UNIFORM_BOUND",
                      center=tuple(center), statistical_radius=radius,
                      exponent_mass=mass, dyadic_denominator=DENOMINATOR,
                      per_row_count_failure_allocation=allocation)
        check("return_observed")
        work["completed"] = True
        return result
    except BaseException as error:
        work["first_failure"] = dict(type=type(error).__name__, stage=work["stage"])
        try:
            error.ndu_calibration_work = work
        except BaseException:
            pass
        raise


def conditional_target_radius(statistical_radius, *, drift_bound):
    """Combine valid TV bounds; caller-provided drift is not authenticated."""
    unknown = []
    for name, value in (("statistical_radius", statistical_radius),
                        ("drift_bound", drift_bound)):
        if value is None:
            unknown.append(name)
        else:
            _fraction(value, name)
            _require(0 <= value <= 1, name + ": TV range")
    bound = None if unknown else min(Fraction(1), statistical_radius + drift_bound)
    return dict(schema="hepta.adaptive-joint-law.target-radius.v1",
                target_radius=bound, unknown_sources=tuple(unknown),
                conditional_range_only_bound=Fraction(1),
                external_calibration_verified=False,
                execution_permission="DENY_ALL")
