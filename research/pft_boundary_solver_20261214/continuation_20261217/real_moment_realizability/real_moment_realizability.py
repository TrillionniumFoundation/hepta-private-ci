"""Exact diagnostic for real, unbounded rows with a constant bias column.

This module uses only the Python standard library. It does not decide integer
lattice realizability, coordinate bounds, provenance, privacy, or task utility.
No native verifier is modified. Fraction/integer inputs are required; binary
floats are rejected so the predicate has exact, auditable meaning.
"""

from fractions import Fraction


def _rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError("only int and Fraction inputs are accepted")
    return Fraction(value)


def _matrix(value, columns, name):
    if not isinstance(value, (list, tuple)):
        raise TypeError(name + " must be a list or tuple of rows")
    result = []
    for row in value:
        if not isinstance(row, (list, tuple)) or len(row) != columns:
            raise ValueError(name + " has an invalid row width")
        result.append([_rational(word) for word in row])
    return result


def _strings(matrix):
    return [[str(word) for word in row] for row in matrix]


def _quadratic(gram, vector):
    return sum(vector[i] * gram[i][j] * vector[j]
               for i in range(len(vector)) for j in range(len(vector)))


def _diagonalize(gram):
    """Return an exact lower congruence, or an original-space negative witness."""
    d = len(gram)
    work = [row[:] for row in gram]
    basis = [[Fraction(i == j) for j in range(d)] for i in range(d)]
    for pivot_index in range(d):
        pivot = work[pivot_index][pivot_index]
        if pivot < 0:
            return None, None, basis[pivot_index][:]
        if pivot == 0:
            other = next((j for j in range(pivot_index + 1, d)
                          if work[pivot_index][j] != 0), None)
            if other is not None:
                cross = work[pivot_index][other]
                other_diagonal = work[other][other]
                # In the transformed 2x2 block [[0,cross],[cross,c]],
                # (abs(c)+1, -cross) has strictly negative quadratic value.
                vector = [(abs(other_diagonal) + 1) * basis[pivot_index][k]
                          - cross * basis[other][k] for k in range(d)]
                return None, None, vector
            continue
        cross = {j: work[j][pivot_index]
                 for j in range(pivot_index + 1, d)}
        for j in range(pivot_index + 1, d):
            coefficient = cross[j] / pivot
            basis[j] = [basis[j][k] - coefficient * basis[pivot_index][k]
                        for k in range(d)]
        for j in range(pivot_index + 1, d):
            for k in range(j, d):
                value = work[j][k] - cross[j] * cross[k] / pivot
                work[j][k] = value
                work[k][j] = value
            work[j][pivot_index] = Fraction(0)
            work[pivot_index][j] = Fraction(0)
    return basis, [work[i][i] for i in range(d)], None


def _verify_certificate(gram, basis, diagonal):
    d = len(gram)
    if len(basis) != d or len(diagonal) != d:
        raise ValueError("certificate dimension mismatch")
    if any(basis[i][i] <= 0 for i in range(d)):
        raise ValueError("certificate requires a positive lower diagonal")
    if any(basis[i][j] != 0 for i in range(d) for j in range(i + 1, d)):
        raise ValueError("certificate is not lower triangular")
    if any(word < 0 for word in diagonal):
        raise ValueError("certificate diagonal is not nonnegative")
    product = [[sum(basis[i][k] * gram[k][j] for k in range(d))
                for j in range(d)] for i in range(d)]
    for i in range(d):
        for j in range(d):
            value = sum(product[i][k] * basis[j][k] for k in range(d))
            expected = diagonal[i] if i == j else Fraction(0)
            if value != expected:
                raise ValueError("certificate does not satisfy C G C^T = D")


def diagnose_real_moments(gram, rhs, sample_count, bias_word, *,
                          congruence=None, diagonal=None):
    """Decide whether real X,Y with fixed X[:,-1] can realize G and B.

    gram is d x d, rhs is q x d, and bias_word is a positive exact rational.
    The returned record is JSON serializable. Returned rational witnesses use
    Fraction strings, such as "2" or "3/5"; callers can parse with Fraction.

    A supplied certificate must have positive-diagonal lower-triangular C and
    nonnegative D. It is verified in full before it is used. An invalid supplied
    certificate raises ValueError; it does not label G non-PSD.
    """
    if isinstance(sample_count, bool) or not isinstance(sample_count, int):
        raise TypeError("sample_count must be an integer")
    if sample_count < 1:
        raise ValueError("sample_count must be positive")
    qword = _rational(bias_word)
    if qword <= 0:
        raise ValueError("bias_word must be positive")
    if not isinstance(gram, (list, tuple)) or not gram:
        raise ValueError("gram must be a nonempty square matrix")
    d = len(gram)
    g = _matrix(gram, d, "gram")
    b = _matrix(rhs, d, "rhs")
    if any(g[i][j] != g[j][i] for i in range(d) for j in range(d)):
        raise ValueError("gram must be symmetric")
    if (congruence is None) != (diagonal is None):
        raise ValueError("supply both congruence and diagonal, or neither")
    bias_matches = g[-1][-1] == sample_count * qword * qword
    record = {
        "schema": "hepta.pft.real-moment-realizability.diagnostic.v1",
        "scope": "real_unbounded_rows_only",
        "sample_count": sample_count,
        "dimension": d,
        "target_count": len(b),
        "bias_word_fraction": str(qword),
        "bias_moment_matches": bias_matches,
        "is_realizable_over_reals": False,
        "failures": [] if bias_matches else ["bias_moment_mismatch"],
    }
    if congruence is None:
        c, diag, negative = _diagonalize(g)
        if negative is not None:
            value = _quadratic(g, negative)
            if value >= 0:
                raise ArithmeticError("internal negative witness check failed")
            record.update(
                psd=False,
                rank=None,
                rank_within_sample_count=None,
                rhs_compatible=None,
                status="not_realizable",
                negative_witness_fraction_strings=[str(x) for x in negative],
                negative_quadratic_fraction=str(value),
            )
            record["failures"].append("not_psd")
            return record
    else:
        c = _matrix(congruence, d, "congruence")
        if not isinstance(diagonal, (list, tuple)):
            raise TypeError("diagonal must be a list or tuple")
        diag = [_rational(word) for word in diagonal]
    # Also independently multiply the internally constructed certificate.
    _verify_certificate(g, c, diag)
    rank = sum(word > 0 for word in diag)
    zero_indices = [i for i, word in enumerate(diag) if word == 0]
    violations = []
    for index in zero_indices:
        for action, row in enumerate(b):
            value = sum(row[j] * c[index][j] for j in range(d))
            if value != 0:
                violations.append({
                    "zero_diagonal_index": index,
                    "action": action,
                    "rhs_dot_null_vector_fraction": str(value),
                    "null_vector_fraction_strings": [str(x) for x in c[index]],
                })
    rank_ok = rank <= sample_count
    rhs_ok = not violations
    if not rank_ok:
        record["failures"].append("rank_exceeds_sample_count")
    if not rhs_ok:
        record["failures"].append("rhs_kernel_incompatible")
    feasible = bias_matches and rank_ok and rhs_ok
    record.update(
        psd=True,
        rank=rank,
        rank_within_sample_count=rank_ok,
        rhs_compatible=rhs_ok,
        status="realizable_over_reals" if feasible else "not_realizable",
        is_realizable_over_reals=feasible,
        congruence_fraction_strings=_strings(c),
        diagonal_fraction_strings=[str(word) for word in diag],
        zero_diagonal_indices=zero_indices,
        rhs_nullspace_violations=violations,
    )
    return record

