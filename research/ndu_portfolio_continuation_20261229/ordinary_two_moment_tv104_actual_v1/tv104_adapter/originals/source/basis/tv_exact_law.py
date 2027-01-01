"""Exact extremal laws for one declared finite joint TV ball.

Only distributions are computed. No mean, variance, square root, inverse NDU,
observation, model call, file operation or policy adoption is performed.
"""
from fractions import Fraction

__all__ = ["extremal_joint_laws"]
MAX_LABELS = 256
MAX_COUNT = 1 << 40
VALUE_BITS = 4096
RADIUS_BITS = 64
DENOMINATOR_BITS = 104


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fraction(value, name, bits):
    _require(type(value) is Fraction, name + ": exact Fraction required")
    _require(abs(value.numerator).bit_length() <= bits
             and value.denominator.bit_length() <= bits,
             name + ": bounded numerator and denominator required")
    return value


def _stable_order(values, work, check):
    """Bottom-up stable merge; ties keep original input position."""
    size = len(values)
    source, target = list(range(size)), [None] * size
    work["sort_source"], work["sort_target"] = source, target
    width = 1
    while width < size:
        left = 0
        work["sort_width"] = width
        while left < size:
            work["sort_block"] = left
            check("sort_block")
            middle, end = min(left + width, size), min(left + 2 * width, size)
            i, j = left, middle
            for destination in range(left, end):
                if i < middle and j < end:
                    work["sort_pair_decisions"] += 1
                    take_left = values[source[i]] <= values[source[j]]
                else:
                    take_left = i < middle
                if take_left:
                    target[destination] = source[i]
                    i += 1
                else:
                    target[destination] = source[j]
                    j += 1
                work["sort_assignments"] += 1
                work["sort_destination"] = destination
            left += 2 * width
        source, target = target, source
        work["sort_source"], work["sort_target"] = source, target
        width *= 2
    work["sort_completed"] = True
    return source


