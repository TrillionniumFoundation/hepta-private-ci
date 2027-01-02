"""Synthetic exact-rational Cell statistics qualification; no model/owner calls."""
from fractions import Fraction as F
import argparse
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import sys
import time


def transpose(a):
    return [list(column) for column in zip(*a, strict=True)]


def multiply(a, b):
    assert a and b and len(a[0]) == len(b)
    return [[sum((x * y for x, y in zip(row, column, strict=True)), F(0))
             for column in transpose(b)] for row in a]


def add(a, b):
    return [[x + y for x, y in zip(r, s, strict=True)]
            for r, s in zip(a, b, strict=True)]


def scale(a, c):
    return [[c * x for x in row] for row in a]


def zeros(n, m):
    return [[F(0) for _ in range(m)] for _ in range(n)]


def identity(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def inverse(a):
    n = len(a)
    assert all(len(row) == n for row in a)
    rows = [list(row) + unit for row, unit in zip(a, identity(n), strict=True)]
    for col in range(n):
        pivot = next((r for r in range(col, n) if rows[r][col]), None)
        if pivot is None:
            raise ValueError("singular matrix")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        coefficient = rows[col][col]
        rows[col] = [value / coefficient for value in rows[col]]
        for r in range(n):
            if r != col:
                coefficient = rows[r][col]
                rows[r] = [x - coefficient * y
                           for x, y in zip(rows[r], rows[col], strict=True)]
    return [row[n:] for row in rows]


def batch_statistics(examples, d, m):
    """Scalar-loop oracle over canonical examples, independent of transport."""
    g, h = zeros(d, d), zeros(d, m)
    for z, y in examples:
        for i in range(d):
            for j in range(d):
                g[i][j] += z[i] * z[j]
            for j in range(m):
                h[i][j] += z[i] * y[j]
    return g, h


def local_statistics(examples, coordinate):
    k = multiply([z for z, _ in examples], transpose(coordinate))
    v = [y for _, y in examples]
    return multiply(transpose(k), k), multiply(transpose(k), v)


def transport(g, h, coordinate):
    backwards = inverse(coordinate)
    return (multiply(multiply(backwards, g), transpose(backwards)),
            multiply(backwards, h))


def fit(g, h, prior, regularization):
    s = add(g, scale(identity(len(g)), regularization))
    t = add(h, scale(prior, regularization))
    return multiply(inverse(s), t)


def rational(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: rational(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [rational(item) for item in value]
    return value


def coordinate_matrix(d, rng):
    a = identity(d)
    for _ in range(2 * d + 1):
        i = rng.randrange(d)
        if d == 1:
            a[0][0] *= -1
        else:
            j = (i + 1 + rng.randrange(d - 1)) % d
            coefficient = rng.choice((-1, 1))
            a[i] = [x + coefficient * y
                    for x, y in zip(a[i], a[j], strict=True)]
    return a


def trial(seed):
    rng = random.Random(seed)
    d, m, clients = 1 + seed % 6, 2, 2 + seed % 3
    prior = [[F(rng.randrange(-2, 3), 4) for _ in range(m)] for _ in range(d)]
    regularization = F(1 + seed % 7, 3)
    theta = [[F(rng.randrange(-3, 4)) for _ in range(m)] for _ in range(d)]
    sources = []
    for client in range(clients):
        rows = []
        for _ in range(8 + client):
            z = [F(rng.randrange(-3, 4)) for _ in range(d)]
            y = [sum((z[i] * theta[i][j] for i in range(d)), F(0))
                 + F(rng.randrange(-1, 2), 2) for j in range(m)]
            rows.append((z, y))
        coordinate = coordinate_matrix(d, rng)
        local_g, local_h = local_statistics(rows, coordinate)
        g, h = transport(local_g, local_h, coordinate)
        assert (g, h) == batch_statistics(rows, d, m)
        sources.append({"id": client, "rows": rows, "coordinate": coordinate,
                        "local_g": local_g, "local_h": local_h, "g": g, "h": h})
    all_rows = [row for source in sources for row in source["rows"]]
    expected_g, expected_h = batch_statistics(all_rows, d, m)
    expected_w = fit(expected_g, expected_h, prior, regularization)
    orders = 0
    for order in itertools.permutations(range(clients)):
        g, h = zeros(d, d), zeros(d, m)
        for index in order:
            g, h = add(g, sources[index]["g"]), add(h, sources[index]["h"])
        assert (g, h) == (expected_g, expected_h)
        assert fit(g, h, prior, regularization) == expected_w
        orders += 1
    withdrawn = 0
    for removed in sources:
        g = add(expected_g, scale(removed["g"], -1))
        h = add(expected_h, scale(removed["h"], -1))
        kept_rows = [row for s in sources if s["id"] != removed["id"] for row in s["rows"]]
        expected = batch_statistics(kept_rows, d, m)
        assert (g, h) == expected
        assert fit(g, h, prior, regularization) == fit(*expected, prior, regularization)
        withdrawn += 1
    max_bits = max(max(x.numerator.bit_length(), x.denominator.bit_length())
                   for row in expected_w for x in row)
    return {"seed": seed, "dimension": d, "outputs": m, "clients": clients,
            "examples": len(all_rows), "orders": orders, "withdrawals": withdrawn,
            "exact_weight_max_bits": max_bits, "sources": sources, "prior": prior,
            "regularization": regularization, "g": expected_g, "h": expected_h,
            "weights": expected_w}


def counterexamples():
    a = [([F(1), F(x)], [F(1)]) for x in (-3, 0, 0, 3)]
    b = [([F(1), F(x)], [F(1)]) for x in (-2, -2, 1, 3)]
    old_a, old_b = batch_statistics(a, 2, 1), batch_statistics(b, 2, 1)
    assert old_a == old_b
    new_a = [([z[0], z[1] ** 2], y) for z, y in a]
    new_b = [([z[0], z[1] ** 2], y) for z, y in b]
    stats_a, stats_b = batch_statistics(new_a, 2, 1), batch_statistics(new_b, 2, 1)
    wa, wb = fit(*stats_a, zeros(2, 1), F(1)), fit(*stats_b, zeros(2, 1), F(1))
    assert wa == [[F(328, 491)], [F(18, 491)]]
    assert wb == [[F(136, 251)], [F(18, 251)]] and wa != wb
    left = [([F(1)], [F(1)])]
    right = [([F(2)], [F(0)])]
    left_statistics = batch_statistics(left, 1, 1)
    right_statistics = batch_statistics(right, 1, 1)
    combined_statistics = batch_statistics(left + right, 1, 1)
    prior = zeros(1, 1)
    combined = fit(*combined_statistics, prior, F(1))[0][0]
    mean = (fit(*left_statistics, prior, F(1))[0][0]
            + fit(*right_statistics, prior, F(1))[0][0]) / 2
    duplicate_prior = fit(*combined_statistics, prior, F(2))[0][0]
    assert (combined, mean, duplicate_prior) == (F(1, 6), F(1, 4), F(1, 7))
    objective = lambda w: (w - 1) ** 2 + (2 * w) ** 2 + w ** 2
    assert (objective(combined), objective(mean), objective(duplicate_prior)) == (F(5, 6), F(7, 8), F(41, 49))
    duplicated_statistics = (add(combined_statistics[0], left_statistics[0]),
                             add(combined_statistics[1], left_statistics[1]))
    assert duplicated_statistics == batch_statistics(left + right + left, 1, 1)
    duplicate_contribution = fit(*duplicated_statistics, prior, F(1))[0][0]
    assert duplicate_contribution == F(2, 7) and duplicate_contribution != combined
    singular_rejected = False
    try:
        fit([[F(1), F(1)], [F(1), F(1)]], [[F(1)], [F(1)]], zeros(2, 1), F(0))
    except ValueError:
        singular_rejected = True
    assert singular_rejected
    return {"nonlinear_old_statistics": old_a, "nonlinear_new_statistics_a": stats_a,
            "nonlinear_new_statistics_b": stats_b, "nonlinear_new_weights_a": wa,
            "nonlinear_new_weights_b": wb, "canonical_weight": combined,
            "scalar_statistics": {"left": left_statistics, "right": right_statistics,
                                  "combined": combined_statistics,
                                  "duplicated": duplicated_statistics},
            "naive_local_weight_average": mean, "duplicated_prior_weight": duplicate_prior,
            "duplicated_contribution_weight": duplicate_contribution,
            "objective_canonical": objective(combined), "objective_average": objective(mean),
            "objective_duplicated_prior": objective(duplicate_prior),
            "singular_zero_prior_rejected": singular_rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    trials = [trial(seed) for seed in range(64)]
    negative = counterexamples()
    complete = {"trials": trials, "counterexamples": negative}
    raw = json.dumps(rational(complete), sort_keys=True, separators=(",", ":")).encode()
    archive = gzip.compress(raw, compresslevel=9, mtime=0)
    (args.output / "exact_trials.json.gz").write_bytes(archive)
    assert gzip.decompress((args.output / "exact_trials.json.gz").read_bytes()) == raw
    report = {"schema": "hepta.coordinate-statistics-reference.v1", "passed": True,
              "scope": "synthetic exact-rational algebra; no production owner/model calls",
              "seeds": 64, "source_transports": sum(t["clients"] for t in trials),
              "permutation_checks": sum(t["orders"] for t in trials),
              "withdrawal_checks": sum(t["withdrawals"] for t in trials),
              "examples": sum(t["examples"] for t in trials),
              "dimensions": sorted(set(t["dimension"] for t in trials)),
              "max_weight_integer_bits": max(t["exact_weight_max_bits"] for t in trials),
              "counterexamples": negative, "python": sys.version, "platform": platform.platform(),
              "elapsed_seconds": time.perf_counter() - start,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "archive_bytes": len(archive), "archive_sha256": hashlib.sha256(archive).hexdigest(),
              "uncompressed_bytes": len(raw), "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
              "bp_steps": 0, "external_model_calls": 0, "production_adoptions": 0}
    (args.output / "RESULT.json").write_text(json.dumps(rational(report), indent=2) + "\n")
    print(json.dumps(rational(report), sort_keys=True))


if __name__ == "__main__":
    main()
