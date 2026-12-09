"""Bound observable two-action information value from original paired deliveries."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import tarfile

import numpy as np


if not __debug__:
    raise RuntimeError("Run without Python optimization: all original-data integrity checks are required")


EXPECTED_ARCHIVE_SHA256 = "19d1fbe1a046ebdda88fbc27c2af2f237f9c66830b8862a3fbe50bd6d9c095f0"
SCALE = 10**15
KERNEL_ERROR = F(2, SCALE)
PAIR_ERROR = 2 * KERNEL_ERROR
RANGE = F(1, 2)
TAIL_ALPHA = F(1, 80)
STAKES = (F(1, 4), F(1, 2), F(3, 4), F(1))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def g(value, flow):
    return value / (1 + flow * value)


def decimal_text(value, places=18):
    with localcontext() as ctx:
        ctx.prec = 60
        return str((Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal(10) ** -places))


def number(value):
    return {"rational": str(value), "decimal": decimal_text(value)}


def mean(values):
    return sum(values, F(0)) / len(values)


def read_npz(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def kernel(left, right):
    distance = F(int(np.count_nonzero(left["text"] != right["text"])))
    for modality, scale in (("image", 255), ("audio", 32767), ("video", 255)):
        assert left[modality].shape == right[modality].shape
        a, b = left[modality].astype(object), right[modality].astype(object)
        squared = sum(((a - b) ** 2).flat)
        distance += F(int(squared), a.size * scale * scale)
    assert 0 <= distance <= 8
    with localcontext() as ctx:
        ctx.prec = 80
        d = Decimal(distance.numerator) / Decimal(distance.denominator)
        value = ((-50 * d).exp() + (-50 * d / 9).exp() + (-d / 2).exp()) / 3
        rounded = int((SCALE * value).to_integral_value())
    assert 0 <= rounded <= SCALE
    return F(rounded, SCALE)


def betting_capital(values, proposed_mean):
    assert 0 <= proposed_mean < RANGE and all(0 <= value <= RANGE for value in values)
    capitals = []
    for stake in STAKES:
        capital = F(1)
        for value in values:
            factor = 1 + stake * (proposed_mean - value) / (RANGE - proposed_mean)
            assert factor >= 0
            capital *= factor
        capitals.append(capital)
    return mean(capitals)


def mean_upper(values):
    """Exact monotone inversion. Return the outer side of the Q64 bracket."""
    denominator = 2**64
    low, high = 0, denominator // 2
    threshold = 1 / TAIL_ALPHA
    while high - low > 1:
        mid = (low + high) // 2
        if betting_capital(values, F(mid, denominator)) >= threshold:
            high = mid
        else:
            low = mid
    lower, upper = F(low, denominator), F(high, denominator)
    assert betting_capital(values, lower) < threshold
    assert upper == RANGE or betting_capital(values, upper) >= threshold
    return {"upper": upper, "bracket": (lower, upper), "capital_below": betting_capital(values, lower)}


def analyse_fold(archive, original, target, fold, checks):
    records_data = archive.extractfile(f"receipts/{fold.upper()}_RECORDS.json").read()
    assert sha(records_data) == original[f"{fold.upper()}_RECORDS.json"]["sha256"]
    records = json.loads(records_data)
    assert [row["block"] for row in records] == list(range(32 if fold == "fit" else 64))
    by_bit, pairs, block_positive, block_negative, raw_rows = ([], []), [], [], [], []
    max_kernel_difference = F(0)
    for record in records:
        assert len(record["bits"]) == 2 and all(type(bit) is int and bit in (0, 1) for bit in record["bits"])
        assert len(record["target_expectations"]) == 2 and all(len(row) == 2 for row in record["target_expectations"])
        positive, negative = [], []
        for replicate, bit in enumerate(record["bits"]):
            pair = []
            for action_index, action in enumerate(("text", "audio")):
                path = f"{fold}/block-{record['block']:03d}/rep-{replicate}/{action}/OBSERVATION.npz"
                data = archive.extractfile("observations/" + path).read()
                assert sha(data) == original[path]["sha256"] and len(data) == original[path]["bytes"]
                checks.append({"path": path, "sha256": sha(data)})
                value = kernel(read_npz(data), target)
                reference = F.from_float(record["target_expectations"][replicate][action_index])
                difference = abs(value - reference)
                assert difference <= KERNEL_ERROR
                max_kernel_difference = max(max_kernel_difference, difference)
                pair.append(1 / (1 + value))
            by_bit[bit].append(pair)
            pairs.append(pair)
            difference = pair[1] - pair[0]
            positive.append(max(difference, F(0)))
            negative.append(max(-difference, F(0)))
            raw_rows.append({"block": record["block"], "replicate": replicate, "event_bit": bit,
                             "inverse_text": str(pair[0]), "inverse_audio": str(pair[1]),
                             "audio_minus_text": str(difference)})
        block_positive.append(mean(positive))
        block_negative.append(mean(negative))
    z = [[mean([pair[a] for pair in group]) for a in range(2)] for group in by_bit]
    probabilities = [F(len(group), len(pairs)) for group in by_bit]
    contrasts = [g(row[1], F(1, 4)) - g(row[0], F(1, 4)) for row in z]
    fixed = [sum(probabilities[b] * g(z[b][a], F(1, 4)) for b in (0, 1)) for a in (0, 1)]
    dynamic = sum(probabilities[b] * g(min(z[b]), F(1, 4)) for b in (0, 1))
    exact_gap = min(fixed) - dynamic
    gap_identity = (sum(p * abs(d) for p, d in zip(probabilities, contrasts, strict=True))
                    - abs(sum(p * d for p, d in zip(probabilities, contrasts, strict=True)))) / 2
    assert exact_gap == gap_identity
    utility_gap = 1 / g(dynamic, F(1, 8)) - 1 / g(min(fixed), F(1, 8))
    empirical_positive, empirical_negative = mean(block_positive), mean(block_negative)
    positive_bound, negative_bound = mean_upper(block_positive), mean_upper(block_negative)
    cap = min(RANGE, min(positive_bound["upper"], negative_bound["upper"]) + PAIR_ERROR)
    output = {
        "blocks": len(records), "paired_prefixes": len(pairs), "media_deliveries": 2 * len(pairs),
        "event_counts": [len(group) for group in by_bit],
        "empirical_conditional_inverse_values": [[number(v) for v in row] for row in z],
        "empirical_transformed_audio_minus_text": [number(v) for v in contrasts],
        "empirical_best_fixed_action": ("text", "audio")[fixed.index(min(fixed))],
        "empirical_best_bit_actions": [("text", "audio")[row.index(min(row))] for row in z],
        "empirical_bit_inverse_gap_before_root": number(exact_gap),
        "empirical_bit_NDU_gap": number(utility_gap),
        "raw_audio_minus_text_positive_count": sum(right > left for left, right in pairs),
        "raw_audio_minus_text_negative_count": sum(right < left for left, right in pairs),
        "paired_positive_mean": number(empirical_positive), "paired_negative_mean": number(empirical_negative),
        "all_observation_NDU_bound_plugin_only": number(4 * min(empirical_positive, empirical_negative)),
        "paired_positive_mean_upper": number(positive_bound["upper"]),
        "paired_negative_mean_upper": number(negative_bound["upper"]),
        "all_observation_NDU_bound_simultaneous_95pct": number(min(F(1), 4 * cap)),
        "numerical_kernel_difference_max": number(max_kernel_difference),
        "bit_conditional_values_are_empirical_not_population": True,
        "inference_targets_same_two_actions_and_fixed_suffix_only": True,
        "comparison_with_247_word_STOP_baseline_permitted": False,
    }
    return output, raw_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = args.archive.read_bytes()
    if sha(data) != EXPECTED_ARCHIVE_SHA256:
        raise ValueError("The archive differs from the exact previously preserved original paired study")
    checks, raw, folds = [], {}, {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
        original = json.load(archive.extractfile("receipts/ORIGINAL_FILES.json"))
        targets = json.load(archive.extractfile("receipts/TARGET.json"))
        assert targets["weights"] == ["1"] and targets["group_id"] == "mask-15-group-000"
        target_data = archive.extractfile("target/OBSERVATION.npz").read()
        target = read_npz(target_data)
        for fold in ("fit", "test"):
            folds[fold], raw[fold] = analyse_fold(archive, original, target, fold, checks)
    assert len(checks) == 384
    result = {"schema": "hepta.observable-information-value.v1", "archive_sha256": sha(data),
              "archive_bytes": len(data), "source_sha256": sha(Path(__file__).read_bytes()),
              "expected_original_archive_sha256": EXPECTED_ARCHIVE_SHA256,
              "target_npz_sha256": sha(target_data), "target_npz_bytes": len(target_data),
              "four_simultaneous_upper_mean_tails": "1/80 each; total failure at most 1/20",
              "betting_stakes": [str(s) for s in STAKES], "mean_bound_rounding": "Q64 outward rational",
              "kernel_error_allowance": str(KERNEL_ERROR), "paired_difference_error_allowance": str(PAIR_ERROR),
              "replay_of_existing_data": True, "new_neural_calls": 0, "parameter_updates": 0,
              "posthoc_exploratory_assay_not_preregistered_confirmation": True,
              "population_bounds_require_fixed_assay_and_original_independent_representative_blocks": True,
              "folds": folds, "verified_original_observation_files": checks, "raw_paired_inverse_values": raw}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    summary = {fold: {"event_counts": row["event_counts"],
                     "best_bit_actions": row["empirical_best_bit_actions"],
                     "empirical_bit_NDU_gap": row["empirical_bit_NDU_gap"]["decimal"],
                     "all_observation_plugin_bound": row["all_observation_NDU_bound_plugin_only"]["decimal"],
                     "all_observation_exploratory_upper": row["all_observation_NDU_bound_simultaneous_95pct"]["decimal"]}
               for fold, row in folds.items()}
    print(json.dumps({"status": "complete", "output": str(args.output), "folds": summary}, indent=2))


if __name__ == "__main__":
    main()
