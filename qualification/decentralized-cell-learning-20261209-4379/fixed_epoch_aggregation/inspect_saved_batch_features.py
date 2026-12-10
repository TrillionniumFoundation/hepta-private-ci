"""Inspect retained FP64 rows and state bytes without executing the encoder."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import tarfile


EXPECTED_ARCHIVE_SHA256 = "d84e85217fc4332332991633b0fa546546c7767e9c252d6f29fb29910fabbe27"
MAGIC = b"hepta.hcsn.complete-research-state.v2\0"
BINDINGS = ("request_digest", "base_checkpoint_digest", "code_digest", "dataset_digest",
            "runtime_digest", "backend_state_schema_digest", "parameter_mask_digest",
            "learning_rule_digest")
SECTIONS = ("parameters", "backend", "optimizer", "controller", "rng", "cost_ledger", "history")


def dyadic(bits):
    return Fraction(struct.unpack(">d", bytes.fromhex(bits))[0])


def ordered_bits(bits):
    value = int(bits, 16)
    return (~value) & ((1 << 64) - 1) if value >> 63 else value | (1 << 63)


def differences(first, second):
    if len(first) != len(second):
        raise ValueError("different recorded vector widths")
    result = []
    for index, (a, b) in enumerate(zip(first, second)):
        if a != b:
            delta = dyadic(a) - dyadic(b)
            result.append({"index": index, "baseline_bits": a, "partition_bits": b,
                           "baseline_minus_partition": {
                               "numerator": delta.numerator, "denominator": delta.denominator},
                           "absolute_difference_approx": float(abs(delta)),
                           "ordered_representation_distance": abs(ordered_bits(a) - ordered_bits(b))})
    return result


def decode_saved_envelope(raw, expected_binding):
    """Parse the pinned original envelope; do not restore a live model."""
    if not raw.startswith(MAGIC) or len(raw) > 64 * 1024 * 1024:
        raise ValueError("invalid retained envelope")
    cursor = len(MAGIC)
    binding = {}
    for key in BINDINGS:
        binding[key] = raw[cursor:cursor + 32].hex()
        cursor += 32
    if binding != expected_binding or raw[cursor:cursor + 1] != b"\0":
        raise ValueError("retained envelope binding or optimizer marker differs")
    cursor += 1
    sections = {}
    for key in SECTIONS:
        if cursor + 8 > len(raw):
            raise ValueError("truncated retained envelope")
        size = int.from_bytes(raw[cursor:cursor + 8], "big")
        cursor += 8
        if cursor + size > len(raw):
            raise ValueError("truncated retained section")
        sections[key] = raw[cursor:cursor + size]
        cursor += size
    if cursor != len(raw) or sections.pop("optimizer") != b"":
        raise ValueError("retained envelope tail or optimizer body")
    return {name: json.loads(value) for name, value in sections.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != EXPECTED_ARCHIVE_SHA256:
        raise ValueError("different retained experiment archive")
    with tarfile.open(args.archive, "r:xz") as archive:
        manifest = json.load(archive.extractfile("EVIDENCE_MANIFEST.json"))
        identities = {entry["path"]: entry for entry in manifest["files"]}
        used = {}

        def member(name):
            entry = identities[name]
            data = archive.extractfile(name).read()
            digest = hashlib.sha256(data).hexdigest()
            if len(data) != entry["bytes"] or digest != entry["sha256"]:
                raise ValueError("retained member identity mismatch: " + name)
            used[name] = {"bytes": len(data), "sha256": digest}
            return data

        cases = {name: json.loads(member("outputs/" + name + "/CASE.json"))
                 for name in ("baseline", "episode-0", "episode-1")}
        baseline = json.loads(member("outputs/FLOAT64_CASES.json"))
        partition = json.loads(member("outputs/FLOAT64_PARTITION_CASES.json"))
        epoch = json.loads(member("outputs/EPOCH.json"))
        feature_names = baseline["feature_names"]
        if (feature_names != partition["feature_names"]
                or baseline["proposals"] != partition["proposals"]):
            raise ValueError("different feature basis or candidate mapping")
        row_comparisons = []
        for a, b in zip(baseline["rows"], partition["rows"], strict=True):
            if a["row_id"] != b["row_id"] or a["step"] != b["step"]:
                raise ValueError("different recorded row identity/order")
            feature_differences = differences(a["features_bits_hex"], b["features_bits_hex"])
            for entry in feature_differences:
                entry["feature"] = feature_names[entry["index"]]
            row_comparisons.append({
                "row_id": a["row_id"], "step": a["step"],
                "same_inputs": a["inputs_bits_hex"] == b["inputs_bits_hex"],
                "same_boundary": a["boundary_bits_hex"] == b["boundary_bits_hex"],
                "same_dt": a["dt_bits_hex"] == b["dt_bits_hex"],
                "same_targets": a["targets_bits_hex"] == b["targets_bits_hex"],
                "feature_width": len(feature_names), "feature_differences": feature_differences,
                "active_prediction_differences": differences(
                    a["active_prediction_bits_hex"], b["active_prediction_bits_hex"])})
        state_comparisons = []
        for stage in ("initial", "observe-0", "observe-1"):
            states = {name: decode_saved_envelope(
                member("outputs/" + name + "/" + stage + ".bin"), case["binding"])
                for name, case in cases.items()}
            main_state = states["baseline"]["backend"]
            for index, name in enumerate(("episode-0", "episode-1")):
                local = states[name]["backend"]
                first, second = main_state["density"], local["density"]
                width = len(second["bits"])
                if first["shape"][0] != 2 or second["shape"][0] != 1:
                    raise ValueError("unexpected stored batch geometry")
                if first["shape"][1:] != second["shape"][1:]:
                    raise ValueError("different stored per-episode state geometry")
                a = [int(value).to_bytes(8, "big").hex()
                     for value in first["bits"][index * width:(index + 1) * width]]
                b = [int(value).to_bytes(8, "big").hex() for value in second["bits"]]
                state_comparisons.append({
                    "stage": stage, "partition": name, "state_elements_compared": width,
                    "density_differences": differences(a, b),
                    "same_boundary_bits": main_state["boundary"]["bits"][index] == local["boundary"]["bits"][0],
                    "same_clock": main_state["time_micros"] == local["time_micros"],
                    "same_config": main_state["config"] == local["config"],
                    "parameters_match_frozen_epoch": (
                        states["baseline"]["parameters"] == states[name]["parameters"]
                        == epoch["frozen_parameters"])})
        for name in ("source/qualification/hcsn_adaptive/batched_flow.py",
                     "source/qualification/hcsn_adaptive/finite_control.py",
                     "source/qualification/hcsn_streaming/backend.py",
                     "replay_repaired_backend.py"):
            member(name)
    changed = [row for row in row_comparisons if row["feature_differences"]]
    result = {
        "schema": "hepta-retained-batch-feature-diagnosis-v1",
        "archive_sha256": EXPECTED_ARCHIVE_SHA256,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_member_identities": used,
        "rows": row_comparisons, "saved_state_comparisons": state_comparisons,
        "earliest_observed_feature_difference_step": min(row["step"] for row in changed) if changed else None,
        "changed_feature_names": sorted({entry["feature"] for row in changed
                                         for entry in row["feature_differences"]}),
        "actual_runtime": epoch["runtime"],
        "stored_only": True, "new_encoder_calls": 0, "new_model_calls": 0,
        "new_solver_calls": 0, "new_training_examples": 0,
        "kernel_cause_experiment_performed": False,
        "production_equivalence_gate_changed": False}
    with args.out.open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({"rows": len(row_comparisons),
                      "changed_feature_names": result["changed_feature_names"],
                      "earliest_observed_step": result["earliest_observed_feature_difference_step"],
                      "saved_state_comparisons": len(state_comparisons),
                      "new_model_or_solver_calls": 0}))


if __name__ == "__main__":
    main()
