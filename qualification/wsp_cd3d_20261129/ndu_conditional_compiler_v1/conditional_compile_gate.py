"""Bounded exact conditional-representation analyzer; research only.

Source grounding: b3fdc981568ab9ce122d2fb569372651e0b4b314 in
TrillionniumFoundation/hepta-private-ci. This is a new standalone analyzer,
not the original conditional_moments.py and not an executed result.

No model loading, weight writes, training, or network access. A mathematical
coefficient certificate does not authorize a checkpoint edit. The supplied
finite law and observation partition still require external source binding.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from fractions import Fraction

SOURCE_COMMIT = "b3fdc981568ab9ce122d2fb569372651e0b4b314"
CANONICAL_SPEC_BLOB = "d7ecc62df03eb1cf9456787b5cc7d916c414b258"
MOMENT_SOURCE_BLOB = "880309f6fca0965304975006b02504e695b1b8bd"
MAX_INPUT_BYTES = 65536
MAX_OPERATIONS = 200000
MAX_INTERNAL_BITS = 16384
MAX_OUTPUT_BYTES = 1048576


class Denied(ValueError):
    pass


class Arithmetic:
    def __init__(self):
        self.operations = 0

    def cap(self, value):
        self.operations += 1
        if self.operations > MAX_OPERATIONS:
            raise Denied("UNAVAILABLE_ARITHMETIC_BUDGET")
        if (abs(value.numerator).bit_length() > MAX_INTERNAL_BITS
                or value.denominator.bit_length() > MAX_INTERNAL_BITS):
            raise Denied("UNAVAILABLE_INTERMEDIATE_PRECISION_PROFILE")
        return value

    def add(self, a, b):
        return self.cap(a + b)

    def sub(self, a, b):
        return self.cap(a - b)

    def mul(self, a, b):
        return self.cap(a * b)

    def div(self, a, b):
        if not b:
            raise Denied("ZERO_DIVISOR")
        return self.cap(a / b)

    def sum(self, values):
        answer = Fraction(0)
        for value in values:
            answer = self.add(answer, value)
        return answer


def rational(value):
    """Match the existing pilot's input domain without importing its code."""
    if type(value) is int:
        result = Fraction(value)
    elif (type(value) is str and len(value) <= 30
          and re.fullmatch(r"-?(0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", value)):
        result = Fraction(value)
        if str(result) != value:
            raise Denied("NONCANONICAL_RATIONAL")
    else:
        raise Denied("EXACT_INTEGER_OR_RATIONAL_REQUIRED")
    if abs(result.numerator).bit_length() > 80 or result.denominator.bit_length() > 80:
        raise Denied("INPUT_RATIONAL_EXCEEDS_PROFILE")
    return result


def _matrix(value, rows, min_width, max_width, name):
    if type(value) is not list or len(value) != rows:
        raise Denied(name + "_ROWS")
    if type(value[0]) is not list:
        raise Denied(name + "_VECTORS_REQUIRED")
    width = len(value[0])
    if not min_width <= width <= max_width:
        raise Denied(name + "_WIDTH")
    if any(type(row) is not list or len(row) != width for row in value):
        raise Denied(name + "_RAGGED")
    return [[rational(item) for item in row] for row in value]


def _rref(matrix, arithmetic, pivot_limit=None):
    if not matrix or not matrix[0]:
        raise Denied("EMPTY_INTERNAL_MATRIX")
    result = [row[:] for row in matrix]
    rows, width = len(result), len(result[0])
    limit = width if pivot_limit is None else pivot_limit
    pivots = []
    for col in range(limit):
        rank = len(pivots)
        pivot = next((i for i in range(rank, rows) if result[i][col]), None)
        if pivot is None:
            continue
        result[rank], result[pivot] = result[pivot], result[rank]
        scale = result[rank][col]
        result[rank] = [arithmetic.div(x, scale) for x in result[rank]]
        for i in range(rows):
            if i == rank:
                continue
            scale = result[i][col]
            if not scale:
                continue
            result[i] = [arithmetic.sub(x, arithmetic.mul(scale, y))
                         for x, y in zip(result[i], result[rank])]
        pivots.append(col)
        if len(pivots) == rows:
            break
    return result, pivots


def _rank(matrix, arithmetic):
    return len(_rref(matrix, arithmetic)[1])


