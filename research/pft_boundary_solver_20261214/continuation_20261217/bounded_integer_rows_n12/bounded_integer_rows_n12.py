"""Complete bounded-integer joint Gram/RHS construction for one or two rows.

Given G = X.T X and B = Y.T X, the last column of X is the fixed positive
integer Q. Bounds are symmetric, coordinate-specific integer limits:
abs(X[i,j]) <= feature_bounds[j], abs(Y[i,a]) <= target_bounds[a].
The bias column is not included in feature_bounds.

Only n=1 and n=2 are supported. Other positive sample counts return
status="unsupported", with feasible=None; they are never labeled infeasible.
This decides existence of numerical rows, not sample-ID or source authenticity.
No native verifier is modified.
"""

from math import isqrt


SCHEMA = "hepta.pft.bounded-integer-rows.n1-n2.v1"


def _integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(name + " must be an integer")
    return value


def _bounds(values, count, name):
    if not isinstance(values, (list, tuple)) or len(values) != count:
        raise ValueError(name + " has the wrong length")
    out = [_integer(value, name) for value in values]
    if any(value < 0 for value in out):
        raise ValueError(name + " must be nonnegative")
    return out


def _matrix(value, columns, name):
    if not isinstance(value, (list, tuple)):
        raise TypeError(name + " must be a list or tuple of rows")
    out = []
    for row in value:
        if not isinstance(row, (list, tuple)) or len(row) != columns:
            raise ValueError(name + " has an invalid row width")
        out.append([_integer(word, name) for word in row])
    return out


def _record(n, qword, width, actions, status, reason):
    return {
        "schema": SCHEMA,
        "sample_count": n,
        "bias_word": qword,
        "feature_width": width,
        "target_width": actions,
        "status": status,
        "feasible": {"feasible": True, "infeasible": False,
                     "unsupported": None}[status],
        "reason": reason,
        "scope": "numerical_row_existence_only",
        "sample_ids_authenticated": False,
        "source_authenticated": False,
    }


def _accept(g, b, n, qword, bounds_x, bounds_y, features, targets, method,
            feature_sums=None, feature_difference=None,
            target_sums=None, target_difference=None, anchor=None):
    """Independently reconstruct every supplied moment before returning a witness."""
    width, actions = len(bounds_x), len(bounds_y)
    augmented = [row + [qword] for row in features]
    if len(features) != n or len(targets) != n:
        raise ArithmeticError("internal witness row count mismatch")
    if any(len(row) != width for row in features):
        raise ArithmeticError("internal feature width mismatch")
    if any(len(row) != actions for row in targets):
        raise ArithmeticError("internal target width mismatch")
    if any(abs(row[j]) > bounds_x[j] for row in features for j in range(width)):
        raise ArithmeticError("internal feature bound failure")
    if any(abs(row[a]) > bounds_y[a] for row in targets for a in range(actions)):
        raise ArithmeticError("internal target bound failure")
    reconstructed_g = [[sum(row[i] * row[j] for row in augmented)
                        for j in range(width + 1)] for i in range(width + 1)]
    reconstructed_b = [[sum(targets[k][a] * augmented[k][j] for k in range(n))
                        for j in range(width + 1)] for a in range(actions)]
    if reconstructed_g != g or reconstructed_b != b:
        raise ArithmeticError("internal complete moment reconstruction failed")
    result = _record(n, qword, width, actions, "feasible", method)
    result["rows"] = [{"features": features[k], "targets": targets[k]}
                      for k in range(n)]
    result["construction"] = {
        "feature_sums": feature_sums,
        "feature_difference": feature_difference,
        "target_sums": target_sums,
        "target_difference": target_difference,
        "positive_anchor_index": anchor,
    }
    result["complete_moments_reconstructed"] = True
    return result


