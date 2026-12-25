"""Finite-law vector moments and equal-unit-cost stratified draw allocation."""

from dataclasses import dataclass
import heapq

import numpy as np


@dataclass(frozen=True)
class GradientMoments:
    """Population moments; coordinate_variance is the covariance diagonal."""

    mean: np.ndarray
    coordinate_variance: np.ndarray
    covariance_trace: float


def _finite_real_array(values, name):
    try:
        array = np.asarray(values)
        if array.dtype.kind not in "iuf":
            raise ValueError(f"{name} must contain real numeric values")
        array = array.astype(np.longdouble)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a finite real numeric array") from error
    if not np.isfinite(array).all():
        raise ValueError(f"{name} must be finite, including zero-probability rows")
    return array


def _validated_law(probabilities, gradients):
    probabilities = _finite_real_array(probabilities, "probabilities")
    gradients = _finite_real_array(gradients, "gradients")
    if probabilities.ndim != 1 or probabilities.size == 0:
        raise ValueError("probabilities must have nonempty shape (outcome_count,)")
    if gradients.ndim != 2 or gradients.shape[0] != probabilities.size:
        raise ValueError("gradients must have shape (outcome_count, parameter_count)")
    if gradients.shape[1] == 0:
        raise ValueError("At least one gradient coordinate is required")
    if np.any(probabilities < 0) or not np.any(probabilities > 0):
        raise ValueError("probabilities must be nonnegative with positive total mass")
    positive_support = probabilities > 0
    with np.errstate(under="ignore"):
        probabilities = probabilities / probabilities.max()
        probabilities = probabilities / probabilities.sum(dtype=np.longdouble)
    if np.any(positive_support & (probabilities == 0)):
        raise ValueError("Probability dynamic range exceeds the accumulator range")
    return probabilities, gradients


