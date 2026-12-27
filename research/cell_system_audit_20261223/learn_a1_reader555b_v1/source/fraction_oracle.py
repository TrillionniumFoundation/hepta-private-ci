"""Second oracle: exact Fraction arithmetic and Python's rational round().
Does not import integer oracle, native emitter, wire or production Reader."""
from fractions import Fraction as F
Q = 16777216

def analyze(case):
    x = [[F(value, Q) for value in row] for row in case["x"]]
    q = [round(sum((F(a) * b for a, b in zip(case["query"], row, strict=True)), F(0)))
         for row in x]
    k = [round(sum((F(a) * b for a, b in zip(case["key"], row, strict=True)), F(0)))
         for row in x]
    weights = [
        [(Q + max(-Q, min(Q, round(F(q[i] * k[j], Q)))))
          // (1 + (8 * (i - j)) // 5) for j in range(i + 1)]
        for i in range(16)
    ]
    exact_mu = [
        [sum((F(weights[i][j], sum(weights[i])) * x[j][c]
              for j in range(i + 1)), F(0)) for c in range(12)]
        for i in range(16)
    ]
    exact_phi = [sum((row[c] for row in exact_mu), F(0)) / 32 for c in range(12)]
    exact_phi += [sum((row[c] for row in x), F(0)) / 32 for c in range(12)]
    exact_phi.append(F(1))
    integer_mu = [[round(value * Q) for value in row] for row in exact_mu]
    phi = [round(F(sum(row[c] for row in integer_mu), 32)) for c in range(12)]
    phi += [round(sum((row[c] for row in x), F(0)) * Q / 32) for c in range(12)]
    phi.append(Q)
    theta = case["theta"]
    v = [round(sum((F(a) * b for a, b in zip(theta[:12], row, strict=True)), F(0)))
         for row in x]
    local = [round(sum((F(a) * b for a, b in zip(theta[12:24], row, strict=True)), F(0)))
             for row in x]
    relation = [round(sum((F(weights[i][j] * v[j], sum(weights[i]))
                           for j in range(i + 1)), F(0))) for i in range(16)]
    # int(Fraction) truncates toward zero. It is deliberately not round().
    mixed = [int(F(relation[i] + local[i], 2)) + theta[24] for i in range(16)]
    score = round(F(sum(mixed), 16))
    surrogate = sum((F(a, Q) * b for a, b in zip(theta, exact_phi, strict=True)), F(0))
    errors_lsb = [F(a) - Q * b for a, b in zip(phi, exact_phi, strict=True)]
    for i, error in enumerate(errors_lsb):
        cap = F(3, 4) if i < 12 else F(1, 2) if i < 24 else F(0)
        if abs(error) > cap:
            raise ArithmeticError("eligibility coordinate bound")
    squared_lsb = sum((e * e for e in errors_lsb), F(0))
    if squared_lsb > F(39, 4):
        raise ArithmeticError("eligibility norm bound")
    if not 0 <= surrogate <= 1 or not 0 <= score <= Q:
        raise ArithmeticError("closed output domain")
    if abs(F(score, Q) - surrogate) > F(7, 4 * Q):
        raise ArithmeticError("Reader quantization bound")
    return {
        "phi": phi, "query_rows": q, "key_rows": k,
        "weights": [item for row in weights for item in row], "score": score,
        "exact_phi": exact_phi, "surrogate": surrogate,
        "eligibility_error_squared_lsb": squared_lsb,
        "forward_error": F(score, Q) - surrogate,
    }

def update(theta, parent, records):
    result, gradient = [], []
    for j in range(25):
        terms = [round(F((r["score"] - r["label"]) * r["phi"][j], Q)) for r in records]
        g = round(F(sum(terms), 16)) + round(F(theta[j] - parent[j], 1024))
        unconstrained = F(theta[j]) - F(g, 2)
        nearest_grid = round(unconstrained)
        endpoints = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        result.append(max(endpoints[0], min(endpoints[1], nearest_grid)))
        gradient.append(g)
    return {"theta": result, "gradient": gradient}

def rational_json(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {key: rational_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rational_json(item) for item in value]
    return value
