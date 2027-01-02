"""Independent exact LDL and direction checks for Q=I projection only.
Does not import the producer or cache; no solver is run by module import.
"""
from .rational import Q, N, need

MAX_DIRECTIONS = 128 * 64

def verify_factor(selected, gram, lower, diagonal, a):
    """All entries checked, including the empty working set."""
    a.mark("schur_factor_checks_attempted", cap=MAX_DIRECTIONS)
    k = len(selected)
    need(type(selected) is tuple and 0 <= k <= N
         and all(type(row) is tuple and len(row) == N for row in selected),
         "SCHUR_SELECTED_SHAPE")
    need(type(gram) is tuple and type(lower) is tuple and type(diagonal) is tuple
         and len(gram) == len(lower) == len(diagonal) == k
         and all(type(row) is tuple and len(row) == k for row in gram + lower),
         "SCHUR_FACTOR_SHAPE")
    for row in selected + gram + lower:
        for value in row:
            a.check(value)
    for i, value in enumerate(diagonal):
        a.check(value)
        need(value > 0, "SCHUR_POSITIVE_DIAGONAL")
        for j in range(k):
            if j >= i:
                need(lower[i][j] == (Q(1) if i == j else Q()),
                     "SCHUR_UNIT_LOWER_TRIANGULAR")
    # Fresh reverse-column products, independent of the producer Gram.
    for i in range(k):
        for j in range(k):
            expected = Q()
            for column in range(N-1, -1, -1):
                expected = a.add(expected, a.mul(selected[i][column],
                                                selected[j][column]))
            need(gram[i][j] == expected, "SCHUR_GRAM_ENTRY")
            actual = Q()
            for h in range(min(i, j), -1, -1):
                term = a.mul(a.mul(lower[i][h], diagonal[h]), lower[j][h])
                actual = a.add(actual, term)
            need(actual == expected, "SCHUR_LDL_ENTRY")
            a.mark("schur_factor_entries_checked", cap=MAX_DIRECTIONS*N*N)
    a.mark("schur_factor_checks_completed")
    return True

def verify_direction(selected, gradient, direction, multipliers, a):
    """Check p+g-A_W^T lambda=0 and A_W p=0 in exact reverse order."""
    a.mark("schur_direction_checks_attempted", cap=MAX_DIRECTIONS)
    need(type(selected) is tuple and len(selected) <= N
         and type(multipliers) is tuple and len(multipliers) == len(selected),
         "SCHUR_DIRECTION_MULTIPLIERS")
    need(type(gradient) is tuple and len(gradient) == N, "SCHUR_GRADIENT_SHAPE")
    for value in gradient:
        a.check(value)
    a.state(direction)
    for value in multipliers:
        a.check(value)
    for row in reversed(selected):
        tangent = Q()
        for j in range(N-1, -1, -1):
            tangent = a.add(tangent, a.mul(row[j], direction[j]))
        need(tangent == 0, "SCHUR_EXACT_TANGENCY")
        a.mark("schur_direction_tangent_rows_checked", cap=MAX_DIRECTIONS*N)
    for j in range(N-1, -1, -1):
        action = Q()
        for h in range(len(selected)-1, -1, -1):
            action = a.add(action, a.mul(selected[h][j], multipliers[h]))
        need(a.sub(a.add(direction[j], gradient[j]), action) == 0,
             "SCHUR_EXACT_STATIONARITY")
        a.mark("schur_direction_stationarity_components_checked",
               cap=MAX_DIRECTIONS*N)
    a.mark("schur_direction_checks_completed")
    return True
