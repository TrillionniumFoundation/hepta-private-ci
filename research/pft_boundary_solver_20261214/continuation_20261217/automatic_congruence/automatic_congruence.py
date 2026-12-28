"""Exact PSD diagnosis and automatic witnesses for three native admission routes.

Exact rational LDL constructs an integer C and nonnegative D with C G C^T = D.
The existing SDD route is preferred when it applies; the legacy congruence route
retains its 2^20 word bound. Larger witnesses use the separate deterministic CRT
route with 5120-bit C and 10240-bit D words. Constructing a proposal does not
execute any native admission, authenticate source rows, or evaluate task quality.
Only arithmetic properties of the supplied integer matrix are established.
"""

import argparse
from fractions import Fraction
from functools import reduce
from hashlib import sha256
import json
from math import gcd, lcm
from pathlib import Path

NATIVE_TRANSFORM_BOUND = 1 << 20
MAX_WIDTH = 65
MAX_ENTRY = 1 << 70
MAX_BITS = 16_384


class ExactBudgetExceeded(ValueError):
    pass


class Budget:
    def __init__(self, maximum_bits):
        if type(maximum_bits) is not int or not 32 <= maximum_bits <= MAX_BITS:
            raise ValueError("maximum_bits must be an integer in [32, 16384]")
        self.maximum_bits = maximum_bits
        self.observed_bits = 0

    def check(self, value):
        value = Fraction(value)
        size = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.observed_bits = max(self.observed_bits, size)
        if size > self.maximum_bits:
            raise ExactBudgetExceeded("exact intermediate exceeded the declared bit budget")
        return value


def validate_matrix(matrix):
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_WIDTH:
        raise ValueError("matrix width must be in [1, 65]")
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise ValueError("matrix must be square")
    if any(type(x) is not int or abs(x) > MAX_ENTRY for row in matrix for x in row):
        raise ValueError("matrix words must be exact integers of magnitude at most 2^70")
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        raise ValueError("matrix must be symmetric")
    return n


