"""Deterministic, certificate-free PSD diagnosis by fraction-free elimination.

Research reference only; no native ingress is changed. Input profile: symmetric
integer G, 1<=d<=65, abs(Gij)<=2**70. No sender-supplied C or D is consumed.
Positive pivots extend a principal subset; genuine zero rows are skipped without
changing its determinant. Every live entry remains a bordered minor of G.
"""

MAX_DIMENSION = 65
MAX_ENTRY = 1 << 70
STORED_BITS = 4746
SCRATCH_BITS = 9493
MAX_UPDATES = 45760


class BitBudgetExceeded(ArithmeticError):
    pass


def validate_matrix(matrix):
    if not isinstance(matrix, (list, tuple)) or not 1 <= len(matrix) <= MAX_DIMENSION:
        raise ValueError("matrix dimension must be in [1,65]")
    n = len(matrix)
    if any(not isinstance(row, (list, tuple)) or len(row) != n for row in matrix):
        raise ValueError("matrix must be square")
    if any(type(word) is not int or abs(word) > MAX_ENTRY
           for row in matrix for word in row):
        raise ValueError("matrix requires integer magnitudes <= 2**70")
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        raise ValueError("matrix must be symmetric")
    return n


def _bits(value):
    return abs(value).bit_length()


def _limbs(value):
    return (_bits(value) + 31) // 32


def verify_psd_fraction_free(matrix, *, stored_limit_bits=STORED_BITS,
                             scratch_limit_bits=SCRATCH_BITS):
    """Return psd, not_psd, or unresolved_bit_budget using exact Python integers.

    Lower-than-profile budgets are allowed only to exercise refusal semantics.
    A budget failure is never returned as not_psd. Nonexact division raises an
    internal-invariant error, rather than returning a mathematical verdict.
    Negative verdicts include an explicitly negative original principal minor.
    """
    n = validate_matrix(matrix)
    if (type(stored_limit_bits) is not int or not 1 <= stored_limit_bits <= STORED_BITS
            or type(scratch_limit_bits) is not int
            or not 1 <= scratch_limit_bits <= SCRATCH_BITS):
        raise ValueError("invalid diagnostic bit limits")
    work = [list(matrix[i][i:]) for i in range(n)]
    live_limbs = sum(_limbs(word) for row in work for word in row)
    counters = {
        "schur_updates": 0,
        "nontrivial_exact_divisions": 0,
        "unit_divisions_elided": 0,
        "rejection_minor_divisions": 0,
        "maximum_stored_bits": max(_bits(word) for row in work for word in row),
        "maximum_product_bits": 0,
        "maximum_numerator_bits": 0,
        "maximum_denominator_bits": 1,
        "maximum_live_u32_magnitude_limbs": live_limbs,
    }
    positives, zeros = [], []
    denominator = 1

    def record(status, **extra):
        out = {
            "schema": "hepta.pft.proofless-fraction-free-psd.reference.v1",
            "dimension": n,
            "status": status,
            "rank": len(positives) if status == "psd" else None,
            "positive_pivot_indices": positives[:],
            "zero_pivot_indices": zeros[:],
            "external_psd_certificate_bytes": 0,
            "stored_limit_bits": stored_limit_bits,
            "scratch_limit_bits": scratch_limit_bits,
            "native_admission_executed": False,
            "row_realizability_established": False,
            "source_truth_established": False,
            "counters": counters.copy(),
        }
        out.update(extra)
        return out

    def check_stored(value):
        bits = _bits(value)
        counters["maximum_stored_bits"] = max(counters["maximum_stored_bits"], bits)
        if bits > stored_limit_bits:
            raise BitBudgetExceeded("stored minor exceeds requested bit limit")

    def product(left, right):
        value = left * right
        bits = _bits(value)
        counters["maximum_product_bits"] = max(counters["maximum_product_bits"], bits)
        if bits > scratch_limit_bits:
            raise BitBudgetExceeded("product exceeds requested scratch bit limit")
        return value

    def numerator(left, right):
        value = left - right
        bits = _bits(value)
        counters["maximum_numerator_bits"] = max(counters["maximum_numerator_bits"], bits)
        if bits > scratch_limit_bits:
            raise BitBudgetExceeded("subtraction exceeds requested scratch bit limit")
        return value

    try:
        if counters["maximum_stored_bits"] > stored_limit_bits:
            raise BitBudgetExceeded("input exceeds requested stored bit limit")
        for k in range(n):
            pivot = work[k][0]
            if pivot < 0:
                return record(
                    "not_psd", reason="negative_principal_minor",
                    negative_principal_indices=positives + [k],
                    negative_principal_minor_decimal=str(pivot))
            if pivot == 0:
                j = next((j for j in range(k + 1, n) if work[k][j-k] != 0), None)
                if j is not None:
                    square = product(work[k][j-k], work[k][j-k])
                    quotient, remainder = divmod(square, denominator)
                    counters["rejection_minor_divisions"] += 1
                    if remainder:
                        raise ArithmeticError("nonexact rejection-minor identity")
                    check_stored(quotient)
                    return record(
                        "not_psd", reason="zero_pivot_with_nonzero_cross",
                        negative_principal_indices=positives + [k, j],
                        negative_principal_minor_decimal=str(-quotient))
                zeros.append(k)
                # The principal set and its positive determinant stay unchanged.
                continue
            for i in range(k + 1, n):
                cross_i = work[k][i-k]
                for j in range(i, n):
                    previous = work[i][j-i]
                    left = product(pivot, previous)
                    right = product(cross_i, work[k][j-k])
                    value = numerator(left, right)
                    if denominator == 1:
                        quotient = value
                        counters["unit_divisions_elided"] += 1
                    else:
                        quotient, remainder = divmod(value, denominator)
                        counters["nontrivial_exact_divisions"] += 1
                        if remainder:
                            raise ArithmeticError("nonexact fraction-free Schur division")
                    check_stored(quotient)
                    work[i][j-i] = quotient
                    live_limbs += _limbs(quotient) - _limbs(previous)
                    counters["maximum_live_u32_magnitude_limbs"] = max(
                        counters["maximum_live_u32_magnitude_limbs"], live_limbs)
                    counters["schur_updates"] += 1
                    if counters["schur_updates"] > MAX_UPDATES:
                        raise ArithmeticError("profile Schur-work bound exceeded")
            denominator = pivot
            counters["maximum_denominator_bits"] = max(
                counters["maximum_denominator_bits"], _bits(denominator))
            positives.append(k)
        return record("psd")
    except BitBudgetExceeded as error:
        return record("unresolved_bit_budget", reason=str(error))
