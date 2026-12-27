#!/usr/bin/env python3
"""Independent exact-rational row oracle for the bounded research example."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

Q = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest_json(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def solve(matrix, rhs):
    """Gaussian elimination over rationals, independent of native Cholesky."""
    n = len(rhs)
    augmented = [list(map(Fraction, row)) + [Fraction(b)] for row, b in zip(matrix, rhs)]
    for col in range(n):
        pivot = next(row for row in range(col, n) if augmented[row][col])
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        scale = augmented[col][col]
        augmented[col] = [value / scale for value in augmented[col]]
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            augmented[row] = [a - factor * b for a, b in zip(augmented[row], augmented[col])]
    return [row[-1] for row in augmented]


def nearest_word(value):
    magnitude = (2 * abs(value.numerator) + value.denominator) // (2 * value.denominator)
    return magnitude if value >= 0 else -magnitude


def verify(request, plan):
    require(plan["profile"] == "hepta.head-psd-sum.row-oracle-result.research.v1", "wrong result profile")
    contract, prior = request["contract"], request["prior"]
    rows = request["central_rows"]
    width, actions = contract["feature_width"] + 1, len(contract["action_ids"])
    ids = sorted(row["sample_id"] for row in rows)
    require(len(ids) == len(set(ids)) and ids == plan["sample_ids"], "sample coverage differs")
    require(len(ids) == plan["sample_count"], "sample count differs")
    gram = [[0] * width for _ in range(width)]
    rhs = [[0] * width for _ in range(actions)]
    for row in rows:
        z = row["features_q24"] + [Q]
        require(len(z) == width and len(row["targets_q24"]) == actions, "row shape differs")
        for i in range(width):
            for j in range(width):
                gram[i][j] += z[i] * z[j]
            for action in range(actions):
                rhs[action][i] += z[i] * row["targets_q24"][action]
    require([x for row in gram for x in row] == list(map(int, plan["gram_q48_decimal"])), "Gram differs")
    require([x for row in rhs for x in row] == list(map(int, plan["rhs_q48_decimal"])), "RHS differs")
    d = len(rows) * request["config"]["regularization_q24"] * Q
    require(d > 0, "positive regularization required")
    hessian = [[gram[i][j] + (d if i == j else 0) for j in range(width)] for i in range(width)]
    candidate = plan["candidate"]
    optimum, errors = [], []
    for action in range(actions):
        start = action * (width - 1)
        p0 = prior["weights_q24"][start:start + width - 1] + [prior["bias_q24"][action]]
        p = candidate["weights_q24"][start:start + width - 1] + [candidate["bias_q24"][action]]
        exact = solve(hessian, [Q * b + d * old for b, old in zip(rhs[action], p0)])
        require(p == [nearest_word(value) for value in exact], "candidate differs from nearest exact rational optimum")
        error = sum((word - value) ** 2 for word, value in zip(p, exact))
        require(error <= int(plan["per_action_error_upper_q24_decimal"]) ** 2, "reported exact error bound violated")
        optimum.append([str(value) for value in exact])
        errors.append(str(error))
    offset = actions * (width - 1)
    require(candidate["weights_q24"][offset:] == prior["weights_q24"][offset:], "non-action weights changed")
    require(candidate["bias_q24"][actions:] == prior["bias_q24"][actions:], "non-action bias changed")
    require(candidate["generation"] == contract["generation"], "generation changed")
    require(plan["source_head_digest"] == prior["head_digest"], "base head changed")
    require(plan["head_installed"] is False and plan["action_execution_allowed"] is False, "unexpected authority")
    provenance = request["provenance"]
    require(provenance["common_sha256"] == digest_json({key: request[key] for key in ["contract", "prior", "config"]}), "common fixture hash differs")
    require(provenance["packet_sha256"] == [digest_json(shard) for shard in request["shards"]], "packet fixture hashes differ")
    require(provenance["canonical_candidate_sha256"] == digest_json(candidate), "fixture candidate hash differs")
    return {
        "profile": "hepta.head-psd-sum.fraction-oracle.research.v1",
        "method": "Python Fraction Gaussian elimination on independent central rows",
        "sample_coverage_equal": True,
        "moments_equal": True,
        "nearest_q24_words_equal": True,
        "exact_error_bound_verified": True,
        "optimum_parameter_words_rational": optimum,
        "per_action_l2_error_squared_parameter_words": errors,
        "local_fixture_content_hashes_verified": True,
        "independent_operator_authentication": False,
        "native_plan": plan,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    request_bytes = args.request.read_bytes()
    plan = json.loads(args.plan.read_bytes())
    require(plan["request_sha256"] == hashlib.sha256(request_bytes).hexdigest(), "request byte hash differs")
    result = verify(json.loads(request_bytes), plan)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
