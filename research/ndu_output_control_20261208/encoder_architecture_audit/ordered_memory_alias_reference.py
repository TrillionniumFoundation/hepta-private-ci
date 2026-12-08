"""Exact finite information-loss examples; no neural imports or execution.

This is a mathematical architecture audit, not a new generator or benchmark.
The source files are read for byte identities only. The finite maps below are
explicit examples; they are not trained-weight observations.
"""

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import permutations, product
import json
from pathlib import Path


SOURCE_FILES = (
    "model.py",
    "model_v3.py",
    "sampled_model_v3.py",
    "sampled_hepta_core_v3.py",
    "sampled_branch_worker_v3.py",
    "sampled_runtime_v3.py",
    "conditional_mechanism_v4.py",
    "observable_codec_v3.py",
    "proper_fitting_worker_v4.py",
    "temporal_fitting_plan_v1.py",
    "temporal_fitting_run_v1.py",
    "temporal_fitting_worker_v1.py",
    "kernel_control_variate_v4.py",
)


def exact_mean(tokens, embedding):
    return tuple(
        sum((embedding[token][j] for token in tokens), F(0)) / len(tokens)
        for j in range(len(embedding[0]))
    )


def ordered_tokens(tokens, vocabulary=3, limit=4):
    if not 1 <= len(tokens) <= limit or any(t not in range(vocabulary) for t in tokens):
        raise ValueError("Outside the declared finite token alphabet")
    rows = [tuple(F(t == j) for j in range(vocabulary)) for t in tokens]
    rows.extend([(F(0),) * vocabulary] * (limit - len(tokens)))
    return tuple(v for row in rows for v in row) + (F(len(tokens)),)


def decode_ordered(encoded, vocabulary=3, limit=4):
    length = int(encoded[-1])
    rows = [encoded[i * vocabulary : (i + 1) * vocabulary] for i in range(limit)]
    if any(sum(row) != 1 for row in rows[:length]) or any(any(row) for row in rows[length:]):
        raise ValueError("Noncanonical padded one-hot memory")
    return tuple(row.index(F(1)) for row in rows[:length])


def harmonic(probabilities, values):
    if sum(probabilities) != 1 or any(p < 0 for p in probabilities) or any(v <= 0 for v in values):
        raise ValueError("A positive finite continuation law is required")
    return 1 / sum((p / v for p, v in zip(probabilities, values, strict=True)), F(0))


def summary(shared, slots, feedback=(F(0),) * 3, remaining=F(1), steps=0):
    return (shared, sum(slots, F(0)) / len(slots), *feedback, remaining, F(steps, 8))


def memory_record(kind, values, shape, mask, times=(), rate=None):
    """An explicit lossless metadata tuple, not a learned sufficient statistic."""
    size = 1
    for dimension in shape:
        if type(dimension) is not int or dimension <= 0:
            raise ValueError("Shape dimensions must be positive integers")
        size *= dimension
    if size != len(values) or len(mask) != len(values) or any(m not in (0, 1) for m in mask):
        raise ValueError("Values, shape, and availability mask disagree")
    if times and (len(times) != shape[0] or any(b < a for a, b in zip(times, times[1:]))):
        raise ValueError("Ordered observation times changed")
    if rate is not None and rate <= 0:
        raise ValueError("A declared sample rate must be positive")
    return kind, tuple(values), tuple(shape), tuple(mask), tuple(times), rate


