"""Small exact host operations; no substitute model predictions or native calls."""
from fractions import Fraction as F
import math

Q = 1 << 24
LIMIT = Q // 48

def require(ok, message):
    if not ok:
        raise ValueError(message)

def bounded_int(x, low, high, message):
    require(type(x) is int and low <= x <= high, message)
    return x

def theta_values(theta):
    require(type(theta) in (tuple, list) and len(theta) == 25, "25 parameters")
    for j, value in enumerate(theta):
        low, high = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        bounded_int(value, low, high, "parameter box")
    return tuple(theta)

def rne(value):
    require(type(value) is F, "exact rational")
    q, r = divmod(value.numerator, value.denominator)
    twice = 2 * r
    return q if twice < value.denominator else q + 1 if twice > value.denominator else q + (q & 1)

def project(values):
    require(type(values) in (tuple, list) and len(values) == 25, "25 unquantized parameters")
    out = []
    for j, value in enumerate(values):
        require(type(value) is F, "rational projection input")
        low, high = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        out.append(min(high, max(low, rne(value * Q))))
    return out

def project_float64(values):
    require(type(values) in (tuple, list) and len(values) == 25, "25 float parameters")
    require(all(type(x) is float and math.isfinite(x) for x in values), "finite Python float64")
    return project([F(*value.as_integer_ratio()) for value in values])

def checked_geometry(x, weights):
    require(type(x) is list and len(x) == 16 and all(type(r) is list and len(r) == 12 for r in x),
            "fixed 16 by 12 input")
    for row in x:
        for value in row:
            bounded_int(value, -LIMIT, LIMIT, "input coordinate")
        require(sum(map(abs, row)) <= Q // 4, "row L1")
    require(type(weights) is list and len(weights) == 136, "136 retained causal weights")
    for weight in weights:
        bounded_int(weight, 629145, 17 * Q // 16, "weight closed-domain bound")
    rows, offset = [], 0
    for size in range(1, 17):
        rows.append(weights[offset:offset + size])
        offset += size
    return rows

def exact_phi_from_retained_weights(x, weights):
    """Caller binds W to actual X/Q/K and the retained eligibility return."""
    rows = checked_geometry(x, weights)
    mixed = [
        [sum((F(w * x[k][j], Q * sum(row)) for k, w in enumerate(row)), F())
         for j in range(12)]
        for row in rows
    ]
    result = [sum((row[j] for row in mixed), F()) / 32 for j in range(12)]
    result += [F(sum(row[j] for row in x), 32 * Q) for j in range(12)]
    result.append(F(1))
    return result

def last_row_credit_from_retained_weights(x, weights):
    """Two successive RNE stages, as preregistered; not full-window eligibility."""
    last = checked_geometry(x, weights)[-1]
    mu = [rne(F(sum(last[k] * x[k][j] for k in range(16)), sum(last))) for j in range(12)]
    result = [rne(F(value, 2)) for value in mu]
    result += [rne(F(value, 2)) for value in x[-1]]
    result.append(Q)
    require(all(abs(value) <= 174762 for value in result[:24]), "last-row credit bounds")
    return result

def shifted_credit(records):
    require(type(records) is list and len(records) == 16, "batch16")
    for row in records:
        require(type(row) is dict and set(row) == {"id", "score_q24", "target", "phi_q24"},
                "credit source schema")
        require(type(row["id"]) is str and 1 <= len(row["id"]) <= 128, "source ID")
        bounded_int(row["score_q24"], 0, Q, "actual residual score")
        bounded_int(row["target"], 0, 1, "binary target")
        phi = row["phi_q24"]
        require(type(phi) is list and len(phi) == 25, "eligibility shape")
        require(all(type(x) is int and abs(x) <= 174762 for x in phi[:24]) and phi[24] == Q,
                "eligibility closed domain")
    require(len({r["id"] for r in records}) == 16, "unique batch sources")
    return [
        {"residual_source_id": row["id"], "credit_source_id": records[(i + 1) % 16]["id"],
         "score_q24": row["score_q24"], "target": row["target"],
         "phi_q24": records[(i + 1) % 16]["phi_q24"][:24] + [Q]}
        for i, row in enumerate(records)
    ]

def half_squared_objective(scores, targets, theta, parent):
    require(type(scores) is list and type(targets) is list and len(scores) == len(targets) == 16,
            "same batch16")
    for score in scores:
        bounded_int(score, 0, Q, "actual Reader output")
    for target in targets:
        bounded_int(target, 0, 1, "binary target")
    theta_values(theta)
    theta_values(parent)
    fit = F(sum((score - target * Q) ** 2 for score, target in zip(scores, targets)), 32 * Q * Q)
    penalty = F(sum((a - b) ** 2 for a, b in zip(theta, parent)), 2048 * Q * Q)
    return fit + penalty

def checked_direction(direction):
    require(type(direction) is list and len(direction) == 25, "25 Rademacher entries")
    require(all(type(x) is int and x in (-1, 1) for x in direction), "Rademacher signs")
    return direction

def two_sided_points(theta, direction):
    theta_values(theta)
    checked_direction(direction)
    plus = project([F(t, Q) + F(z, 128) for t, z in zip(theta, direction)])
    minus = project([F(t, Q) - F(z, 128) for t, z in zip(theta, direction)])
    return plus, minus

def two_sided_update(theta, direction, actual_plus_loss, actual_minus_loss):
    theta_values(theta)
    checked_direction(direction)
    require(type(actual_plus_loss) is F and type(actual_minus_loss) is F, "actual exact objectives")
    require(actual_plus_loss >= 0 and actual_minus_loss >= 0, "nonnegative objectives")
    difference = actual_plus_loss - actual_minus_loss
    # eta=1/8, 1/(2c)=64, so theta - eta*g = theta - 8*difference*z.
    return project([F(t, Q) - 8 * difference * z for t, z in zip(theta, direction)])
