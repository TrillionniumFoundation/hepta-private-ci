#!/usr/bin/env python3
"""Exact algebra tied to frozen Git source identities; not a runtime/model test.

This program never imports a model, runs a Rust implementation, evaluates an
activation, trains, modifies a repository, or constructs an authority receipt.
It checks rational witnesses used in ANALYSIS.zh-CN.md. Source admission and
callsite claims are a separate, explicitly static review in SOURCE_MAP.json.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
MAIN = "7b19b2269f57776d464d0f5364dd601a2765ba2b"
INTEGRATION = "3ade4c445f1994baae54ef4988320e32a5e3a98a"
Q24 = 1 << 24
Q32 = 1 << 32


def dot(a, b):
    assert len(a) == len(b)
    return sum((F(x) * F(y) for x, y in zip(a, b)), F(0))


def rank(matrix):
    a = [[F(x) for x in row] for row in matrix]
    if not a:
        return 0
    n = len(a[0])
    assert all(len(row) == n for row in a)
    pivot_row = 0
    for col in range(n):
        found = next((i for i in range(pivot_row, len(a)) if a[i][col]), None)
        if found is None:
            continue
        a[pivot_row], a[found] = a[found], a[pivot_row]
        scale = a[pivot_row][col]
        a[pivot_row] = [x / scale for x in a[pivot_row]]
        for i in range(len(a)):
            if i != pivot_row and a[i][col]:
                scale = a[i][col]
                a[i] = [x - scale * y for x, y in zip(a[i], a[pivot_row])]
        pivot_row += 1
        if pivot_row == len(a):
            break
    return pivot_row


def exact_raw(value, scale):
    raw = F(value) * scale
    assert raw.denominator == 1, (value, scale)
    return raw.numerator


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def verify_sources(repo):
    source_map = json.loads((HERE / "SOURCE_MAP.json").read_text())
    verified = []
    for source in source_map["sources"]:
        for revision in source["revisions"]:
            if revision.get("absent"):
                continue
            ref = revision["commit"]
            assert ref in (MAIN, INTEGRATION)
            data = subprocess.check_output(
                ["git", "show", ref + ":" + source["path"]], cwd=repo
            )
            assert hashlib.sha256(data).hexdigest() == revision["sha256"]
            assert len(data) == revision["bytes"]
            verified.append({"id": source["id"], "commit": ref, "sha256": revision["sha256"]})
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HERE.parent / "hepta-private-ci")
    parser.add_argument("--output", type=Path, default=HERE / "EXACT_ALGEBRA.json")
    args = parser.parse_args()
    sources = verify_sources(args.repo)

    mean = [F(1, 2), F(1, 2)]
    contrast = [F(1), F(-1)]
    assert dot(mean, contrast) == 0
    assert rank([mean]) == 1
    assert rank([[1, 0], [0, 1]]) == 2

    # These are the two source-admissible label-residual values at p=(1/4,1/4).
    # No source function or model is evaluated here.
    label_1 = [F(3, 4), F(-1, 4)]
    label_2 = [F(-1, 4), F(3, 4)]
    label_0 = [F(-1, 4), F(-1, 4)]
    assert [x - y for x, y in zip(label_1, label_2)] == contrast
    assert dot(mean, label_1) == dot(mean, label_2) == F(1, 4)
    rate = F(1, 2)
    routed_1 = [rate * x for x in label_1]
    routed_2 = [rate * x for x in label_2]
    scalar = [rate * dot(mean, label_1)] * 2
    assert routed_1 == [F(3, 8), F(-1, 8)]
    assert routed_2 == [F(-1, 8), F(3, 8)]
    assert scalar == [F(1, 8), F(1, 8)]
    assert (Q24 + 1) // 2 == exact_raw(rate, Q24)
    for values in (label_0, label_1, label_2, routed_1, routed_2, scalar):
        for value in values:
            exact_raw(value, Q24)
            exact_raw(value, Q32)

    # A finite label set can be injectively encoded in one scalar. This is a
    # deliberate negative control against extending the continuous-U theorem
    # to arbitrary nonlinear decoders on a finite label alphabet.
    finite_code = [dot([1, 2], x) for x in (label_0, label_1, label_2)]
    assert len(set(finite_code)) == 3

    # Two reachable-input algebra witnesses for the selected sparse numerical
    # recurrence. The full checkpoint/digest/activation histories differ.
    decay = F(1, 4)
    drives_a = [F(1), F(0)]
    drives_b = [F(0), F(1, 2)]
    local_terms_a = [x * x for x in drives_a]
    local_terms_b = [x * x for x in drives_b]
    trace_row = [decay, F(1)]
    trace_a = dot(trace_row, local_terms_a)
    trace_b = dot(trace_row, local_terms_b)
    assert trace_a == trace_b == F(1, 4)
    difference = [x - y for x, y in zip(local_terms_a, local_terms_b)]
    assert difference == [F(1), -decay]
    assert dot(trace_row, difference) == 0
    assert dot([1, 0], difference) == 1
    raw_parameter_step = F(1, 1024) * trace_a
    assert raw_parameter_step == F(1, 4096)
    assert exact_raw(raw_parameter_step, Q32) == (1 << 20)
    for value in drives_a + drives_b + local_terms_a + local_terms_b + [trace_a, decay]:
        exact_raw(value, Q24)
        assert abs(value) <= 1

    # Scalar reward + fixed vector eligibility has conditional rank one.
    assert rank([[1], [2], [3]]) == 1

    output = {
        "schema": "hepta.credit-identifiability.exact-algebra.v1",
        "status": "passed",
        "scope": "Posthoc rational proof obligations and frozen-source identity checks only; not Rust behavioral execution or a scientific/model trial.",
        "source_identities_verified": sources,
        "continuous_linear_compression": {
            "target_rank": 2, "mean_channel_rank": 1,
            "kernel_vector": contrast, "compressed_kernel_vector": dot(mean, contrast),
            "target_kernel_vector": contrast,
        },
        "existing_scalar_arm_label_alias": {
            "probabilities": [F(1, 4), F(1, 4)],
            "signed_drives": [F(1), F(1)],
            "label_1_residual": label_1, "label_2_residual": label_2,
            "mean_of_both": F(1, 4), "single_row_rate": rate,
            "routed_label_1": routed_1, "routed_label_2": routed_2,
            "scalar_both": scalar,
            "q24_routed_label_1": [exact_raw(x, Q24) for x in routed_1],
            "q24_routed_label_2": [exact_raw(x, Q24) for x in routed_2],
            "q24_scalar_both": [exact_raw(x, Q24) for x in scalar],
            "limits": "Specific mean compressor aliases these labels. The repository's Routed path preserves the contrast; this is not a reported defect in Routed.",
        },
        "finite_label_negative_control": {
            "code_row": [1, 2], "encoded_label_0_1_2": finite_code,
            "all_three_distinct": True,
            "limits": "The continuous-domain rank necessity does not apply to an arbitrary nonlinear decoder on a finite label set.",
        },
        "current_trace_numerical_alias": {
            "width": 5, "top_k": 1, "eligibility_decay": decay,
            "temporal_activity_threshold_rates": [0, 0, 0],
            "unit_0_drives_a": drives_a, "unit_0_drives_b": drives_b,
            "local_terms_a": local_terms_a, "local_terms_b": local_terms_b,
            "current_eligibility_both": trace_a,
            "first_action_eligibility_a": F(1), "first_action_eligibility_b": F(0),
            "trace_kernel_witness": difference,
            "same_raw_step_at_lr_1_over_1024_modulator_1_scale_1": raw_parameter_step,
            "limits": "Only the consumed numerical projection aliases. No equality of source digests/full local side information, journal histories, candidate IDs, or accepted authority receipts is asserted.",
        },
        "scalar_reward_rank_one_counterexample": {"eligibility": [1, 2, 3], "conditional_rank": 1},
        "no_quantization_or_clipping_used_in_witnesses": True,
        "rust_invocations": 0, "model_forward_invocations": 0, "training_invocations": 0,
        "remote_calls": 0, "repository_mutations": 0,
    }
    encoded = json.dumps(encode(output), ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(encoded)
    print(json.dumps({"status": "passed", "source_versions": len(sources), "output": str(args.output), "bytes": len(encoded.encode()), "sha256": hashlib.sha256(encoded.encode()).hexdigest(), "rust_model_training_remote_calls": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
