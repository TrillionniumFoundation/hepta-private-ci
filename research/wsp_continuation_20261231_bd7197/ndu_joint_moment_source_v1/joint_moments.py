"""Exact fixed-policy joint reward moments; no gradients, sampling or model calls."""
from fractions import Fraction as Q
from math import isqrt

MAX_STATES = 8
MAX_ABSORBING = 4
MAX_EDGES = 16
MAX_INPUT_BITS = 2048
MAX_WORK_BITS = 65536

class ContractError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise ContractError(message)

def bounded(value, input_value=False):
    require(type(value) is Q, "EXACT_FRACTION_REQUIRED")
    limit = MAX_INPUT_BITS if input_value else MAX_WORK_BITS
    require(abs(value.numerator).bit_length() <= limit and value.denominator.bit_length() <= limit,
            "RATIONAL_SIZE_BOUND")
    return value

def add(a, b):
    return bounded(a + b)

def mul(a, b):
    return bounded(a * b)

def total(values):
    result = Q()
    for value in values:
        result = add(result, value)
    return result

def dot(left, right):
    require(len(left) == len(right), "DOT_SHAPE")
    return total(mul(a, b) for a, b in zip(left, right))

def matvec(matrix, vector):
    return tuple(dot(row, vector) for row in matrix)

def inverse(matrix):
    n = len(matrix)
    require(1 <= n <= MAX_STATES and all(len(row) == n for row in matrix), "SQUARE_SHAPE")
    augmented = [[bounded(x) for x in row] + [Q(i == j) for j in range(n)]
                 for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if augmented[i][col]), None)
        require(pivot is not None, "SINGULAR_NOT_PROPER")
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        scale = augmented[col][col]
        augmented[col] = [bounded(value / scale) for value in augmented[col]]
        for i in range(n):
            if i == col:
                continue
            factor = augmented[i][col]
            augmented[i] = [add(x, -mul(factor, y))
                            for x, y in zip(augmented[i], augmented[col])]
    result = tuple(tuple(row[n:]) for row in augmented)
    for i in range(n):
        for j in range(n):
            expected = Q(i == j)
            require(dot(matrix[i], tuple(result[k][j] for k in range(n))) == expected,
                    "LEFT_INVERSE_RESIDUAL")
            require(dot(result[i], tuple(matrix[k][j] for k in range(n))) == expected,
                    "RIGHT_INVERSE_RESIDUAL")
    return result

def joint_kernel(edges, absorbing):
    """Each event is (kind, target_index, probability, net_reward_increment)."""
    require(type(edges) is tuple and 1 <= len(edges) <= MAX_STATES, "STATE_BOUND")
    require(type(absorbing) is int and 1 <= absorbing <= MAX_ABSORBING, "ABSORBING_BOUND")
    n, m = len(edges), absorbing
    P = [[Q() for _ in range(n)] for _ in range(n)]
    B = [[Q() for _ in range(m)] for _ in range(n)]
    K = [[Q() for _ in range(n)] for _ in range(n)]
    L = [[Q() for _ in range(m)] for _ in range(n)]
    c, d = [Q() for _ in range(n)], [Q() for _ in range(n)]
    for i, row in enumerate(edges):
        require(type(row) is tuple and 1 <= len(row) <= MAX_EDGES, "EDGE_BOUND")
        probabilities = []
        for event in row:
            require(type(event) is tuple and len(event) == 4, "EVENT_SHAPE")
            kind, target, probability, reward = event
            require(type(kind) is str and kind in ("T", "A"), "EVENT_KIND")
            require(type(target) is int and 0 <= target < (n if kind == "T" else m),
                    "EVENT_TARGET")
            bounded(probability, True)
            bounded(reward, True)
            require(probability > 0, "POSITIVE_EVENT_PROBABILITY")
            probabilities.append(probability)
            weighted_reward = mul(probability, reward)
            c[i] = add(c[i], weighted_reward)
            d[i] = add(d[i], mul(weighted_reward, reward))
            probabilities_matrix, cross_matrix = (P, K) if kind == "T" else (B, L)
            probabilities_matrix[i][target] = add(probabilities_matrix[i][target], probability)
            cross_matrix[i][target] = add(cross_matrix[i][target], weighted_reward)
        require(total(probabilities) == 1, "EXACT_ROW_PROBABILITY")
    return {"P": tuple(map(tuple, P)), "B": tuple(map(tuple, B)),
            "K": tuple(map(tuple, K)), "L": tuple(map(tuple, L)),
            "c": tuple(c), "d": tuple(d)}

