"""Fraction-free exact PSD construction with checked Bareiss divisions.

This is a separate producer. The frozen Fraction producer and native verifier
are unchanged. For each remaining row, R_i = previous_pivot * rational_basis_i;
the Schur block has the same common scale. Positive pivots update both by exact
division. A zero PSD pivot leaves the last positive pivot unchanged.

The reported bit budget covers integer construction intermediates explicitly
observed here. The shared independent verifier is outside that telemetry.
"""

from functools import reduce
from hashlib import sha256
import json
from math import gcd

from automatic_congruence import MAX_BITS, NATIVE_TRANSFORM_BOUND
from automatic_congruence import quadratic, validate_matrix, verify_congruence


class IntegerConstructionBudgetExceeded(ValueError):
    pass


class IntegerBudget:
    def __init__(self, maximum_bits):
        if type(maximum_bits) is not int or not 32 <= maximum_bits <= MAX_BITS:
            raise ValueError("maximum_bits must be an integer in [32, 16384]")
        self.maximum_bits = maximum_bits
        self.observed_bits = 0
        self.exact_divisions = 0

    def observe(self, value):
        self.observed_bits = max(self.observed_bits, abs(value).bit_length())
        if self.observed_bits > self.maximum_bits:
            raise IntegerConstructionBudgetExceeded("integer construction budget exceeded")
        return value

    def multiply(self, left, right):
        return self.observe(left * right)

    def subtract(self, left, right):
        return self.observe(left - right)

    def divide_exact(self, numerator, denominator):
        if denominator <= 0:
            raise ArithmeticError("Bareiss denominator must be positive")
        quotient, remainder = divmod(numerator, denominator)
        self.exact_divisions += 1
        if remainder != 0:
            raise ArithmeticError("Bareiss exact-division invariant failed")
        return self.observe(quotient)


def primitive_row(row, budget):
    common = reduce(gcd, (abs(value) for value in row), 0)
    if common == 0:
        raise ArithmeticError("zero integer basis row")
    return [budget.divide_exact(value, common) for value in row], common


def construct_bareiss(matrix, maximum_bits=MAX_BITS):
    """Return the same primitive PSD rows as exact rational Schur elimination.

    The verifier multiplies the original G independently. On a negative pivot
    or a zero pivot with a nonzero cross term, an exact original-space negative
    quadratic witness is checked instead. Budget exhaustion is unresolved.
    """
    n = validate_matrix(matrix)
    budget = IntegerBudget(maximum_bits)
    result = {
        "schema": "hepta.pft.bareiss-congruence.reference.v1",
        "matrix_sha256": sha256(json.dumps(matrix, separators=(",", ":")).encode()).hexdigest(),
        "width": n,
        "maximum_bits": maximum_bits,
        "native_transform_word_bound": NATIVE_TRANSFORM_BOUND,
        "native_admission_executed": False,
        "source_truth_established": False,
        "verification_included_in_bit_telemetry": False,
    }
    positive_pivots = 0
    zero_pivots = 0
    try:
        work = [[budget.observe(value) for value in row] for row in matrix]
        basis = [[int(i == j) for j in range(n)] for i in range(n)]
        transform = []
        diagonal = []
        previous = budget.observe(1)
        for k in range(n):
            pivot = work[k][k]
            negative = None
            if pivot < 0:
                negative = basis[k]
            elif pivot == 0:
                other = next((j for j in range(k + 1, n) if work[k][j]), None)
                if other is not None:
                    cross = work[k][other]
                    scale = budget.observe(abs(cross) + abs(work[other][other]))
                    negative = [budget.subtract(budget.multiply(scale, left),
                                                budget.multiply(cross, right))
                                for left, right in zip(basis[k], basis[other])]
            if negative is not None:
                witness, _ = primitive_row(negative, budget)
                value = quadratic(matrix, witness)
                if value >= 0:
                    raise ArithmeticError("negative witness failed independent verification")
                result.update(status="not_psd", failed_pivot=k,
                              negative_witness=witness, negative_quadratic=value)
                break

            row, common = primitive_row(basis[k], budget)
            if row[k] <= 0:
                raise ArithmeticError("primitive diagonal lost its positive sign")
            transform.append(row)
            numerator = budget.multiply(previous, pivot)
            denominator = budget.multiply(common, common)
            diagonal.append(budget.divide_exact(numerator, denominator))
            if pivot == 0:
                zero_pivots += 1
                # No rank increment: previous is the last positive minor, not 0.
                continue

            positive_pivots += 1
            column = [work[i][k] for i in range(n)]
            pivot_basis = basis[k]
            for i in range(k + 1, n):
                for j in range(k + 1):
                    numerator = budget.subtract(budget.multiply(pivot, basis[i][j]),
                                                budget.multiply(column[i], pivot_basis[j]))
                    basis[i][j] = budget.divide_exact(numerator, previous)
                # Other unprocessed columns remain zero; the own diagonal is
                # the new common denominator of this active rational basis row.
                basis[i][i] = pivot
            for i in range(k + 1, n):
                for j in range(i, n):
                    numerator = budget.subtract(budget.multiply(pivot, work[i][j]),
                                                budget.multiply(column[i], column[j]))
                    value = budget.divide_exact(numerator, previous)
                    work[i][j] = value
                    work[j][i] = value
                work[i][k] = 0
                work[k][i] = 0
            previous = pivot
        else:
            independently_checked = verify_congruence(matrix, transform)
            if independently_checked != diagonal:
                raise ArithmeticError("Bareiss diagonal differs from original-matrix verification")
            largest = max(abs(word) for row in transform for word in row)
            status = ("psd_transform_within_native_word_bound" if largest <= NATIVE_TRANSFORM_BOUND
                      else "psd_transform_outside_native_word_bound")
            result.update(status=status, rank=sum(word > 0 for word in diagonal),
                          transform=transform, transformed_diagonal=diagonal,
                          largest_transform_word=largest)
    except IntegerConstructionBudgetExceeded as error:
        result.update(status="unresolved_integer_construction_budget", error=str(error))
    result.update(maximum_construction_integer_bits=budget.observed_bits,
                  exact_divisions_checked=budget.exact_divisions,
                  positive_pivots_completed=positive_pivots,
                  zero_pivots_completed=zero_pivots)
    return result
