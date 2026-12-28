"""Independent literal signed-integer oracle. No generator/wire/native imports."""
Q = 16777216

def nearest(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive denominator required")
    floor_value, remainder = divmod(numerator, denominator)
    if 2 * remainder < denominator:
        return floor_value
    if 2 * remainder > denominator:
        return floor_value + 1
    return floor_value + (floor_value & 1)

def toward_zero(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive denominator required")
    return numerator // denominator if numerator >= 0 else -((-numerator) // denominator)

def clip(value, lower, upper):
    return min(upper, max(lower, value))

def forward_and_eligibility(case):
    rows = case["x"]
    if len(rows) != 16 or any(len(row) != 12 for row in rows):
        raise ValueError("fixed profile")
    theta = case["theta"]
    def dot(coefficients, row):
        total = sum(a * b for a, b in zip(coefficients, row, strict=True))
        return clip(nearest(total, Q), -8 * Q, 8 * Q)
    queries = [dot(case["query"], row) for row in rows]
    keys = [dot(case["key"], row) for row in rows]
    values = [dot(theta[:12], row) for row in rows]
    locals_ = [dot(theta[12:24], row) for row in rows]
    weights, mu, relation, mixed = [], [], [], []
    for i in range(16):
        row_weights = []
        for k in range(i + 1):
            similarity = clip(nearest(queries[i] * keys[k], Q), -Q, Q)
            distance = 1 + min(abs(i * 160000 - k * 160000) // 100000, 1000000)
            row_weights.append((Q + similarity) // distance)
        denominator = sum(row_weights)
        if denominator <= 0:
            raise ValueError("zero denominator outside declared domain")
        weights.extend(row_weights)
        mu.append([nearest(sum(row_weights[k] * rows[k][j] for k in range(i + 1)),
                           denominator) for j in range(12)])
        rel = clip(nearest(sum(row_weights[k] * values[k] for k in range(i + 1)),
                           denominator), -8 * Q, 8 * Q)
        relation.append(rel)
        mixed.append(clip(toward_zero(rel + locals_[i], 2) + theta[24], -8 * Q, 8 * Q))
    phi = [nearest(sum(row[j] for row in mu), 32) for j in range(12)]
    phi += [nearest(sum(row[j] for row in rows), 32) for j in range(12)]
    phi.append(Q)
    return {
        "phi": phi, "query_rows": queries, "key_rows": keys, "weights": weights,
        "score": clip(nearest(sum(mixed), 16), -8 * Q, 8 * Q),
        "value_rows": values, "local_rows": locals_,
        "relation_rows": relation, "mixed_rows": mixed, "mu": mu,
    }

def update(theta, parent, records):
    if len(theta) != 25 or len(parent) != 25 or len(records) != 16:
        raise ValueError("fixed update profile")
    gradients, proposed, example_products, regularizers = [], [], [], []
    for j in range(25):
        products = [nearest((r["score"] - r["label"]) * r["phi"][j], Q) for r in records]
        regularizer = nearest(theta[j] - parent[j], 1024)
        gradient = nearest(sum(products), 16) + regularizer
        low, high = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        proposed.append(clip(nearest(2 * theta[j] - gradient, 2), low, high))
        gradients.append(gradient)
        example_products.append(products)
        regularizers.append(regularizer)
    return {"theta": proposed, "gradient": gradients,
            "products": example_products, "regularizers": regularizers}
