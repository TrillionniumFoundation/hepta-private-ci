"""Independent closed-form Hadamard reference; never imports the candidate.

H_{r,k}=(-1)^popcount(r&k), H H^T=8I. Seven scaled nonconstant
columns plus the bias column give a known right inverse. No elimination,
Gram inversion, candidate Work, candidate _affine or candidate solver is used.
"""
from fractions import Fraction as Q

PERMUTATION = (3, 0, 7, 2, 5, 1, 6, 4)
ASCII = (33, 126, 48, 65, 90, 97, 123, 64)

def parity_sign(a, b):
    bits = a & b
    parity = 0
    while bits:
        parity ^= bits & 1
        bits >>= 1
    return Q(-1 if parity else 1)

def closed_form(epsilon, alpha):
    if type(epsilon) is not Q or type(alpha) is not Q or epsilon <= 0 or alpha <= 0:
        raise ValueError("Positive declared exact reference constants")
    columns = {label - 33: i for i, label in enumerate(ASCII)}
    matrix = []
    for k in range(17):
        row = []
        for c in range(94):
            if c not in columns or 7 <= k < 16:
                value = Q()
            elif k == 16:
                value = alpha / 8
            else:
                value = alpha * parity_sign(PERMUTATION[columns[c]], k + 1) / (8 * epsilon)
            row.append(value)
        matrix.append(tuple(row))
    expected_logits = tuple(tuple(alpha if c == ASCII[i] - 33 else Q() for c in range(94))
                            for i in range(8))
    gram = tuple(tuple(8 * epsilon * epsilon * Q(i == j) + 1 - epsilon * epsilon
                       for j in range(8)) for i in range(8))
    # Only the epsilon=3/4 case has non-dyadic weights after the fixed scaling.
    if epsilon == Q(3, 4):
        magnitude_word = "0x1.5555555555555p-3"
        magnitude = Q.from_float(float.fromhex(magnitude_word))
        converted_margin = 6 * magnitude
        converted_logits = tuple(tuple(Q(1) - Q(7, 1 << 57) if c == ASCII[i] - 33
                                       else Q(1, 1 << 57) if c in columns else Q()
                                       for c in range(94)) for i in range(8))
    else:
        magnitude_word = "0x1.0000000000000p-3" if epsilon == 1 else "0x1.0000000000000p+2"
        converted_margin = alpha
        converted_logits = expected_logits
    # Literal reference words, not a second call to Fraction->float conversion.
    bias_word = "0x1.0000000000000p-4" if epsilon == Q(1, 64) else "0x1.0000000000000p-3"
    expected_words = []
    for k in range(17):
        row = []
        for c in range(94):
            if c not in columns or 7 <= k < 16:
                word = "0x0.0p+0"
            elif k == 16:
                word = bias_word
            else:
                word = magnitude_word if parity_sign(PERMUTATION[columns[c]], k + 1) > 0 else "-" + magnitude_word
            row.append(word)
        expected_words.append(tuple(row))
    return {"matrix17x94": tuple(matrix), "gram": gram, "exact_logits": expected_logits,
            "converted_matrix_words": tuple(expected_words),
            "converted_logits": converted_logits, "converted_margin": converted_margin,
            "labels": ASCII, "alpha": alpha, "maximum_absolute_weight": max(abs(x) for row in matrix for x in row),
            "reference_kind": "Independent orthogonal-column closed form, no candidate solve",
            "expected_non_dyadic_margin": Q(1) - Q(1, 1 << 54) if epsilon == Q(3, 4) else None}

def affine_from_words(feature_words, matrix_words):
    """Direct independent exact audit of retained converted words, no NumPy."""
    if len(feature_words) != 8 or len(matrix_words) != 17:
        raise ValueError("Complete eight by17 reference layout")
    phi = tuple(tuple(Q.from_float(float.fromhex(x)) for x in row) + (Q(1),)
                for row in feature_words)
    matrix = tuple(tuple(Q.from_float(float.fromhex(x)) for x in row) for row in matrix_words)
    return tuple(tuple(sum((phi[i][k] * matrix[k][c] for k in range(17)), Q())
                       for c in range(94)) for i in range(8))