def extremal_joint_laws(counts, values, *, radius, box, beta, work, checkpoint):
    """Return exact worst/best law numerators on one common denominator.

    counts and values are complete original-order tuples. A positive empirical
    center is required. Full joint support, row identity, calibration confidence,
    and independent uncertainty sets across different nodes are caller duties.
    Caller owns fresh work and must retain it with each original exception.
    """
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned work dictionary required")
    work.update(schema="hepta.tv-extremal-joint-law.work.v1", entered=1,
        stage="entry", checkpoints_attempted=0, counts_admitted=0, values_admitted=0,
        count_prefix=[], value_prefix=[], total_count=0, current_coordinate=None,
        sort_source=[], sort_target=[], sort_width=0, sort_block=None,
        sort_destination=None, sort_pair_decisions=0, sort_assignments=0,
        sort_completed=False, denominator=None, radius_mass_numerator=None,
        center_scaled_counts=[], worst_scaled_counts=[], best_scaled_counts=[],
        center_cdf_prefix=[], worst_cdf_prefix=[], best_cdf_prefix=[],
        cdf_coordinates=0, verification_coordinates=0, order_pairs_verified=0,
        worst_l1_prefix=0, best_l1_prefix=0, worst_tv_numerator=None,
        best_tv_numerator=None, completed=False, first_failure=None)

    def check(stage):
        work["stage"] = stage
        work["checkpoints_attempted"] += 1
        checkpoint()

    try:
        _require(callable(checkpoint), "checkpoint required")
        check("admission")
        _fraction(box, "box", VALUE_BITS)
        _fraction(beta, "beta", VALUE_BITS)
        _fraction(radius, "radius", RADIUS_BITS)
        _require(box > 0 and beta >= 0 and beta * box <= 1,
                 "positive box, nonnegative beta and beta*box<=1 required")
        _require(0 <= radius <= 1, "TV radius in [0,1] required")
        _require(type(counts) is tuple and 1 <= len(counts) <= MAX_LABELS,
                 "complete count tuple with 1..256 categories required")
        size = len(counts)
        _require(type(values) is tuple and len(values) == size,
                 "complete paired value tuple required")
        total = 0
        for index, (count, value) in enumerate(zip(counts, values)):
            work["current_coordinate"] = index
            if index % 16 == 0:
                check("coordinates")
            _require(type(count) is int and 0 <= count <= MAX_COUNT,
                     "bounded nonnegative integer count required")
            work["count_prefix"].append(count)
            work["counts_admitted"] += 1
            total += count
            work["total_count"] = total
            _require(total <= MAX_COUNT, "total count exceeds 2^40")
            _fraction(value, "value", VALUE_BITS)
            _require(-box <= value <= 0, "value outside [-box,0]")
            work["value_prefix"].append(value)
            work["values_admitted"] += 1
        _require(total > 0, "positive center count required; zero history has no law")
        order = _stable_order(values, work, check)
        _require(len(set(order)) == size and set(order) == set(range(size)),
                 "complete sorted position permutation")
        check("common_denominator")
        denominator = total * radius.denominator
        radius_mass = total * radius.numerator
        work["denominator"], work["radius_mass_numerator"] = denominator, radius_mass
        _require(denominator > 0 and denominator.bit_length() <= DENOMINATOR_BITS
                 and 0 <= radius_mass <= denominator, "common denominator boundary")
        center_counts, worst_counts, best_counts = ([None] * size for unused in range(3))
        work["center_scaled_counts"] = center_counts
        work["worst_scaled_counts"] = worst_counts
        work["best_scaled_counts"] = best_counts
        prefix, previous_worst, previous_best = 0, 0, 0
        for position, index in enumerate(order):
            work["current_coordinate"] = index
            if position % 16 == 0:
                check("cdf_transport")
            prefix += counts[index]
            center_counts[index] = counts[index] * radius.denominator
            center_cdf = prefix * radius.denominator
            worst_cdf = min(denominator, center_cdf + radius_mass)
            best_cdf = (denominator if position == size - 1
                        else max(0, center_cdf - radius_mass))
            _require(previous_worst <= worst_cdf <= denominator
                     and previous_best <= best_cdf <= denominator,
                     "nondecreasing complete extremal CDFs required")
            worst_counts[index] = worst_cdf - previous_worst
            best_counts[index] = best_cdf - previous_best
            work["center_cdf_prefix"].append(center_cdf)
            work["worst_cdf_prefix"].append(worst_cdf)
            work["best_cdf_prefix"].append(best_cdf)
            work["cdf_coordinates"] += 1
            previous_worst, previous_best = worst_cdf, best_cdf
        _require(prefix == total and previous_worst == previous_best == denominator,
                 "complete terminal CDF equals one")
        _require(sum(center_counts) == sum(worst_counts) == sum(best_counts) == denominator,
                 "all three exact laws normalize on the common denominator")
        worst_l1, best_l1 = 0, 0
        for index in range(size):
            work["current_coordinate"] = index
            if index % 16 == 0:
                check("verification")
            _require(0 <= center_counts[index] <= denominator
                     and 0 <= worst_counts[index] <= denominator
                     and 0 <= best_counts[index] <= denominator, "law numerator range")
            worst_l1 += abs(worst_counts[index] - center_counts[index])
            best_l1 += abs(best_counts[index] - center_counts[index])
            work["worst_l1_prefix"], work["best_l1_prefix"] = worst_l1, best_l1
            if index:
                left, right = order[index - 1], order[index]
                _require(values[left] <= values[right], "nondecreasing value order")
                if values[left] == values[right]:
                    _require(left < right, "ties preserve original position")
                work["order_pairs_verified"] += 1
            work["verification_coordinates"] += 1
        _require(worst_l1 % 2 == best_l1 % 2 == 0
                 and worst_l1 <= 2 * radius_mass and best_l1 <= 2 * radius_mass,
                 "both extremal laws remain inside the exact TV ball")
        work["worst_tv_numerator"], work["best_tv_numerator"] = worst_l1 // 2, best_l1 // 2
        result = dict(
            schema="hepta.tv-extremal-joint-laws.v1",
            status="EXACT_LAWS_CONDITIONAL_ON_DECLARED_ROW",
            counts=counts, sample_count=total, values=values,
            radius=radius, box=box, beta=beta, sorted_positions=tuple(order),
            sorting_rule="ascending exact value; ascending original position on ties",
            denominator=denominator, radius_mass_numerator=radius_mass,
            center_numerators=tuple(center_counts),
            worst_numerators=tuple(worst_counts), best_numerators=tuple(best_counts),
            center_cdf_numerators=tuple(work["center_cdf_prefix"]),
            worst_cdf_numerators=tuple(work["worst_cdf_prefix"]),
            best_cdf_numerators=tuple(work["best_cdf_prefix"]),
            worst_tv_numerator=worst_l1 // 2, best_tv_numerator=best_l1 // 2,
            tv_denominator=denominator, uniqueness_claimed=False,
            scalar_F_value=None, inverse_h_value=None, global_dag_extrema=None,
            fixed_fee_and_increasing_h_domain_required=True,
            cross_node_rectangularity_verified=False, complete_joint_axis_verified=False,
            actual_observation_identity_verified=False, statistical_confidence=None,
            legacy_32bit_consumer_admitted=False, actual_host_cost=None,
            execution_permission="DENY_ALL")
        check("return")
        work["completed"] = True
        return result
    except BaseException as error:
        work["first_failure"] = dict(type=type(error).__name__, stage=work["stage"])
        try:
            error.ndu_tv_law_work = work
        except BaseException:
            pass
        raise
