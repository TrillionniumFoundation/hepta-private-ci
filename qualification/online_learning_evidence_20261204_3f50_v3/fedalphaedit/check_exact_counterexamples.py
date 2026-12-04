"""Exact rational illustrations for the source audit, not an LLM reproduction.

No third-party imports, tensors, model, dataset, network, gradient or benchmark.
The two-layer example uses scalar linear layers and the inspected residual
allocation rule. General identities are proved separately in REVIEW.zh-CN.md.
"""
from fractions import Fraction as F
import json


def merge(ds, covs, beta):
    return sum(d * (c + beta) for d, c in zip(ds, covs)) / (sum(covs) + beta)


def two_layer(records):
    a = b = F(1)
    trace = []
    for layer in [0, 1]:
        keys = [x if layer == 0 else a * x for x, y in records]
        residuals = [(y - b * a * x) / (2 - layer) for x, y in records]
        covariance = sum(k * k for k in keys)
        delta = sum(r * k for r, k in zip(residuals, keys)) / (covariance + 1)
        trace.append((delta, covariance, keys, residuals))
        if layer == 0:
            a += delta
        else:
            b += delta
    return trace


def main():
    beta = F(10)
    delta = F(1, 11)
    correct = merge([delta, delta], [F(1), F(1)], beta)
    wrong = sum(d * (1 + beta) for d in [delta, delta]) / (2 + 2 * beta)
    assert correct == F(1, 6) and wrong == F(1, 11)

    # A one-client round trip holds even for an unrelated arbitrary update.
    arbitrary = F(37, 5)
    assert merge([arbitrary], [F(3)], F(10)) == arbitrary

    # Same coordinate system, different client base weights: residuals differ.
    mixed_base = merge([F(1, 2), F(0)], [F(1), F(1)], F(1))
    same_base_pooled = F(2, 3)
    assert mixed_base == F(1, 3) and mixed_base != same_base_pooled

    records = [(F(1), F(1)), (F(2), F(1))]
    central = two_layer(records)
    clients = [two_layer([record]) for record in records]
    merged = [merge([c[l][0] for c in clients], [c[l][1] for c in clients], F(1)) for l in [0, 1]]
    assert merged[0] == central[0][0] == F(-1, 6)
    assert clients[0][1][2] == [F(1)]
    assert clients[1][1][2] == [F(8, 5)]
    assert central[1][2] == [F(5, 6), F(5, 3)]
    assert merged[1] == F(-4, 19)
    assert central[1][0] == F(-35, 161)
    assert merged[1] - central[1][0] == F(21, 3059)

    result = {
        "schema": "fedalphaedit-exact-rational-source-illustrations-v1",
        "status": "ALL_FOUR_EXACT_ILLUSTRATIONS_VERIFIED",
        "claims": {
            "beta_once": {"beta": str(beta), "pooled": str(correct), "wrong_per_client_denominator": str(wrong)},
            "one_client_test_is_roundtrip": {"arbitrary_update": str(arbitrary)},
            "mixed_base_counterexample": {"merge": str(mixed_base), "common_base_global": str(same_base_pooled)},
            "two_layer_keys_drift": {"first_layer_both": str(merged[0]), "second_layer_merge": str(merged[1]), "second_layer_global": str(central[1][0]), "difference": str(merged[1] - central[1][0])},
        },
        "llm_or_original_tests_executed": False,
        "model_dataset_or_tensor_library_loaded": False,
        "speed_quality_or_actual_fedalphaedit_numbers_measured": False,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