def _positive_integer(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be a positive integer")
    if value <= 0 or value > np.iinfo(np.int64).max:
        raise ValueError(f"{name} must be a positive int64 integer")
    return int(value)


def _integer_vector(values, name):
    try:
        array = np.asarray(values)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be an integer vector") from error
    if array.ndim != 1 or array.dtype.kind not in "iu":
        raise ValueError(f"{name} must be an integer vector")
    if any(isinstance(value, (bool, np.bool_)) for value in values):
        raise ValueError(f"{name} must not contain boolean values")
    return array


def _validated_partition(families, outcome_count):
    try:
        families = tuple(families)
    except TypeError as error:
        raise ValueError("families must be a sequence of index sequences") from error
    seen = np.zeros(outcome_count, dtype=bool)
    partition = []
    for family in families:
        indices = _integer_vector(family, "Family indices")
        if indices.size == 0:
            raise ValueError("Each family must be a nonempty integer index vector")
        if np.any(indices < 0) or np.any(indices >= outcome_count):
            raise ValueError("Family indices must be within the outcome support")
        indices = indices.astype(np.intp)
        if np.unique(indices).size != indices.size or np.any(seen[indices]):
            raise ValueError("Families must be disjoint, without repeated indices")
        seen[indices] = True
        partition.append(indices)
    if not seen.all():
        raise ValueError("Families must exhaust all outcomes, including zero-probability rows")
    return tuple(partition)


def _centered_moments(probabilities, gradients):
    positive_support = probabilities > 0
    probabilities = probabilities[positive_support]
    gradients = gradients[positive_support]
    anchor = gradients[np.argmax(probabilities)]
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            offsets = gradients - anchor
            mean_offset = np.sum(probabilities[:, None] * offsets, axis=0)
            centered = offsets - mean_offset
            weighted_centered = np.sqrt(probabilities[:, None]) * centered
            variance = np.sum(weighted_centered * weighted_centered, axis=0)
            mean = anchor + mean_offset
    except FloatingPointError as error:
        raise ValueError("Centered moments exceed the finite accumulator range") from error
    return mean, variance


def _result(mean, coordinate_variance):
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        mean = np.asarray(mean, dtype=np.float64)
        variance = np.asarray(coordinate_variance, dtype=np.float64)
        trace = float(np.sum(coordinate_variance, dtype=np.longdouble))
    if not np.isfinite(mean).all() or not np.isfinite(variance).all() or not np.isfinite(trace):
        raise ValueError("Returned moments must be representable as finite float64 values")
    return GradientMoments(mean, variance, trace)


def _family_statistics(probabilities, gradients, partition):
    masses = np.zeros(len(partition), dtype=np.longdouble)
    variances = np.zeros((len(partition), gradients.shape[1]), dtype=np.longdouble)
    for family_index, indices in enumerate(partition):
        family_mass = probabilities[indices].sum(dtype=np.longdouble)
        masses[family_index] = family_mass
        if family_mass > 0:
            conditional = probabilities[indices] / family_mass
            _, variances[family_index] = _centered_moments(conditional, gradients[indices])
    return masses, variances


def _validated_allocation(draw_allocation, family_masses):
    allocation = _integer_vector(draw_allocation, "draw_allocation")
    if allocation.shape != family_masses.shape:
        raise ValueError("draw_allocation must have one integer per family")
    if np.any(allocation < 0) or np.any(allocation > np.iinfo(np.int64).max):
        raise ValueError("Draw counts must be nonnegative int64 integers")
    if np.any(allocation[family_masses > 0] < 1):
        raise ValueError("Every positive-mass family needs at least one draw")
    if np.any(allocation[family_masses == 0] != 0):
        raise ValueError("Zero-mass families must have zero draws and are skipped")
    return allocation.astype(np.int64)


def gradient_moments(probabilities, gradients):
    """Normalize finite nonnegative weights and return population vector moments.

    Inputs have shapes (outcome_count,) and (outcome_count, parameter_count).
    All gradient entries must be finite, even on zero-probability outcomes.
    Variances are centered population moments, without a sample ddof correction.
    No parameter_count by parameter_count covariance matrix is constructed.
    """
    probabilities, gradients = _validated_law(probabilities, gradients)
    return _result(*_centered_moments(probabilities, gradients))


def iid_mean_moments(probabilities, gradients, draw_count):
    """Moments of the mean of draw_count independent draws with replacement."""
    draw_count = _positive_integer(draw_count, "draw_count")
    probabilities, gradients = _validated_law(probabilities, gradients)
    mean, variance = _centered_moments(probabilities, gradients)
    return _result(mean, variance / draw_count)


def stratified_mean_moments(probabilities, gradients, families, draw_allocation):
    """Moments of the independent, mass-weighted family sample means.

    families is an exhaustive, disjoint sequence of nonempty outcome-index lists.
    Within-family draws are iid with replacement; all families are independent.
    Positive-mass families require positive integer draw counts; zero-mass
    families require the zero sentinel and contribute neither samples nor mass.
    """
    probabilities, gradients = _validated_law(probabilities, gradients)
    partition = _validated_partition(families, probabilities.size)
    family_masses, family_variances = _family_statistics(probabilities, gradients, partition)
    allocation = _validated_allocation(draw_allocation, family_masses)
    positive_families = family_masses > 0
    coefficients = family_masses[positive_families] ** 2 / allocation[positive_families]
    variance = np.sum(coefficients[:, None] * family_variances[positive_families], axis=0)
    mean, _ = _centered_moments(probabilities, gradients)
    return _result(mean, variance)


def optimal_stratified_allocation(probabilities, gradients, families, total_draws):
    """Minimize covariance trace for exactly total_draws at equal unit draw cost.

    Each positive-mass family starts with one draw. Remaining draws maximize
    the marginal trace decrease coefficient / (count * (count + 1)). Ties
    favor the earlier family. Zero-mass families retain zero draws. The exact
    discrete optimality argument requires identical per-draw cost; no unequal
    cost, shared execution cost, or estimated-variance guarantee is provided.
    """
    total_draws = _positive_integer(total_draws, "total_draws")
    probabilities, gradients = _validated_law(probabilities, gradients)
    partition = _validated_partition(families, probabilities.size)
    family_masses, family_variances = _family_statistics(probabilities, gradients, partition)
    active_indices = np.flatnonzero(family_masses > 0)
    if total_draws < active_indices.size:
        raise ValueError("total_draws must cover one draw per positive-mass family")
    allocation = np.zeros(len(partition), dtype=np.int64)
    allocation[active_indices] = 1
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        coefficients = family_masses ** 2 * family_variances.sum(axis=1)
    if not np.isfinite(coefficients).all():
        raise ValueError("Allocation coefficients exceed the finite accumulator range")
    priorities = [(-coefficients[family_index] / 2, int(family_index))
                  for family_index in active_indices]
    heapq.heapify(priorities)
    remaining_draws = total_draws - int(active_indices.size)
    while remaining_draws:
        negative_gain, family_index = heapq.heappop(priorities)
        if negative_gain == 0:
            allocation[family_index] += remaining_draws
            break
        allocation[family_index] += 1
        remaining_draws -= 1
        draw_count = int(allocation[family_index])
        next_gain = coefficients[family_index] / (np.longdouble(draw_count) * (draw_count + 1))
        heapq.heappush(priorities, (-next_gain, family_index))
    return allocation
