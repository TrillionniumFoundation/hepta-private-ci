"""Shared scored-row contract. No model, tensor, owner, or file access."""
import copy
import hashlib
import json
import math
import re
import struct

FEATURE_SPEC = {
    "schema": "hepta.shared-capture-past-feature.v1",
    "input": "C-order uint8, shape [4,32,32,3], frames 0..3",
    "last_rgb_sum": "sum of all 3072 bytes of frame 3",
    "temporal_abs_sum": "sum abs(frame[t][j]-frame[t-1][j]), t=1..3,j=0..3071",
    "cell": "2*int(last_rgb_sum>=393216)+int(temporal_abs_sum>=73728)",
    "cells": 4,
    "future_input_allowed": False,
}
SCORE_SPEC = {
    "schema": "hepta.shared-capture-prefix-pixel-score.v1",
    "window_start": 0,
    "past_frames": [0, 1, 2, 3],
    "future_frames": [4, 5, 6, 7],
    "image_target": "original gray [77,150,29] frame3 crop[2:30,2:30]",
    "target_arithmetic": "original uint8-to-F32 normalization; exact F32 elements lifted to F64",
    "mse_arithmetic": "math.fsum of F64 squared differences divided by element count",
    "image_shape": [1, 28, 28],
    "video_frame_shape": [1, 3, 32, 32],
    "missing_output_loss": 1,
    "utility": "-image_loss/2-sum(video_frame_losses)/8",
    "loss_encoding": "struct.pack('>d', finite_F64).hex(), 16 lowercase digits",
    "semantic_alignment_claim": False,
    "image_is_future_prediction": False,
}
ROW_KEYS = {
    "schema", "capture_id", "split", "window_start", "past_rgb_sha256",
    "future_rgb_sha256", "model_family_generation", "execution_bindings_sha256",
    "feature_schema_digest", "score_rule_digest", "features", "loss_bits",
    "output_sha256", "trace_sha256", "complete",
}
BANK_KEYS = {
    "schema", "dataset_manifest_sha256", "collector_source_freeze_sha256",
    "scorer_source_freeze_sha256", "contract_source_sha256", "model_family_generation",
    "rows",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha(value, name):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(name)
    return value


def integer(value, maximum, name):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(name)
    return value


def unpack_loss(word):
    if type(word) is not str or re.fullmatch(r"[0-9a-f]{16}", word) is None:
        raise ValueError("canonical big-endian F64 loss bits")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("bounded finite pixel MSE")
    return value


def feature_cell(last_rgb_sum, temporal_abs_sum):
    integer(last_rgb_sum, 255 * 3072, "last-frame sum")
    integer(temporal_abs_sum, 255 * 9216, "past temporal absolute sum")
    return 2 * int(last_rgb_sum >= 128 * 3072) + int(temporal_abs_sum >= 8 * 9216)


def features_from_past(raw):
    """Trusted paid prepare/decision boundary supplies only the 4 past frames."""
    if type(raw) is not bytes or len(raw) != 4 * 3072:
        raise ValueError("only four packed uint8 RGB32 past frames")
    last = sum(raw[3 * 3072:])
    motion = sum(abs(raw[t * 3072 + j] - raw[(t - 1) * 3072 + j])
                 for t in (1, 2, 3) for j in range(3072))
    return {"last_rgb_sum": last, "temporal_abs_sum": motion,
            "cell": feature_cell(last, motion)}


def validate_features(row):
    if type(row) is not dict or set(row) != {"last_rgb_sum", "temporal_abs_sum", "cell"}:
        raise ValueError("exact past feature fields")
    expected = feature_cell(row["last_rgb_sum"], row["temporal_abs_sum"])
    if type(row["cell"]) is not int or row["cell"] != expected:
        raise ValueError("past cell differs from frozen integer definition")


def validate_scored_row(row):
    if type(row) is not dict or set(row) != ROW_KEYS:
        raise ValueError("exact scored capture fields")
    if (row["schema"] != "hepta.shared-capture-scored-row.v1"
            or row["complete"] is not True or type(row["window_start"]) is not int
            or row["window_start"] != 0):
        raise ValueError("only complete fixed-window actual traces may enter the bank")
    if (type(row["capture_id"]) is not str
            or re.fullmatch(r"[a-z0-9-]{1,64}", row["capture_id"]) is None
            or row["split"] not in ("train", "validation", "test")):
        raise ValueError("capture and original split identity")
    for key in ("past_rgb_sha256", "future_rgb_sha256", "model_family_generation",
                "execution_bindings_sha256", "feature_schema_digest", "score_rule_digest",
                "trace_sha256"):
        sha(row[key], key)
    if (row["feature_schema_digest"] != digest(FEATURE_SPEC)
            or row["score_rule_digest"] != digest(SCORE_SPEC)):
        raise ValueError("frozen feature and pixel-score rules")
    validate_features(row["features"])
    losses = row["loss_bits"]
    if type(losses) is not dict or set(losses) != {"image_mse", "video_frame_mse"}:
        raise ValueError("paired losses from the same capture")
    unpack_loss(losses["image_mse"])
    if type(losses["video_frame_mse"]) is not list or len(losses["video_frame_mse"]) != 4:
        raise ValueError("four ordered losses against future frames 4..7")
    for word in losses["video_frame_mse"]:
        unpack_loss(word)
    outputs = row["output_sha256"]
    if type(outputs) is not dict or set(outputs) != {"image", "video"}:
        raise ValueError("actual decoded-output identities")
    sha(outputs["image"], "image output")
    if type(outputs["video"]) is not list or len(outputs["video"]) != 4:
        raise ValueError("four actual video output identities")
    for item in outputs["video"]:
        sha(item, "video output")
    return copy.deepcopy(row)


def validate_training_bank(bank, expected_dataset_sha, expected_model_generation,
                           expected_capture_ids):
    """An explicit train-only file: never silently filter evaluation rows."""
    if type(bank) is not dict or set(bank) != BANK_KEYS:
        raise ValueError("exact train-bank fields")
    if bank["schema"] != "hepta.shared-capture-training-bank.v1":
        raise ValueError("explicit training-only bank schema")
    for key in BANK_KEYS - {"schema", "rows"}:
        sha(bank[key], key)
    if (bank["dataset_manifest_sha256"] != expected_dataset_sha
            or bank["model_family_generation"] != expected_model_generation):
        raise ValueError("original dataset and common frozen model family")
    if (type(bank["rows"]) is not list or len(bank["rows"]) != 21
            or type(expected_capture_ids) is not tuple or len(expected_capture_ids) != 21
            or len(set(expected_capture_ids)) != 21):
        raise ValueError("exact 21 original training captures")
    rows = [validate_scored_row(row) for row in bank["rows"]]
    if (tuple(row["capture_id"] for row in rows) != expected_capture_ids
            or any(row["split"] != "train" or
                   row["model_family_generation"] != expected_model_generation for row in rows)):
        raise ValueError("fixed ordered train split without label leakage or model mixing")
    return tuple(rows)
