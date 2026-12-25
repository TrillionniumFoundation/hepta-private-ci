"""Draft stdlib verifier for three already-saved Theta CIFAR-10 output files.

No model, tensor library, optimizer, reconstruction, endpoint selection, or network.
The draft protocol intentionally cannot execute: a frozen protocol, exact Python
identity, launcher, resource envelope, and independent review are still required.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import resource

N = 10000
CLASSES = 10
ARM_ORDER = ("original", "decoded_baseline", "latent_adam_step10")
EXPECTED_CORRECT = (8512, 3964, 5875)
EXPECTED_DTYPES_SHAPES = {
    "logits": ("F32", [N, CLASSES], 400000),
    "labels": ("I64", [N], 80000),
    "predictions": ("I64", [N], 80000),
    "indices": ("I64", [N], 80000),
}
LABELS_SHA256 = "cbb7365de8ed11f05cc4c3a1e7f78144127c5e851efd83762fb18202461230bb"
INDICES_SHA256 = "9e1c19b3fdc185411bd1a987deb6a9fda2531116aac060a84c4d878854d1c099"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + str(key))
        result[key] = value
    return result


def json_decode(data):
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=no_duplicate_keys,
        parse_constant=lambda token: (_ for _ in ()).throw(
            ValueError("nonfinite JSON constant: " + token)
        ),
    )


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular_read(path, expected_bytes, expected_sha256):
    """Read only a regular, stable file, with complete identity and digest checks."""
    require(type(expected_bytes) is int and 0 <= expected_bytes <= 1048576,
            "input size bound")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode), "not regular")
        require(before.st_size == expected_bytes, "input byte count")
        chunks = []
        remaining = expected_bytes
        while remaining:
            chunk = os.read(fd, min(65536, remaining))
            require(bool(chunk), "short input read")
            chunks.append(chunk)
            remaining -= len(chunk)
        require(os.read(fd, 1) == b"", "unexpected trailing input bytes")
        after = os.fstat(fd)
    finally:
        os.close(fd)
    identity = lambda st: (
        st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
    )
    require(identity(before) == identity(after), "input changed during read")
    data = b"".join(chunks)
    actual_sha256 = digest(data)
    require(actual_sha256 == expected_sha256, "input SHA256 mismatch")
    return data, {
        "path": str(path), "bytes": len(data), "sha256": actual_sha256,
        "stable_stat": list(identity(before)),
    }


def decode_safetensors(data):
    """Decode this exact saved-output schema; reject missing or surplus tensors."""
    require(len(data) >= 10, "safetensors too short")
    header_bytes = struct.unpack_from("<Q", data, 0)[0]
    require(2 <= header_bytes <= 65536, "safetensors header bound")
    require(8 + header_bytes < len(data), "safetensors missing data")
    header = json_decode(data[8:8 + header_bytes])
    require(type(header) is dict, "safetensors header object")
    metadata = header.get("__metadata__", {})
    require(type(metadata) is dict and all(
        type(k) is str and type(v) is str for k, v in metadata.items()
    ), "safetensors metadata")
    require(set(header) - {"__metadata__"} == set(EXPECTED_DTYPES_SHAPES),
            "safetensors tensor names")
    payload = data[8 + header_bytes:]
    tensors = {}
    spans = []
    for name, (expected_dtype, expected_shape, expected_bytes) in EXPECTED_DTYPES_SHAPES.items():
        entry = header[name]
        require(type(entry) is dict and set(entry) == {
            "dtype", "shape", "data_offsets"
        }, "safetensors tensor fields")
        require(entry["dtype"] == expected_dtype, "tensor dtype: " + name)
        shape = entry["shape"]
        require(type(shape) is list and all(type(x) is int for x in shape)
                and shape == expected_shape, "tensor shape: " + name)
        bounds = entry["data_offsets"]
        require(type(bounds) is list and len(bounds) == 2
                and all(type(x) is int for x in bounds), "tensor offsets")
        start, end = bounds
        require(0 <= start <= end <= len(payload)
                and end - start == expected_bytes, "tensor extent: " + name)
        spans.append((start, end, name))
        tensors[name] = payload[start:end]
    cursor = 0
    for start, end, name in sorted(spans):
        require(start == cursor, "gap or overlap in data: " + name)
        cursor = end
    require(cursor == len(payload), "unclaimed trailing tensor payload")
    return tensors


def f32_word_greater(left, right):
    """Exact finite IEEE binary32 order; +0 and -0 compare equal."""
    lm = left & 0x7fffffff
    rm = right & 0x7fffffff
    if lm == 0 and rm == 0:
        return False
    ls = left >> 31
    rs = right >> 31
    if ls != rs:
        return ls == 0
    return left > right if ls == 0 else left < right


def exact_int_vector(payload):
    return [row[0] for row in struct.iter_unpack("<q", payload)]


def decode_arm(data, expected_correct):
    tensors = decode_safetensors(data)
    require(digest(tensors["labels"]) == LABELS_SHA256, "label payload digest")
    require(digest(tensors["indices"]) == INDICES_SHA256, "index payload digest")
    labels = exact_int_vector(tensors["labels"])
    indices = exact_int_vector(tensors["indices"])
    predictions = exact_int_vector(tensors["predictions"])
    require(indices == list(range(N)), "indices are not the original ordered test set")
    require(len(labels) == len(predictions) == N, "vector length")
    require(all(0 <= x < CLASSES for x in labels + predictions), "class range")
    words = [row[0] for row in struct.iter_unpack("<I", tensors["logits"])]
    require(len(words) == N * CLASSES, "logit word count")
    require(all(((word >> 23) & 0xff) != 0xff for word in words),
            "nonfinite saved logits")
    confusion = [[0] * CLASSES for _ in range(CLASSES)]
    correct = []
    tied_rows = 0
    for i in range(N):
        row = words[CLASSES * i:CLASSES * (i + 1)]
        best = 0
        for cls in range(1, CLASSES):
            if f32_word_greater(row[cls], row[best]):
                best = cls
        require(predictions[i] == best, "saved prediction disagrees with first argmax")
        tied = sum(
            not f32_word_greater(word, row[best])
            and not f32_word_greater(row[best], word)
            for word in row
        )
        tied_rows += tied > 1
        confusion[labels[i]][best] += 1
        correct.append(best == labels[i])
    correct_count = sum(correct)
    require(correct_count == expected_correct, "original RESULT accuracy mismatch")
    return {
        "labels_bytes": tensors["labels"], "indices_bytes": tensors["indices"],
        "labels": labels, "predictions": predictions, "correct": correct,
        "summary": {
            "examples": N, "correct": correct_count,
            "accuracy_fraction": {"numerator": correct_count, "denominator": N},
            "confusion_truth_rows_prediction_columns": confusion,
            "class_counts": [sum(row) for row in confusion],
            "correct_by_class": [confusion[k][k] for k in range(CLASSES)],
            "rows_with_top_score_ties": tied_rows,
            "stored_predictions_equal_finite_binary32_first_argmax": True,
        },
    }


def compare_pair(left, right):
    cells = {
        "left_wrong_right_wrong": 0, "left_wrong_right_correct": 0,
        "left_correct_right_wrong": 0, "left_correct_right_correct": 0,
    }
    for a, b in zip(left["correct"], right["correct"], strict=True):
        cells[("left_correct" if a else "left_wrong") +
              ("_right_correct" if b else "_right_wrong")] += 1
    require(sum(cells.values()) == N, "pair total")
    return {
        "correctness_cells": cells,
        "right_minus_left_correct": (
            cells["left_wrong_right_correct"] - cells["left_correct_right_wrong"]
        ),
        "prediction_disagreements": sum(
            a != b for a, b in zip(left["predictions"], right["predictions"], strict=True)
        ),
    }


def analyze_frozen_outputs(protocol):
    require(protocol["status"] == "FROZEN_FOR_ONE_SAVED_OUTPUT_AUDIT",
            "draft protocol cannot execute")
    require(protocol["arm_order"] == list(ARM_ORDER), "arm order")
    require(protocol["expected_correct"] == list(EXPECTED_CORRECT), "fixed correct counts")
    require(protocol["counts"]["model_forwards"] == 0
            and protocol["counts"]["optimizer_steps"] == 0, "scope")
    root = Path(protocol["input_root"]).resolve(strict=True)
    input_rows = protocol["inputs"]
    require(len(input_rows) == 4, "three saved outputs plus original RESULT required")
    expected_roles = set(ARM_ORDER) | {"original_result"}
    require({row["role"] for row in input_rows} == expected_roles, "input roles")
    bound = {}
    before_rows = []
    for row in input_rows:
        require(type(row["relative_path"]) is str, "relative path")
        relative = Path(row["relative_path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "path scope")
        path = root / relative
        require(path.resolve(strict=True).is_relative_to(root), "input outside root")
        data, receipt = regular_read(path, row["bytes"], row["sha256"])
        bound[row["role"]] = data
        before_rows.append(receipt)
    original_result = json_decode(bound["original_result"])
    require(type(original_result) is dict and original_result["execution_passed"] is True,
            "original RESULT object and execution result")
    original_evaluations = original_result["evaluations"]
    require([row["name"] for row in original_evaluations] == list(ARM_ORDER)
            and [row["correct"] for row in original_evaluations] == list(EXPECTED_CORRECT)
            and all(row["examples"] == N for row in original_evaluations),
            "original RESULT fixed-arm metadata")
    for row in original_evaluations:
        input_row = next(item for item in input_rows if item["role"] == row["name"])
        saved_file = row["per_example_file"]
        require(saved_file["sha256"] == input_row["sha256"]
                and saved_file["bytes"] == input_row["bytes"]
                and saved_file["path"] == input_row["relative_path"],
                "original RESULT to saved-output binding")
        require(row["labels_sha256"] == LABELS_SHA256
                and row["indices_sha256"] == INDICES_SHA256,
                "original RESULT payload hashes")
    arms = {
        name: decode_arm(bound[name], expected)
        for name, expected in zip(ARM_ORDER, EXPECTED_CORRECT, strict=True)
    }
    for name in ARM_ORDER[1:]:
        require(arms[name]["labels_bytes"] == arms[ARM_ORDER[0]]["labels_bytes"],
                "cross-arm label mismatch")
        require(arms[name]["indices_bytes"] == arms[ARM_ORDER[0]]["indices_bytes"],
                "cross-arm index mismatch")
    pairs = {
        left + "__" + right: compare_pair(arms[left], arms[right])
        for left, right in itertools.combinations(ARM_ORDER, 2)
    }
    patterns = {"".join(bits): 0 for bits in itertools.product("01", repeat=3)}
    for i in range(N):
        pattern = "".join("1" if arms[name]["correct"][i] else "0" for name in ARM_ORDER)
        patterns[pattern] += 1
    require(sum(patterns.values()) == N, "joint correctness total")
    after_rows = []
    for row in input_rows:
        _, receipt = regular_read(root / row["relative_path"], row["bytes"], row["sha256"])
        after_rows.append(receipt)
    require(before_rows == after_rows, "input identity changed across audit")
    return {
        "schema": "theta_saved_output_paired_audit_v1",
        "passed": True,
        "scope": "Post hoc verification and counting of existing fixed endpoints only.",
        "unique_test_examples": N,
        "saved_predictions_checked": 3 * N,
        "saved_logit_words_checked_finite": 3 * N * CLASSES,
        "arm_order": list(ARM_ORDER),
        "arms": {name: arms[name]["summary"] for name in ARM_ORDER},
        "pairs": pairs,
        "joint_correctness_patterns_original_baseline_refined": patterns,
        "retention_and_recovery_counts": {
            "original_correct_and_refined_correct": patterns["101"] + patterns["111"],
            "original_correct_and_refined_wrong": patterns["100"] + patterns["110"],
            "original_correct_baseline_wrong_refined_correct": patterns["101"],
            "original_wrong_and_refined_correct": patterns["001"] + patterns["011"],
            "baseline_correct_and_refined_wrong": patterns["010"] + patterns["110"],
            "baseline_wrong_and_refined_correct": patterns["001"] + patterns["101"],
        },
        "counts": {
            "input_file_full_hashes": 8, "safetensors_decodes": 3,
            "finite_binary32_first_argmax_rows": 30000,
            "paired_correctness_rows": 30000, "joint_correctness_rows": 10000,
            "model_forwards": 0, "optimizer_steps": 0, "endpoint_selection": 0,
            "new_test_examples": 0,
        },
        "input_receipts_before": before_rows,
        "input_receipts_after": after_rows,
        "limitations": [
            "These are the same already-exposed 10000 test examples.",
            "No new inference, independent model execution, or generalization test.",
            "No best-step choice, changed endpoint, tuning, or significance testing.",
            "Refinement improved decoding relative to baseline but remained below the original model.",
        ],
    }


def write_new_json(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    require(len(data) <= 1048576, "result size bound")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started_wall = time.monotonic()
    started_cpu = time.process_time()
    protocol_data = Path(args.protocol).read_bytes()
    require(len(protocol_data) <= 65536 and digest(protocol_data) == args.protocol_sha256,
            "protocol identity")
    protocol = json_decode(protocol_data)
    require(protocol["status"] == "FROZEN_FOR_ONE_SAVED_OUTPUT_AUDIT",
            "draft protocol cannot execute")
    try:
        result = analyze_frozen_outputs(protocol)
    except BaseException as exc:
        result = {
            "schema": "theta_saved_output_paired_audit_v1",
            "passed": False,
            "error_type": type(exc).__name__, "error": str(exc),
            "scope": "Saved bytes only; a failure is not evidence of new model execution.",
            "counts": {"model_forwards": 0, "optimizer_steps": 0,
                       "endpoint_selection": 0, "new_test_examples": 0},
        }
    result["audit_cpu_seconds"] = time.process_time() - started_cpu
    result["audit_wall_seconds"] = time.monotonic() - started_wall
    result["maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["protocol_sha256"] = args.protocol_sha256
    write_new_json(args.output, result)
    print(json.dumps({"passed": result["passed"], "output": args.output}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