def _center(matrix, probabilities, arithmetic):
    width = len(matrix[0])
    means = [arithmetic.sum(arithmetic.mul(p, row[j])
                            for p, row in zip(probabilities, matrix))
             for j in range(width)]
    return [[arithmetic.sub(x, mean) for x, mean in zip(row, means)]
            for row in matrix], means


def _observation_witnesses(matrix, cells):
    """One exact within-cell inequality witness per nonobservable column."""
    reference = {}
    witnesses = {}
    for i, (row, cell) in enumerate(zip(matrix, cells)):
        if cell not in reference:
            reference[cell] = i
            continue
        first = reference[cell]
        for j, (left, right) in enumerate(zip(matrix[first], row)):
            if left != right and j not in witnesses:
                witnesses[j] = {"column": j, "cell": cell,
                                "atoms": [first, i],
                                "values": [str(left), str(right)]}
    return [witnesses[j] for j in sorted(witnesses)]


def _normal_equations(drivers, target, p, arithmetic):
    d, k = len(drivers[0]), len(target[0])
    sigma = [[arithmetic.sum(
        arithmetic.mul(pp, arithmetic.mul(row[a], row[b]))
        for pp, row in zip(p, drivers)) for b in range(d)] for a in range(d)]
    cross = [[arithmetic.sum(
        arithmetic.mul(pp, arithmetic.mul(row[a], value[b]))
        for pp, row, value in zip(p, drivers, target))
        for b in range(k)] for a in range(d)]
    reduced, pivots = _rref([a + b for a, b in zip(sigma, cross)],
                            arithmetic, pivot_limit=d)
    if pivots != list(range(d)):
        raise Denied("SINGULAR_CURRENT_PROFILE")
    coefficient = [row[d:] for row in reduced]
    residual = [[arithmetic.sub(value[j], arithmetic.sum(
        arithmetic.mul(row[a], coefficient[a][j]) for a in range(d)))
        for j in range(k)] for row, value in zip(drivers, target)]
    for a in range(d):
        for j in range(k):
            check = arithmetic.sum(arithmetic.mul(
                pp, arithmetic.mul(row[a], err[j]))
                for pp, row, err in zip(p, drivers, residual))
            if check:
                raise Denied("INTERNAL_NONORTHOGONAL_RESIDUAL")
    for j in range(k):
        if arithmetic.sum(arithmetic.mul(pp, row[j])
                          for pp, row in zip(p, residual)):
            raise Denied("INTERNAL_NONCENTERED_RESIDUAL")
    return sigma, cross, coefficient, residual


def _strings(matrix):
    return [[str(item) for item in row] for row in matrix]


