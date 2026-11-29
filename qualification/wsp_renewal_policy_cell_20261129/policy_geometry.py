"""Real-head policy-cell geometry; numerical roots are not interval certificates."""
import math
import numpy as np

CONVEX_Q_BOUND = 11 * math.sqrt(3) / 4


def count(work, key):
    if work is not None:
        work[key] = work.get(key, 0) + 1


def q_terminal_boundary(q, z, sign, work=None):
    """Closest equality point in a provably strictly convex scalar regime."""
    count(work, "scalar_boundary_calls")
    upper = abs(sign * math.tanh(z / 2) - q)
    if abs(q) >= CONVEX_Q_BOUND or abs(z) + upper >= 650:
        count(work, "scalar_boundary_unknown")
        return None
    if upper == 0:
        return q, z, 0.0, 0.0

    def derivative(t):
        u = math.tanh(t / 2)
        return 2 * (t - z) + (u - sign * q) * (1 - u * u)

    lo, hi = z - upper, z + upper
    if derivative(lo) > 1e-12 or derivative(hi) < -1e-12:
        raise ArithmeticError("convex root bracket")
    for _ in range(64):
        count(work, "scalar_bisection_iterations")
        mid = (lo + hi) / 2
        if derivative(mid) > 0:
            hi = mid
        else:
            lo = mid
    t = (lo + hi) / 2
    target = sign * math.tanh(t / 2)
    distance = math.hypot(target - q, t - z)
    residual = abs(derivative(t))
    if distance > upper + 1e-12 or residual > 1e-10:
        raise ArithmeticError("convex scalar root residual")
    return target, t, distance, residual


def pair_boundary(logits, action, competitor, work=None):
    """Distance in four-output coordinates to the closed pairwise equality."""
    count(work, "pair_queries")
    y = np.asarray(logits, dtype=np.float64)
    point = y.copy()
    a, b = int(action), int(competitor)
    qa, qb = a in (1, 2, 3), b in (1, 2, 3)
    residual = 0.0
    if qa and qb:
        point[a - 1] = point[b - 1] = (y[a - 1] + y[b - 1]) / 2
        kind = "Q-Q"
    elif (qa and b == 0) or (qb and a == 0):
        point[(a if qa else b) - 1] = 0
        kind = "Q-STOP"
    elif not qa and not qb:
        point[3] = 0
        kind = "terminal-sign"
    else:
        q_action, terminal = (a, b) if qa else (b, a)
        sign = 1 if terminal == 5 else -1
        answer = q_terminal_boundary(float(y[q_action - 1]), float(y[3]), sign, work)
        if answer is None:
            count(work, "pair_unknown")
            return None
        point[q_action - 1], point[3], _, residual = answer
        kind = "Q-Belief"
    count(work, "pair_resolved")
    return dict(distance=float(np.linalg.norm(point - y)), point=point,
                kind=kind, root_residual=residual,
                competitor_wins_pair_tie=b < a)


def promoting_delta(logits, scores, mask, target, hidden, work=None):
    """One selected row, minimum norm for its prescribed local preactivation."""
    count(work, "promotion_attempts")
    y = np.asarray(logits, dtype=np.float64)
    h = np.asarray(hidden, dtype=np.float64)
    if target in (1, 2, 3):
        rivals = [float(scores[a]) for a in range(6) if mask[a] and a != target]
        ceiling = max(rivals)
        value = ceiling + 1e-8 * (1 + abs(ceiling))
        row, family = target - 1, "Q"
    elif target in (4, 5):
        ceiling = max([0.0] + [float(scores[a]) for a in (1, 2, 3) if mask[a]])
        required = ceiling + 1e-8 * (1 + abs(ceiling))
        if required >= 1:
            count(work, "promotion_unattainable_terminal")
            return None
        value = (1 if target == 5 else -1) * 2 * math.atanh(required)
        row, family = 3, "B"
    else:
        return None
    count(work, "rank_one_row_constructions")
    delta = np.zeros((4, 49))
    delta[row] = (value - y[row]) * h / float(h @ h)
    return delta, family, row


def numerical_checks(work=None):
    """Run only inside a new admitted attempt; not executed at draft publication."""
    q, z, sign = 0.4, 0.2, 1
    _, t, distance, residual = q_terminal_boundary(q, z, sign, work)
    def objective(x):
        return (math.tanh(x / 2) - q) ** 2 + (x - z) ** 2
    step = 1e-5
    finite_difference = (objective(t + step) - objective(t - step)) / (2 * step)
    if abs(finite_difference) > 1e-8 or distance > abs(math.tanh(z / 2) - q):
        raise ArithmeticError("independent scalar finite difference")
    pair = pair_boundary(np.array([0.4, 0.1, 0.2, 0.3]), 1, 2, work)
    if abs(pair["distance"] - 0.3 / math.sqrt(2)) > 1e-14:
        raise ArithmeticError("linear distance control")
    return dict(scalar_derivative_finite_difference=finite_difference,
                scalar_root_residual=residual, linear_pair_control=True)
