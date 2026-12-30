"""Freeze small controls and an exact handoff without clipping native refusals."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

Q = 1 << 24


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def profile(name, weights, bias, queries, provenance):
    coefficients = [value for row in weights for value in row] + bias
    result = {"profile": "hepta.native.block-argmax.v1", "generation": 1,
              "snapshot_sha256": sha(b"".join(struct.pack(">q", x) for x in coefficients)),
              "action_ids": [f"class-{x}" for x in range(len(weights))],
              "weights_q24": weights, "bias_q24": bias,
              "provenance": provenance, "cases": []}
    for field, meaning in {
            "encoder_digest": f"r17-recorded-features:{name}",
            "feature_schema_digest": f"ordered-input-coordinates:{len(weights[0])}:{name}",
            "normalization_digest": "signed-integer-Q24:no-block-normalization",
            "target_units_digest": "globally-comparable-raw-affine-Q24-score",
            "objective_digest": provenance["objective"],
            "prior_digest": provenance["prior"]}.items():
        result[field] = sha(meaning.encode())
    bounds = [[b + sum(min(x, 0) for x in row), b + sum(max(x, 0) for x in row)]
              for row, b in zip(weights, bias)]
    result["binary_cube_bounds_q24"] = bounds
    result["binary_cube_within_native_output_range"] = all(
        -8 * Q <= low <= high <= 8 * Q for low, high in bounds)
    for index, features in enumerate(queries):
        scores = []
        for row, b in zip(weights, bias):
            raw = Q * b + sum(x * w for x, w in zip(features, row))
            scores.append(raw // Q if raw >= 0 else -((-raw) // Q))
        case = {"request_id": f"r17-{name}-{index}", "features_q24": features,
                "expected_logits_q24": scores}
        if any(abs(value) > 8 * Q for value in scores):
            case["expected_error"] = "OutputRangeViolation"
        result["cases"].append(case)
    return result


def controls():
    provenance = {"objective": "explicit-bounded-control", "prior": "none"}
    weights = [[0] for _ in range(27)]
    bias = [-Q] * 27
    weights[0][0], weights[1][0] = Q, -Q
    bias[0], bias[1], bias[16] = 0, 0, Q // 2
    yield "nonlinear-winning-block", profile("nonlinear", weights, bias, [[-Q], [0], [Q]], provenance)
    weights = [[0] for _ in range(27)]
    weights[3][0] = Q
    bias = [-Q] * 27
    bias[3], bias[16] = 0, 0
    yield "cross-block-tie", profile("tie", weights, bias, [[-Q], [0], [Q]], provenance)
    weights = [[0] for _ in range(27)]
    weights[0][0], weights[1][0] = 1, 1
    bias = [-Q] * 27
    bias[0], bias[1] = 1, -1
    yield "bias-before-truncation", profile("rounding", weights, bias, [[-Q // 2], [Q // 2]], provenance)
    weights = [[0] for _ in range(27)]
    weights[0][0] = 8 * Q
    bias = [-Q] * 27
    bias[0], bias[16] = Q, 8 * Q
    yield "whole-result-refusal", profile("range", weights, bias, [[0], [7 * Q // 8], [Q], [-Q]], provenance)
    weights = [[0] for _ in range(27)]
    bias = [-2 * Q] * 27
    bias[0], bias[16] = -Q, -Q
    yield "negative-max-tie", profile("negative", weights, bias, [[0]], provenance)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--handoff", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {}
    values = list(controls())
    if args.handoff:
        raw = args.handoff.read_bytes()
        if sha(raw) != "5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac":
            raise ValueError("handoff differs from the frozen R17 artifact")
        handoff = json.loads(raw)
        if handoff["feature_order"] != list(range(61)) or handoff["action_order"] != list(range(27)):
            raise ValueError("handoff coordinate order differs")
        weights = [list(row) for row in zip(*handoff["weights_q24"][:-1])]
        bias = handoff["weights_q24"][-1]
        provenance = {"objective": "ridge-multiclass-one-hot-unit-weight;regularize-all-coordinates",
                      "prior": "16*I;zero-prior;bias-regularized", "handoff_sha256": sha(raw)}
        for field in ["source_commit", "data_sha256", "training", "source_row_ids", "query_selection", "scope"]:
            provenance[field] = handoff[field]
        value = profile("r16-ridge16", weights, bias,
                        [[x * Q for x in row] for row in handoff["queries_binary"]], provenance)
        if [row["expected_logits_q24"] for row in value["cases"]] != handoff["expected_logits_q24"]:
            raise ValueError("integer reference differs from handoff")
        values.append(("r16-ridge16", value))
    for name, value in values:
        raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
        (args.output / f"{name}.json").write_bytes(raw)
        manifest[name] = {"sha256": sha(raw), "cases": len(value["cases"]),
                          "expected_refusals": sum("expected_error" in x for x in value["cases"])}
    (args.output / "CONTROL_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
