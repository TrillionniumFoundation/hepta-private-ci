"""Finite fixed-tilt confidence grid; exact rational algebra, no runtime effects."""
from dataclasses import dataclass
from fractions import Fraction as F

from joint_moment_state import Work, support

MAX_COUNT = 1_000_000
MAX_DIMENSION = 8
MAX_GRID_INDEX = 20
MAX_EXPONENT = 48
MAX_INTEGER_BITS = 1024


@dataclass(frozen=True)
class GridPoint:
    index: int
    tilt: F
    allocation: F
    exponent: int
    normalized_bound: F


@dataclass(frozen=True)
class GridRadius:
    alpha: F
    epoch: int
    key_count: int
    positive_coordinates: int
    count: int
    maximum_index: int
    normalized_radius: F
    selected_index: int
    allocated_grid_budget: F
    points: tuple


@dataclass(frozen=True)
class ErrorBox:
    dimension: int
    gamma_max: F
    fee_max: F
    errors: tuple
    radius: tuple
    unresolved_width: tuple
    sampling_bias: tuple
    deployment_bias: tuple
    confidence_grid: GridRadius


def bounded_int(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(label)


def grid_radius(alpha, epoch, key_count, positive_coordinates, count, maximum_index, journal):
    with Work(journal, 'fixed_tilt_anytime_radius') as work:
        work.number(alpha)
        if not 0 < alpha < 1:
            raise ValueError('alpha outside (0,1)')
        for value, lower, upper, label in (
                (epoch, 1, MAX_COUNT, 'epoch bound'),
                (key_count, 1, MAX_COUNT, 'key count bound'),
                (positive_coordinates, 1, 3 * MAX_DIMENSION + 2, 'coordinate count bound'),
                (count, 1, MAX_COUNT, 'positive submitted count required'),
                (maximum_index, 0, MAX_GRID_INDEX, 'fixed grid index bound')):
            bounded_int(value, lower, upper, label)
        common = alpha
        for divisor in (epoch, epoch + 1, key_count, positive_coordinates):
            common = work.op('div', common, F(divisor))
        points, saved_points = [], []
        journal.update(integer_iterations=0, maximum_integer_bits=0,
                       integer_bit_cap=MAX_INTEGER_BITS, integer_iteration_cap=1008,
                       e_lower_bound=F(65, 24), real_statistical_conditions_admitted=False,
                       completed_grid_points=saved_points, grid_members_completed=0,
                       current_integer_prefix=None)
        for index in range(maximum_index + 1):
            prefix = dict(index=index, allocation=None, exponent=None,
                          left=None, right=None, phase='ALLOCATION')
            journal['current_integer_prefix'] = prefix
            allocation = work.op('div', work.op('div', common, F(index + 1)), F(index + 2))
            exponent, left, right = 0, 2 * allocation.denominator, allocation.numerator
            prefix.update(allocation=allocation, exponent=exponent,
                          left=left, right=right, phase='INTEGER_LOOP')
            while left > right:
                if exponent >= MAX_EXPONENT:
                    raise ValueError('exponential integer loop bound')
                left *= 24
                right *= 65
                exponent += 1
                prefix.update(exponent=exponent, left=left, right=right)
                journal['integer_iterations'] += 1
                bits = max(left.bit_length(), right.bit_length())
                journal['maximum_integer_bits'] = max(bits, journal['maximum_integer_bits'])
                if bits > MAX_INTEGER_BITS:
                    raise ValueError('exponential integer bit bound')
            tilt = F(1, 1 << index)
            bound = work.op('add', work.op('div', F(exponent * (1 << index)), F(count)),
                            work.op('div', tilt, F(8)))
            points.append(GridPoint(index, tilt, allocation, exponent, bound))
            saved_points.append(dict(index=index, tilt=tilt, allocation=allocation,
                                     exponent=exponent, normalized_bound=bound))
            prefix['phase'] = 'POINT_COMPLETE'
            journal['grid_members_completed'] = len(points)
        selected = min(points, key=lambda point: (point.normalized_bound, point.index))
        radius = min(F(1), selected.normalized_bound)
        budget = work.op('mul', common, F(maximum_index + 1, maximum_index + 2))
        journal.update(grid_members_evaluated=len(points), selected_index=selected.index,
                       selected_exponent=selected.exponent, normalized_radius=radius,
                       per_prefix_probability_allocation=False, probability_budget_recycled=False,
                       mathematical_infinite_grid_executed=False, current_integer_prefix=None)
        result = GridRadius(alpha, epoch, key_count, positive_coordinates, count, maximum_index,
                            radius, selected.index, budget, tuple(points))
        return work.finish(result)


def apply_radius(dimension, gamma_max, fee_max, unresolved_width,
                 sampling_bias, deployment_bias, radius, journal):
    with Work(journal, 'joint_coordinate_grid_error_box') as work:
        bounded_int(dimension, 1, MAX_DIMENSION, 'dimension bound')
        support(work, gamma_max, fee_max)
        upper = ((gamma_max,) * dimension
                 + (work.op('mul', gamma_max, gamma_max),) * dimension
                 + (work.op('mul', gamma_max, fee_max),) * dimension
                 + (fee_max, work.op('mul', fee_max, fee_max)))
        for vector in (unresolved_width, sampling_bias, deployment_bias):
            if type(vector) is not tuple or len(vector) != len(upper):
                raise ValueError('error vector dimension')
            for value in vector:
                work.number(value)
        if any(not 0 <= width <= cap for width, cap in zip(unresolved_width, upper)):
            raise ValueError('pending width outside support')
        if any(value < 0 for value in sampling_bias):
            raise ValueError('negative sampling conditional-mean bias')
        if any(value < 0 for value in deployment_bias):
            raise ValueError('negative deployment conditional-mean bias')
        if type(radius) is not GridRadius:
            raise ValueError('exact GridRadius required')
        positive = sum(value > 0 for value in upper)
        if positive == 0 or radius.positive_coordinates != positive:
            raise ValueError('positive coordinate family mismatch')
        check_journal = {}
        journal['grid_recheck'] = check_journal
        checked = grid_radius(radius.alpha, radius.epoch, radius.key_count,
                              radius.positive_coordinates, radius.count, radius.maximum_index,
                              check_journal)
        if checked != radius:
            raise ValueError('grid object does not match its exact declared construction')
        radii, errors = [], []
        journal.update(completed_radii=radii, completed_errors=errors, current_coordinate=None)
        for index, (cap, width, sample, deploy) in enumerate(zip(upper, unresolved_width, sampling_bias, deployment_bias)):
            prefix = dict(index=index, cap=cap, width=width, sampling_bias=sample,
                          deployment_bias=deploy, stage='RADIUS')
            journal['current_coordinate'] = prefix
            r = work.op('mul', cap, radius.normalized_radius)
            prefix.update(radius=r, stage='ERROR_SUM')
            e = work.op('add', work.op('add', r, width), work.op('add', sample, deploy))
            radii.append(r)
            errors.append(min(cap, e))
            prefix.update(error=errors[-1], stage='COMPLETE')
        journal.update(joint_law_witness_verified=False, physical_attempts_verified=False,
                       statistical_assumptions_verified=False, receipt_intervals_verified=False,
                       unknown_costs_settled=False, policy_bound_admitted=False,
                       radius_object_rechecked=True, current_coordinate=None)
        result = ErrorBox(dimension, gamma_max, fee_max, tuple(errors), tuple(radii),
                          unresolved_width, sampling_bias, deployment_bias, radius)
        return work.finish(result)