def evaluate(edges, terminal, initial):
    require(type(edges) is tuple and 1 <= len(edges) <= MAX_STATES, "STATE_BOUND")
    require(type(terminal) is tuple and 1 <= len(terminal) <= MAX_ABSORBING,
            "ABSORBING_BOUND")
    require(type(initial) is tuple and len(initial) == len(edges), "INITIAL_SHAPE")
    for value in terminal + initial:
        bounded(value, True)
    require(all(value >= 0 for value in initial) and total(initial) == 1,
            "INITIAL_DISTRIBUTION")
    kernel = joint_kernel(edges, len(terminal))
    P, B, K, L, c, d = (kernel[key] for key in ("P", "B", "K", "L", "c", "d"))
    n = len(P)
    require(len(initial) == n, "INITIAL_SHAPE")
    matrix = tuple(tuple(Q(i == j) - P[i][j] for j in range(n)) for i in range(n))
    N = inverse(matrix)
    require(all(value >= 0 for row in N for value in row), "NONNEGATIVE_FUNDAMENTAL_MATRIX")
    Bg = matvec(B, terminal)
    first_rhs = tuple(add(x, y) for x, y in zip(c, Bg))
    v = matvec(N, first_rhs)
    Kv, Lg = matvec(K, v), matvec(L, terminal)
    Bg2 = matvec(B, tuple(mul(g, g) for g in terminal))
    second_rhs = tuple(total((d[i], mul(Q(2), Kv[i]), mul(Q(2), Lg[i]), Bg2[i]))
                       for i in range(n))
    u = matvec(N, second_rhs)
    # These checks use the original Bellman equations, without the computed inverse.
    for i in range(n):
        require(v[i] == total((c[i], dot(P[i], v), Bg[i])), "FIRST_MOMENT_RESIDUAL")
        require(u[i] == total((d[i], mul(Q(2), dot(K[i], v)), dot(P[i], u),
                               mul(Q(2), dot(L[i], terminal)), Bg2[i])),
                "SECOND_MOMENT_RESIDUAL")
        require(u[i] >= mul(v[i], v[i]), "STATE_VARIANCE_NONNEGATIVE")
    mean, second = dot(initial, v), dot(initial, u)
    variance = add(second, -mul(mean, mean))
    require(variance >= 0, "INITIAL_VARIANCE_NONNEGATIVE")
    return {"mean": mean, "second": second, "variance": variance,
            "state_means": v, "state_seconds": u, "fundamental": N, "kernel": kernel,
            "first_and_second_moment_residuals_zero": True}

def sqrt_bounds(value, decimal_places=24):
    bounded(value)
    require(value >= 0 and type(decimal_places) is int and 1 <= decimal_places <= 64,
            "SQRT_DOMAIN")
    scale = 10 ** decimal_places
    lower_integer = isqrt(value.numerator * scale * scale // value.denominator)
    lower = Q(lower_integer, scale)
    upper = lower if lower * lower == value else Q(lower_integer + 1, scale)
    require(lower * lower <= value <= upper * upper, "SQRT_OUTWARD_BOUND")
    return lower, upper

def ndu_bounds(mean, second, beta=Q(1), delta=Q(1)):
    for value in (mean, second, beta, delta):
        bounded(value)
    require(beta >= 0 and delta > 0, "NDU_DOMAIN")
    variance = add(second, -mul(mean, mean))
    require(variance >= 0, "NDU_VARIANCE")
    lower, upper = sqrt_bounds(add(Q(1), bounded(variance / delta)))
    scale = mul(beta, delta)
    centre = add(mean, scale)
    return add(centre, -mul(scale, upper)), add(centre, -mul(scale, lower))
