"""Deterministic proofless finite-profile PSD by exact characteristic signs.

Only the input Gram is transmitted. Modular upper-Hessenberg reduction yields
det(t I + G), reconstructed uniquely by signed CRT with a proved height bound.
Symmetry is essential: the nonnegative-coefficient criterion uses real roots.
This Python reference uses the same fixed qualified primes as the native core.
"""

import json
from pathlib import Path


PRIMES = tuple(json.loads((Path(__file__).with_name("native_primes.json")).read_text()))
MAX_WIDTH = 65
MAX_GRAM_MAGNITUDE = 1 << 70


def charpoly_plus_mod(matrix, prime):
    """Ascending coefficients of det(t I + matrix) over a prime field.

    The matrix need not be symmetric for this internal algebraic subroutine.
    Row/column similarity transforms preserve the entire characteristic
    polynomial, including when a selected pivot vanishes modulo this prime.
    """
    n = len(matrix)
    a = [[(-value) % prime for value in row] for row in matrix]
    for m in range(1, n):
        pivot = next((i for i in range(m, n) if a[i][m - 1]), None)
        if pivot is None:
            continue
        if pivot != m:
            a[m], a[pivot] = a[pivot], a[m]
            for row in a:
                row[m], row[pivot] = row[pivot], row[m]
        inverse = pow(a[m][m - 1], prime - 2, prime)
        for i in range(m + 1, n):
            factor = a[i][m - 1] * inverse % prime
            if factor == 0:
                continue
            for j in range(m - 1, n):
                a[i][j] = (a[i][j] - factor * a[m][j]) % prime
            # Left multiplication by E is paired with right E^{-1}.
            for j in range(n):
                a[j][m] = (a[j][m] + factor * a[j][i]) % prime
    polynomials = [[1]]
    for size in range(1, n + 1):
        previous = polynomials[-1]
        current = [0] * (size + 1)
        for degree, value in enumerate(previous):
            current[degree] = (current[degree] - a[size - 1][size - 1] * value) % prime
            current[degree + 1] = value
        product = 1
        for k in range(size - 1, 0, -1):
            product = product * a[k][k - 1] % prime
            if product == 0:
                break
            scale = a[k - 1][size - 1] * product % prime
            for degree, value in enumerate(polynomials[k - 1]):
                current[degree] = (current[degree] - scale * value) % prime
        polynomials.append(current)
    return polynomials[-1]


def coefficient_bound_bits(width, entry_exponent):
    """Strict bound |any coefficient| < 2**B for entries <= 2**exponent."""
    return width * entry_exponent + width + (width * (width - 1).bit_length() + 1) // 2


def analyze_psd(matrix):
    if not isinstance(matrix, (list, tuple)) or not 1 <= len(matrix) <= MAX_WIDTH:
        raise ValueError("matrix width must lie in [1,65]")
    n = len(matrix)
    if any(not isinstance(row, (list, tuple)) or len(row) != n for row in matrix):
        raise ValueError("matrix must be square")
    if any(type(word) is not int for row in matrix for word in row):
        raise TypeError("matrix entries must be Python integers")
    magnitude = max(abs(word) for row in matrix for word in row)
    if magnitude > MAX_GRAM_MAGNITUDE:
        raise ValueError("Gram entry magnitude exceeds 2^70")
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(i)):
        raise ValueError("Gram must be symmetric")
    exponent = (magnitude - 1).bit_length() if magnitude else 0
    bound = coefficient_bound_bits(n, exponent)
    count = (bound + 1) // 30 + 1
    if count > len(PRIMES):
        raise ArithmeticError("qualified prime table is too short")
    residues = [0] * (n + 1)
    modulus = 1
    for prime in PRIMES[:count]:
        values = charpoly_plus_mod(matrix, prime)
        inverse = pow(modulus % prime, prime - 2, prime)
        for index, value in enumerate(values):
            increment = (value - residues[index] % prime) * inverse % prime
            residues[index] += modulus * increment
        modulus *= prime
    if modulus <= (1 << (bound + 1)):
        raise ArithmeticError("CRT reconstruction modulus is insufficient")
    coefficients = [value if 2 * value < modulus else value - modulus for value in residues]
    if coefficients[-1] != 1 or any(abs(value) >= (1 << bound) for value in coefficients):
        raise ArithmeticError("characteristic polynomial violated its proved coefficient bound")
    psd = all(value >= 0 for value in coefficients)
    nullity = next(i for i, value in enumerate(coefficients) if value) if psd else None
    return {"schema": "hepta.pft.proofless-charpoly-psd.reference.v1",
            "is_psd": psd, "width": n, "rank_if_psd": n - nullity if psd else None,
            "coefficients_ascending": coefficients, "coefficient_bound_bits": bound,
            "actual_maximum_coefficient_bits": max(abs(v).bit_length() for v in coefficients),
            "entry_bound_exponent": exponent, "prime_count": count,
            "crt_modulus_bits": modulus.bit_length(),
            "transmitted_witness_bytes": 0,
            "source_authenticated": False, "bounded_integer_rows_proved": False,
            "native_execution_observed": False}