def construct_bounded_integer_rows(gram, rhs, sample_count, bias_word,
                                   feature_bounds, target_bounds):
    """Return a complete witness, an infeasibility verdict, or unsupported.

    Malformed shapes/types and negative coordinate bounds raise errors.
    Well-formed but inconsistent numerical moments return infeasible.
    All arithmetic is exact Python integer arithmetic, including square roots.
    A feasible result contains rows with implicit constant bias_word; each row
    has separate features and targets lists. No output asserts provenance.
    """
    n = _integer(sample_count, "sample_count")
    qword = _integer(bias_word, "bias_word")
    if n < 1 or qword < 1:
        raise ValueError("sample_count and bias_word must be positive")
    if not isinstance(gram, (list, tuple)) or not gram:
        raise ValueError("gram must be a nonempty square matrix")
    dimension = len(gram)
    width = dimension - 1
    g = _matrix(gram, dimension, "gram")
    b = _matrix(rhs, dimension, "rhs")
    actions = len(b)
    mx = _bounds(feature_bounds, width, "feature_bounds")
    ty = _bounds(target_bounds, actions, "target_bounds")

    def reject(reason):
        return _record(n, qword, width, actions, "infeasible", reason)

    if n not in (1, 2):
        return _record(n, qword, width, actions, "unsupported",
                       "sample_count_outside_supported_set_1_2")
    if any(g[i][j] != g[j][i]
           for i in range(dimension) for j in range(dimension)):
        return reject("gram_not_symmetric")
    if g[-1][-1] != n * qword * qword:
        return reject("bias_moment_mismatch")
    if any(g[j][-1] % qword != 0 for j in range(width)):
        return reject("feature_sum_not_integer")
    if any(row[-1] % qword != 0 for row in b):
        return reject("target_sum_not_integer")
    sums_x = [g[j][-1] // qword for j in range(width)]
    sums_y = [row[-1] // qword for row in b]

    if n == 1:
        x, y = sums_x, sums_y
        if any(abs(x[j]) > mx[j] for j in range(width)):
            return reject("feature_magnitude_bound")
        if any(g[i][j] != x[i] * x[j]
               for i in range(width) for j in range(width)):
            return reject("feature_moments_mismatch")
        if any(abs(y[a]) > ty[a] for a in range(actions)):
            return reject("target_magnitude_bound")
        if any(b[a][j] != y[a] * x[j]
               for a in range(actions) for j in range(width)):
            return reject("target_rhs_mismatch")
        return _accept(g, b, n, qword, mx, ty, [x], [y], "unique_single_row",
                       feature_sums=sums_x, target_sums=sums_y)

    # For two rows: s=x1+x2 and d=x1-x2 satisfy A=d d.T exactly.
    difference_gram = [[2 * g[i][j] - sums_x[i] * sums_x[j]
                       for j in range(width)] for i in range(width)]
    zero_difference = all(word == 0 for row in difference_gram for word in row)
    if zero_difference:
        if any(word % 2 != 0 for word in sums_x):
            return reject("feature_row_not_integer")
        x = [word // 2 for word in sums_x]
        if any(abs(x[j]) > mx[j] for j in range(width)):
            return reject("feature_magnitude_bound")
        if any(2 * b[a][j] != sums_y[a] * sums_x[j]
               for a in range(actions) for j in range(width)):
            return reject("target_rhs_mismatch")
        if any(abs(sums_y[a]) > 2 * ty[a] for a in range(actions)):
            return reject("target_magnitude_bound")
        y1 = [word // 2 for word in sums_y]
        y2 = [sums_y[a] - y1[a] for a in range(actions)]
        return _accept(
            g, b, n, qword, mx, ty, [x[:], x[:]], [y1, y2],
            "identical_features_balanced_targets",
            feature_sums=sums_x, feature_difference=[0] * width,
            target_sums=sums_y,
            target_difference=[y1[a] - y2[a] for a in range(actions)])

    if any(difference_gram[j][j] < 0 for j in range(width)):
        return reject("feature_difference_negative_diagonal")
    anchor = next((j for j in range(width)
                   if difference_gram[j][j] > 0), None)
    if anchor is None:
        return reject("feature_difference_missing_positive_diagonal")
    positive_root = isqrt(difference_gram[anchor][anchor])
    if positive_root * positive_root != difference_gram[anchor][anchor]:
        return reject("feature_difference_not_square")
    if any(difference_gram[j][anchor] % positive_root != 0
           for j in range(width)):
        return reject("feature_difference_not_integer")
    difference_x = [difference_gram[j][anchor] // positive_root
                    for j in range(width)]
    if any(difference_gram[i][j] != difference_x[i] * difference_x[j]
           for i in range(width) for j in range(width)):
        return reject("feature_difference_outer_product_mismatch")
    if any((sums_x[j] + difference_x[j]) % 2 != 0 for j in range(width)):
        return reject("feature_row_not_integer")
    x1 = [(sums_x[j] + difference_x[j]) // 2 for j in range(width)]
    x2 = [(sums_x[j] - difference_x[j]) // 2 for j in range(width)]
    if any(abs(row[j]) > mx[j] for row in (x1, x2) for j in range(width)):
        return reject("feature_magnitude_bound")

    difference_y = []
    for action in range(actions):
        residual = [2 * b[action][j] - sums_y[action] * sums_x[j]
                    for j in range(width)]
        if residual[anchor] % positive_root != 0:
            return reject("target_difference_not_integer")
        value = residual[anchor] // positive_root
        if any(residual[j] != value * difference_x[j] for j in range(width)):
            return reject("target_difference_vector_mismatch")
        if (sums_y[action] + value) % 2 != 0:
            return reject("target_row_not_integer")
        difference_y.append(value)
    y1 = [(sums_y[a] + difference_y[a]) // 2 for a in range(actions)]
    y2 = [(sums_y[a] - difference_y[a]) // 2 for a in range(actions)]
    if any(abs(row[a]) > ty[a] for row in (y1, y2) for a in range(actions)):
        return reject("target_magnitude_bound")
    return _accept(
        g, b, n, qword, mx, ty, [x1, x2], [y1, y2],
        "nonzero_feature_difference_positive_anchor",
        feature_sums=sums_x, feature_difference=difference_x,
        target_sums=sums_y, target_difference=difference_y, anchor=anchor)