def analyze(payload):
    """Return formal finite-law facts or a refusal; never an edit authority."""
    required = {"schema", "probabilities", "increments", "next_utilities",
                "next_observation_cells"}
    if type(payload) is not dict or set(payload) != required:
        raise Denied("EXACT_SCHEMA_REQUIRED")
    if payload["schema"] != "hepta.ndu.conditional_compile_input.v1":
        raise Denied("UNSUPPORTED_SCHEMA")
    probs = payload["probabilities"]
    if type(probs) is not list or not 2 <= len(probs) <= 32:
        raise Denied("SUPPORT_BOUND_2_TO_32")
    n = len(probs)
    p = [rational(value) for value in probs]
    arithmetic = Arithmetic()
    if any(value <= 0 for value in p) or arithmetic.sum(p) != 1:
        raise Denied("POSITIVE_NORMALIZED_COMPLETE_SUPPORT_REQUIRED")
    driver = _matrix(payload["increments"], n, 1, 4, "DRIVER")
    utility = _matrix(payload["next_utilities"], n, 1, 8, "UTILITY")
    cells = payload["next_observation_cells"]
    if (type(cells) is not list or len(cells) != n
            or any(type(x) is not int or not 0 <= x < n for x in cells)):
        raise Denied("OBSERVATION_PARTITION_REQUIRED")
    m = len(set(cells))
    if set(cells) != set(range(m)):
        raise Denied("CANONICAL_CONTIGUOUS_CELL_LABELS_REQUIRED")
    d, k = len(driver[0]), len(utility[0])
    centered_driver, means = _center(driver, p, arithmetic)
    centered_utility, utility_means = _center(utility, p, arithmetic)
    rank = _rank(centered_driver, arithmetic)
    augmented_rank = _rank([a + b for a, b in
                           zip(centered_driver, centered_utility)], arithmetic)
    result = {
        "schema": "hepta.ndu.conditional_compile_result.v1",
        "status": None,
        "source_commit": SOURCE_COMMIT,
        "canonical_spec_blob": CANONICAL_SPEC_BLOB,
        "moment_source_blob": MOMENT_SOURCE_BLOB,
        "support_atoms": n,
        "next_observation_cells": m,
        "driver_coordinates": d,
        "target_coordinates": k,
        "driver_rank": rank,
        "augmented_target_rank": augmented_rank,
        "unrestricted_target_extension_dimension": augmented_rank - rank,
        "universal_atomic_dimension_deficit": n - 1 - rank,
        "universal_atomic_complete": rank == n - 1,
        "conditional_driver_mean": [str(x) for x in means],
        "conditional_utility_mean": [str(x) for x in utility_means],
        "source_law_and_observer_verified": False,
        "shared_parameter_head_solved": False,
        "actual_checkpoint_tensor_binding": "UNAVAILABLE",
        "checkpoint_edit_authorized": False,
        "stochastic_fbsde_global_qualified": False,
        "external_efficacy_claimed": False,
        "model_forward_count": 0,
        "training_steps": 0,
        "checkpoint_mutation_count": 0,
    }
    driver_witnesses = _observation_witnesses(driver, cells)
    target_witnesses = _observation_witnesses(utility, cells)
    result["nonobservable_driver_witnesses"] = driver_witnesses
    result["nonobservable_target_witnesses"] = target_witnesses
    if driver_witnesses:
        result["status"] = "DENY_NONADAPTED_DRIVER"
    else:
        result["universal_observable_dimension_deficit"] = m - 1 - rank
        result["universal_observable_complete"] = rank == m - 1
        if target_witnesses:
            result["status"] = "REQUIRES_DIFFERENT_FILTRATION_OR_TARGET"
        elif rank != d:
            result["status"] = "DENY_SINGULAR_CURRENT_PROFILE"
        else:
            sigma, cross, coefficient, residual = _normal_equations(
                centered_driver, centered_utility, p, arithmetic)
            residual_rank = _rank(residual, arithmetic)
            if residual_rank != augmented_rank - rank:
                raise Denied("INTERNAL_RESIDUAL_RANK_MISMATCH")
            result["covariance"] = _strings(sigma)
            result["cross_moment_driver_by_utility"] = _strings(cross)
            result["coefficient_driver_by_utility"] = _strings(coefficient)
            result["atom_by_utility_residual"] = _strings(residual)
            result["target_residual_rank"] = residual_rank
            result["target_complete"] = residual_rank == 0
            if residual_rank == 0:
                result["status"] = "COMPILED_FORMAL_CONDITIONAL_COEFFICIENTS"
            elif d + residual_rank > 4:
                result["status"] = "REQUIRES_NEW_DRIVER_DIMENSION_PROFILE"
            else:
                result["status"] = "REQUIRES_DECLARED_OBSERVABLE_DRIVER_EXTENSION"
                _, independent_columns = _rref(residual, arithmetic)
                result["residual_basis_target_columns"] = independent_columns
                result["mathematical_residual_basis"] = _strings([
                    [row[j] for j in independent_columns] for row in residual])
                result["basis_is_admitted_runtime_driver"] = False
    result["exact_arithmetic_operations"] = arithmetic.operations
    result["operation_limit"] = MAX_OPERATIONS
    result["intermediate_bit_limit"] = MAX_INTERNAL_BITS
    return result


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise Denied("DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def run_bytes(raw):
    if type(raw) is not bytes or len(raw) > MAX_INPUT_BYTES:
        raise Denied("INPUT_BYTE_BUDGET")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    result = analyze(data)
    result["input_bytes"] = len(raw)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    return result


def main():
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    try:
        result = run_bytes(raw)
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError) as exc:
        result = {
            "schema": "hepta.ndu.conditional_compile_result.v1",
            "status": "DENY",
            "reason": str(exc),
            "checkpoint_edit_authorized": False,
            "stochastic_fbsde_global_qualified": False,
            "model_forward_count": 0, "training_steps": 0,
            "checkpoint_mutation_count": 0,
        }
    encoded = json.dumps(result, sort_keys=True, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_OUTPUT_BYTES:
        raise SystemExit("OUTPUT_BYTE_BUDGET")
    print(encoded)


if __name__ == "__main__":
    main()