def run_reference():
    embedding = tuple(tuple(F(k**j) for j in (1, 2, 3)) for k in range(3))
    sequences = [p for length in range(1, 5) for p in product(range(3), repeat=length)]
    permutation_checks = 0
    for sequence in sequences:
        mean = exact_mean(sequence, embedding)
        for rearranged in set(permutations(sequence)):
            assert exact_mean(rearranged, embedding) == mean
            permutation_checks += 1
    encoded = {ordered_tokens(sequence): sequence for sequence in sequences}
    assert len(encoded) == len(sequences)
    assert all(decode_ordered(key) == value for key, value in encoded.items())
    assert exact_mean((1,), embedding) == exact_mean((1, 1), embedding)
    assert ordered_tokens((1,)) != ordered_tokens((1, 1))
    assert exact_mean((1, 2), embedding) == exact_mean((2, 1), embedding)
    assert ordered_tokens((1, 2)) != ordered_tokens((2, 1))

    # A hidden first-token task. An input-independent randomized output still
    # succeeds with probability one half under the symmetric two-input prior.
    compressed_values = []
    for numerator in range(101):
        p_action_one = F(numerator, 100)
        hit = (p_action_one + 1 - p_action_one) / 2
        value = harmonic((hit, 1 - hit), (F(2), F(1)))
        assert value == F(4, 3)
        compressed_values.append(value)
    complete_value = F(2)
    compressed_flow = F(1, 2) + F(1, 2) * compressed_values[0]
    complete_flow = F(1, 2) + F(1, 2) * complete_value
    assert (compressed_flow, complete_flow) == (F(7, 6), F(3, 2))

    # The current synthetic vocabulary is NOT a language-order task. Its role
    # ranges are disjoint, so the bag itself identifies both exposed factors.
    factor_bags = {}
    for shape, tone in product(range(4), repeat=2):
        tokens = (1, 2 + shape, 6 + tone)
        key = tuple(sorted(Counter(tokens).items()))
        assert key not in factor_bags
        factor_bags[key] = (shape, tone)
    assert len(factor_bags) == 16

    # A concrete summary alias changes a modality-specific output. This is an
    # admissible finite map, not a claim that these states were reached by an
    # audited neural checkpoint.
    left_slots, right_slots = (F(1), F(-1), F(0), F(0)), (F(-1), F(1), F(0), F(0))
    assert summary(F(0), left_slots) == summary(F(0), right_slots)
    left_output, right_output = 2 + left_slots[0], 2 + right_slots[0]
    assert (left_output, right_output) == (F(3), F(1))

    # A hidden core bit changes the SAME action's next-state law. A feature
    # vector excluding that bit fails controlled lumpability in this example.
    low_hit, high_hit = F(1, 4), F(3, 4)
    low_value = harmonic((1 - low_hit, low_hit), (F(1), F(2)))
    high_value = harmonic((1 - high_hit, high_hit), (F(1), F(2)))
    assert (low_value, high_value) == (F(8, 7), F(8, 5))

    # Raw-public access during VERIFY breaks a stronger, incorrect claim that
    # any media collision in context is invisible to the whole runtime.
    prediction = F(1, 2)
    public_values = (F(0), F(1, 2))
    verify_feedback = tuple((prediction - x) ** 2 for x in public_values)
    assert verify_feedback == (F(1, 4), F(0))

    # A low-dimensional *linear* encoder has an explicit null direction here.
    # In the real audio encoder the analogous matrix has 32 rows and 1024
    # sample columns at fixed masks. This finite example does not assert that
    # a real-valued null direction lies on the frozen integer codec lattice.
    samples = ((F(1, 4), F(3, 4)), (F(1, 2), F(1, 2)))
    linear_features = tuple(a + b for a, b in samples)
    assert linear_features == (F(1), F(1))
    assert samples[0] != samples[1]

    pairs = {
        "observed_zero_vs_missing": (
            memory_record("audio", (0, 0), (2,), (1, 1), rate=2),
            memory_record("audio", (0, 0), (2,), (1, 0), rate=2),
        ),
        "sample_rate": (
            memory_record("audio", (0, 1), (2,), (1, 1), rate=2),
            memory_record("audio", (0, 1), (2,), (1, 1), rate=4),
        ),
        "frame_time": (
            memory_record("video", (0, 1), (2,), (1, 1), times=(F(0), F(1))),
            memory_record("video", (0, 1), (2,), (1, 1), times=(F(0), F(2))),
        ),
        "image_shape": (
            memory_record("image", (0, 1, 2, 3), (2, 2), (1, 1, 1, 1)),
            memory_record("image", (0, 1, 2, 3), (1, 4), (1, 1, 1, 1)),
        ),
        "modality": (
            memory_record("audio", (0, 1), (2,), (1, 1)),
            memory_record("image", (0, 1), (2,), (1, 1)),
        ),
    }
    assert all(left != right and left[1] == right[1] for left, right in pairs.values())

    # IEEE finite precision does not justify a claim of bit equality for every
    # arbitrary permutation of a reduction. This is scalar Python arithmetic,
    # not a measurement of torch.mean's selected reduction implementation.
    values_a = (float(2**53), 1.0, -float(2**53))
    values_b = (float(2**53), -float(2**53), 1.0)
    left_fold = lambda values: (values[0] + values[1]) + values[2]
    assert left_fold(values_a) == 0.0 and left_fold(values_b) == 1.0

    ordered_width = (6 + 4) * 32
    public_width = 2 * (768 + 1024 + 3072) + 128 * 16 + 1
    return {
        "schema": "hepta.encoder-information-audit.finite-reference.v1",
        "status": "passed",
        "counts": {"finite_sequences": len(sequences), "permutation_equalities": permutation_checks,
                   "ordered_roundtrips": len(encoded), "randomized_hidden_input_policies": 101,
                   "synthetic_factor_bags": len(factor_bags), "metadata_alias_pairs": len(pairs)},
        "token_task": {"full": str(complete_value), "pooled": str(compressed_values[0]),
                       "regret": str(complete_value - compressed_values[0]),
                       "positive_flow_full": str(complete_flow), "positive_flow_pooled": str(compressed_flow)},
        "summary_alias": {"same_summary": True, "ordered_slot_outputs": [str(left_output), str(right_output)],
                          "same_action_core_continuations": [str(low_value), str(high_value)],
                          "raw_public_verify_feedback": [str(v) for v in verify_feedback]},
        "metadata_pairs": list(pairs),
        "linear_compression": {"two_distinct_inputs": True, "same_feature": str(linear_features[0]),
                               "frozen_integer_lattice_collision_proven": False},
        "feature_widths_at_width32_depth1_tokenlimit16": {
            "base_or_summary_small": 69, "ordered_core": ordered_width + 23,
            "full_public": ordered_width + public_width + 23,
            "summary_matched_to_full_public": ordered_width + public_width + 23,
            "summary_matched_independent_latent_coordinates": 64},
        "floating_point_scope": {"real_mean_permutation_invariance": True,
                                 "arbitrary_native_permutation_bit_equality_claimed": False,
                                 "scalar_left_fold_totals": [left_fold(values_a), left_fold(values_b)]},
        "scope": {"neural_calls": 0, "torch_imports": 0, "random_draws": 0, "optimizer_updates": 0,
                  "formal_dataset_reads": 0, "trained_checkpoint_reachability_proven": False,
                  "native_controller_sufficiency_proven": False},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    result = run_reference()
    result["audited_source_files"] = {
        name: {"sha256": hashlib.sha256((args.source_root / name).read_bytes()).hexdigest(),
               "bytes": (args.source_root / name).stat().st_size}
        for name in SOURCE_FILES
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