def primitive_integer_row(row, budget):
    denominator = 1
    for value in row:
        denominator = lcm(denominator, value.denominator)
        budget.check(denominator)
    words = []
    for value in row:
        word = value.numerator * (denominator // value.denominator)
        budget.check(word)
        words.append(word)
    common = reduce(gcd, (abs(x) for x in words), 0)
    if common == 0:
        raise ValueError("zero congruence row")
    return [x // common for x in words]


def quadratic(matrix, vector):
    return sum(vector[i] * matrix[i][j] * vector[j]
               for i in range(len(matrix)) for j in range(len(matrix)))


def verify_congruence(matrix, transform):
    """Independently multiply the original matrix; do not trust elimination state."""
    n = validate_matrix(matrix)
    if len(transform) != n or any(len(row) != n for row in transform):
        raise ValueError("transform shape")
    if any(type(x) is not int for row in transform for x in row):
        raise ValueError("transform words must be integers")
    if any(transform[i][i] <= 0 for i in range(n)):
        raise ValueError("transform diagonal must be positive")
    if any(transform[i][j] != 0 for i in range(n) for j in range(i + 1, n)):
        raise ValueError("transform must be lower triangular")
    product = [[sum(transform[i][k] * matrix[k][j] for k in range(n))
                for j in range(n)] for i in range(n)]
    result = [[sum(product[i][k] * transform[j][k] for k in range(n))
               for j in range(n)] for i in range(n)]
    if any(result[i][j] != 0 for i in range(n) for j in range(n) if i != j):
        raise ValueError("transform does not diagonalize the original matrix")
    diagonal = [result[i][i] for i in range(n)]
    if any(x < 0 for x in diagonal):
        raise ValueError("transformed matrix has a negative diagonal")
    return diagonal


def construct(matrix, maximum_bits=MAX_BITS):
    """Produce a verified PSD transform or an exact negative quadratic witness.

    PSD is proved by an invertible congruence with nonnegative diagonal.
    At a zero pivot any nonzero off-diagonal supplies a negative direction.
    The bit limit checks reduced rational values and cleared integer rows.
    It does not measure transient products or verifier arithmetic. Exhaustion
    is an unresolved computation, not a PSD verdict.
    """
    n = validate_matrix(matrix)
    budget = Budget(maximum_bits)
    digest = sha256(json.dumps(matrix, separators=(",", ":")).encode()).hexdigest()
    result = {
        "schema": "hepta.pft.automatic-congruence.reference.v1",
        "matrix_sha256": digest,
        "width": n,
        "maximum_bits": maximum_bits,
        "native_transform_word_bound": NATIVE_TRANSFORM_BOUND,
        "native_admission_executed": False,
        "source_truth_established": False,
    }
    try:
        work = [[budget.check(x) for x in row] for row in matrix]
        basis = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
        for k in range(n):
            pivot = work[k][k]
            witness = None
            if pivot < 0:
                witness = basis[k]
            elif pivot == 0:
                j = next((j for j in range(k + 1, n) if work[k][j] != 0), None)
                if j is not None:
                    a, b = work[k][j], work[j][j]
                    coefficient = budget.check(-a / (abs(a) + abs(b)))
                    witness = [budget.check(x + coefficient * y)
                               for x, y in zip(basis[k], basis[j])]
            if witness is not None:
                words = primitive_integer_row(witness, budget)
                value = quadratic(matrix, words)
                if value >= 0:
                    raise ArithmeticError("negative witness failed independent verification")
                result.update(status="not_psd", negative_witness=words,
                              negative_quadratic=value, failed_pivot=k)
                break
            if pivot == 0:
                continue
            factors = {i: budget.check(work[i][k] / pivot) for i in range(k + 1, n)}
            for i in range(k + 1, n):
                basis[i] = [budget.check(x - factors[i] * y)
                            for x, y in zip(basis[i], basis[k])]
            for i in range(k + 1, n):
                for j in range(i, n):
                    value = budget.check(work[i][j] - factors[i] * work[k][j])
                    work[i][j] = value
                    work[j][i] = value
            for i in range(k + 1, n):
                work[i][k] = Fraction(0)
                work[k][i] = Fraction(0)
        else:
            transform = [primitive_integer_row(row, budget) for row in basis]
            diagonal = verify_congruence(matrix, transform)
            largest = max(abs(x) for row in transform for x in row)
            status = "psd_transform_within_native_word_bound"
            if largest > NATIVE_TRANSFORM_BOUND:
                status = "psd_transform_outside_native_word_bound"
            result.update(status=status, rank=sum(x > 0 for x in diagonal),
                          transform=transform, transformed_diagonal=diagonal,
                          largest_transform_word=largest)
    except ExactBudgetExceeded as error:
        result.update(status="unresolved_reduced_bit_budget", error=str(error))
    result["maximum_reduced_word_bits"] = budget.observed_bits
    return result


def native_route(matrix, maximum_bits=MAX_BITS):
    """Reuse the unchanged SDD ingress when it already has a direct proof.

    A diagonalizing transform may be large even when C=I already proves SDD.
    Exact LDL remains the separate complete mathematical PSD diagnostic.
    """
    n = validate_matrix(matrix)
    if all(matrix[i][i] >= sum(abs(matrix[i][j]) for j in range(n) if i != j)
           for i in range(n)):
        return {"route": "existing_sdd", "gram_unchanged": True,
                "transform": [[int(i == j) for j in range(n)] for i in range(n)],
                "native_admission_executed": False}
    result = construct(matrix, maximum_bits)
    if result["status"] == "psd_transform_within_native_word_bound":
        route = "existing_integer_congruence"
    elif result["status"] == "psd_transform_outside_native_word_bound":
        route = "exact_integer_congruence"
    else:
        route = "no_psd_proposal"
    return {"route": route, "gram_unchanged": True, "exact_diagnosis": result,
            "native_admission_executed": False}


def native_integer_word(value):
    """Canonical native witness word; the receiver independently enforces limits."""
    if type(value) is not int:
        raise ValueError("integer witness required")
    magnitude = abs(value)
    words = []
    while magnitude:
        words.append(magnitude & 0xFFFFFFFF)
        magnitude >>= 32
    return {"sign": "negative" if value < 0 else "nonnegative", "words_le": words}


def native_exact_witness(diagnosis):
    if not diagnosis["status"].startswith("psd_"):
        raise ValueError("a PSD congruence must be constructed first")
    transform = [word for row in diagnosis["transform"] for word in row]
    diagonal = diagnosis["transformed_diagonal"]
    if any(abs(word).bit_length() > 5120 for word in transform):
        raise ValueError("native transform word budget")
    if any(word < 0 or word.bit_length() > 10240 for word in diagonal):
        raise ValueError("native diagonal word budget")
    return {"transform": list(map(native_integer_word, transform)),
            "diagonal": list(map(native_integer_word, diagonal))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.stat().st_size > 2_000_000:
        raise ValueError("input byte budget")
    payload = json.loads(args.input.read_text())
    result = construct(payload["gram"])
    with args.output.open("x") as file:
        json.dump(result, file, sort_keys=True, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
