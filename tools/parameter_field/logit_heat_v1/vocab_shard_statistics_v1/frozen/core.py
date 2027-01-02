"""Bounded full-vocabulary column-shard endpoint statistics.

This module consumes actual little-endian endpoint bytes. It never loads a model,
starts a remote job, changes a runtime profile, or performs training.
Floating-point statistics are numerical estimates, not directed-rounding bounds.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import struct

MAX_VOCABULARY = 50304
MAX_ROWS = 16
MAX_SHARDS = 8
MAX_SHARD_COLUMNS = 12576
MAX_ABS_LOGIT = 1_000_000.0
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_JOB_INPUT_BYTES = 8 * 1024 * 1024
MAX_PAYLOAD_FILES = 64
DTYPES = {"<f4": ("f", 4), "<f8": ("d", 8)}
IDENTITY_KEYS = ("parent_id", "candidate_id", "hidden_id")
MANIFEST_KEYS = {
    "schema", "vocabulary_size", "row_ids", "labels", "endpoint_dtype",
    "parent_id", "candidate_id", "hidden_id", "arithmetic_profile", "partition",
}
MESSAGE_KEYS = {
    "schema", "manifest_sha256", "shard_id", "columns", "row_ids",
    "parent_id", "candidate_id", "hidden_id", "endpoint_dtype",
    "arithmetic_profile", "parent_endpoint_sha256", "candidate_endpoint_sha256",
    "rows", "work",
}


class ProtocolError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise ProtocolError(message)


def _integer(value):
    return type(value) is int


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _hex64(value):
    return (isinstance(value, str) and len(value) == 64 and
            all(char in "0123456789abcdef" for char in value))


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def validate_manifest(manifest):
    _require(type(manifest) is dict and set(manifest) == MANIFEST_KEYS, "manifest fields")
    _require(manifest["schema"] == "hepta.vocab-shard.manifest.v1", "manifest schema")
    vocab = manifest["vocabulary_size"]
    _require(_integer(vocab) and 2 <= vocab <= MAX_VOCABULARY, "bounded vocabulary >= 2")
    rows = manifest["row_ids"]
    _require(type(rows) is list and 1 <= len(rows) <= MAX_ROWS, "bounded nonempty rows")
    _require(all(_integer(x) and x >= 0 for x in rows) and len(set(rows)) == len(rows),
             "distinct nonnegative row IDs")
    labels = manifest["labels"]
    _require(labels is None or
             (type(labels) is list and len(labels) == len(rows) and
              all(_integer(x) and 0 <= x < vocab for x in labels)), "row labels")
    _require(isinstance(manifest["endpoint_dtype"], str) and manifest["endpoint_dtype"] in DTYPES, "endpoint dtype")
    _require(all(_hex64(manifest[key]) for key in IDENTITY_KEYS), "identity digest format")
    profile = manifest["arithmetic_profile"]
    _require(isinstance(profile, str) and 1 <= len(profile) <= 128, "arithmetic profile")
    parts = manifest["partition"]
    _require(type(parts) is list and 1 <= len(parts) <= MAX_SHARDS, "bounded shard count")
    all_columns = []
    for index, part in enumerate(parts):
        _require(type(part) is dict and set(part) == {"shard_id", "columns"}, "partition fields")
        _require(part["shard_id"] == index and _integer(part["shard_id"]), "canonical shard IDs")
        columns = part["columns"]
        _require(type(columns) is list and 1 <= len(columns) <= MAX_SHARD_COLUMNS,
                 "nonempty bounded shard columns")
        _require(all(_integer(x) and 0 <= x < vocab for x in columns), "column domain")
        _require(all(a < b for a, b in zip(columns, columns[1:])), "strictly sorted columns")
        all_columns.extend(columns)
    _require(len(all_columns) == vocab and sorted(all_columns) == list(range(vocab)),
             "exact full-vocabulary partition; no missing or duplicate columns")
    return manifest


def manifest_sha256(manifest):
    validate_manifest(manifest)
    return hashlib.sha256(canonical_json(manifest).encode("utf-8")).hexdigest()


def _endpoint_rows(blob, dtype, rows, width):
    _require(type(blob) is bytes, "immutable endpoint bytes")
    code, itemsize = DTYPES[dtype]
    expected = rows * width * itemsize
    _require(len(blob) == expected, "exact endpoint byte length")
    _require(expected <= MAX_ROWS * MAX_SHARD_COLUMNS * 8, "bounded endpoint buffer")
    for index in range(rows):
        values = struct.unpack_from("<" + str(width) + code, blob, index * width * itemsize)
        _require(all(math.isfinite(x) and abs(x) <= MAX_ABS_LOGIT for x in values),
                 "finite endpoints within declared numerical range")
        yield values


def _maximum(values, columns, excluded=None):
    eligible = [(value, column) for value, column in zip(values, columns) if column != excluded]
    if not eligible:
        return None
    value, token = min(eligible, key=lambda pair: (-pair[0], pair[1]))
    return {"value": value, "token": token}


def summarize(manifest, shard_id, columns, parent_bytes, candidate_bytes):
    """Summarize one fixed shard of one fixed row batch; no local softmax."""
    validate_manifest(manifest)
    _require(_integer(shard_id) and 0 <= shard_id < len(manifest["partition"]), "shard ID")
    expected_columns = manifest["partition"][shard_id]["columns"]
    _require(type(columns) is list and all(_integer(x) for x in columns) and columns == expected_columns, "actual column list binding")
    n, width = len(manifest["row_ids"]), len(columns)
    parent_rows = _endpoint_rows(parent_bytes, manifest["endpoint_dtype"], n, width)
    candidate_rows = _endpoint_rows(candidate_bytes, manifest["endpoint_dtype"], n, width)
    rows = []
    labels = manifest["labels"]
    for index, (parent, candidate) in enumerate(zip(parent_rows, candidate_rows)):
        best_parent = _maximum(parent, columns)
        best_candidate = _maximum(candidate, columns)
        m0, m1 = best_parent["value"], best_candidate["value"]
        weights0 = [math.exp(value - m0) for value in parent]
        weights1 = [math.exp(value - m1) for value in candidate]
        delta = [b - a for a, b in zip(parent, candidate)]
        moment = math.fsum(weight * change for weight, change in zip(weights0, delta))
        _require(math.isfinite(moment), "finite signed scaled moment")
        label = None if labels is None else labels[index]
        owner = None
        if label in columns:
            location = columns.index(label)
            owner = {"token": label, "parent": parent[location], "candidate": candidate[location]}
        rows.append({
            "row_id": manifest["row_ids"][index],
            "parent": {"maximum": m0, "scaled_sum": math.fsum(weights0), "argmax": best_parent["token"]},
            "candidate": {"maximum": m1, "scaled_sum": math.fsum(weights1), "argmax": best_candidate["token"]},
            "parent_scaled_delta_sum": moment,
            "label": owner,
            "parent_rival": None if label is None else _maximum(parent, columns, label),
            "candidate_rival": None if label is None else _maximum(candidate, columns, label),
        })
    return {
        "schema": "hepta.vocab-shard.statistics.v1",
        "manifest_sha256": manifest_sha256(manifest),
        "shard_id": shard_id, "columns": columns.copy(), "row_ids": manifest["row_ids"].copy(),
        **{key: manifest[key] for key in IDENTITY_KEYS},
        "endpoint_dtype": manifest["endpoint_dtype"],
        "arithmetic_profile": manifest["arithmetic_profile"],
        "parent_endpoint_sha256": hashlib.sha256(parent_bytes).hexdigest(),
        "candidate_endpoint_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
        "rows": rows,
        "work": {"endpoint_scalars_read": 2 * n * width, "exp_calls": 2 * n * width,
                 "signed_moment_products": n * width, "rows": n, "columns": width},
    }


def _check_extremum(value, columns, excluded, allow_none):
    if value is None:
        _require(allow_none, "missing extremum")
        return
    _require(type(value) is dict and set(value) == {"value", "token"}, "extremum fields")
    _require(_finite(value["value"]) and abs(value["value"]) <= MAX_ABS_LOGIT, "finite extremum")
    _require(_integer(value["token"]) and value["token"] in columns and value["token"] != excluded,
             "extremum token ownership")


def _validate_message(manifest, digest, message):
    _require(type(message) is dict and set(message) == MESSAGE_KEYS, "message fields")
    _require(message["schema"] == "hepta.vocab-shard.statistics.v1", "statistics schema")
    shard_id = message["shard_id"]
    _require(_integer(shard_id) and 0 <= shard_id < len(manifest["partition"]), "message shard ID")
    columns = manifest["partition"][shard_id]["columns"]
    _require(message["manifest_sha256"] == digest, "manifest identity")
    _require(type(message["row_ids"]) is list and all(_integer(x) for x in message["row_ids"]), "message row ID types")
    for key in (*IDENTITY_KEYS, "endpoint_dtype", "arithmetic_profile", "row_ids"):
        _require(message[key] == manifest[key], "stale or mismatched " + key)
    _require(type(message["columns"]) is list and all(_integer(x) for x in message["columns"]) and message["columns"] == columns, "message column coverage")
    _require(all(_hex64(message[key]) for key in ("parent_endpoint_sha256", "candidate_endpoint_sha256")),
             "endpoint digest syntax")
    rows = message["rows"]
    _require(type(rows) is list and len(rows) == len(manifest["row_ids"]), "message row count")
    expected_row_fields = {"row_id", "parent", "candidate", "parent_scaled_delta_sum",
                           "label", "parent_rival", "candidate_rival"}
    for index, row in enumerate(rows):
        _require(type(row) is dict and set(row) == expected_row_fields, "row statistic fields")
        _require(_integer(row["row_id"]) and row["row_id"] == manifest["row_ids"][index], "row order binding")
        for name in ("parent", "candidate"):
            item = row[name]
            _require(type(item) is dict and set(item) == {"maximum", "scaled_sum", "argmax"},
                     "logsumexp statistic fields")
            _require(_finite(item["maximum"]) and abs(item["maximum"]) <= MAX_ABS_LOGIT,
                     "finite local maximum")
            _require(_finite(item["scaled_sum"]) and 1 <= item["scaled_sum"] <= len(columns),
                     "bounded positive local scaled sum")
            _require(_integer(item["argmax"]) and item["argmax"] in columns, "local argmax column")
        moment = row["parent_scaled_delta_sum"]
        _require(_finite(moment) and abs(moment) <= 2 * MAX_ABS_LOGIT * len(columns), "bounded signed moment")
        labels = manifest["labels"]
        if labels is None:
            _require(row["label"] is None and row["parent_rival"] is None and row["candidate_rival"] is None,
                     "unlabelled row semantics")
            continue
        label = labels[index]
        if label in columns:
            owner = row["label"]
            _require(type(owner) is dict and set(owner) == {"token", "parent", "candidate"},
                     "unique label owner missing")
            _require(_integer(owner["token"]) and owner["token"] == label, "label token identity")
            for name in ("parent", "candidate"):
                _require(_finite(owner[name]) and abs(owner[name]) <= MAX_ABS_LOGIT and
                         owner[name] <= row[name]["maximum"], "label logit domain")
        else:
            _require(row["label"] is None, "non-owner supplied label")
        for name in ("parent", "candidate"):
            value = row[name + "_rival"]
            no_rival = len(columns) == 1 and columns[0] == label
            _check_extremum(value, columns, label, no_rival)
            _require((value is None) == no_rival, "rival presence")
            if value is not None:
                _require(value["value"] <= row[name]["maximum"], "rival versus local maximum")
    expected_work = {"endpoint_scalars_read": 2 * len(rows) * len(columns),
                     "exp_calls": 2 * len(rows) * len(columns),
                     "signed_moment_products": len(rows) * len(columns),
                     "rows": len(rows), "columns": len(columns)}
    _require(message["work"] == expected_work, "declared deterministic work")


def merge(manifest, messages):
    """Merge an exact partition in canonical shard order; never average local KL."""
    validate_manifest(manifest)
    _require(type(messages) is list and len(messages) == len(manifest["partition"]), "exact shard count")
    digest = manifest_sha256(manifest)
    by_id = {}
    for message in messages:
        _validate_message(manifest, digest, message)
        shard_id = message["shard_id"]
        _require(shard_id not in by_id, "duplicate shard message")
        by_id[shard_id] = message
    _require(set(by_id) == set(range(len(manifest["partition"]))), "missing shard")
    ordered = [by_id[index] for index in range(len(by_id))]
    output = []
    for row_index, row_id in enumerate(manifest["row_ids"]):
        parts = [message["rows"][row_index] for message in ordered]
        normalizers = {}
        for name in ("parent", "candidate"):
            maximum = max(row[name]["maximum"] for row in parts)
            factors = [math.exp(row[name]["maximum"] - maximum) for row in parts]
            scaled = math.fsum(factor * row[name]["scaled_sum"] for factor, row in zip(factors, parts))
            logz = maximum + math.log(scaled)
            argmax = min((row[name]["maximum"], row[name]["argmax"]) for row in parts
                         if row[name]["maximum"] == maximum)[1]
            normalizers[name] = {"maximum": maximum, "scaled_sum": scaled,
                                 "logz": logz, "argmax": argmax, "factors": factors}
        expected_delta = math.fsum(
            factor * row["parent_scaled_delta_sum"]
            for factor, row in zip(normalizers["parent"]["factors"], parts)
        ) / normalizers["parent"]["scaled_sum"]
        logz0, logz1 = normalizers["parent"]["logz"], normalizers["candidate"]["logz"]
        result = {
            "row_id": row_id, "parent_logz": logz0, "candidate_logz": logz1,
            "parent_argmax": normalizers["parent"]["argmax"],
            "candidate_argmax": normalizers["candidate"]["argmax"],
            "parent_expected_delta": expected_delta,
            "kl_parent_candidate": (logz1 - logz0) - expected_delta,
        }
        if manifest["labels"] is not None:
            owners = [row["label"] for row in parts if row["label"] is not None]
            _require(len(owners) == 1, "exactly one label owner")
            owner = owners[0]
            delta_label = owner["candidate"] - owner["parent"]
            result.update(label=owner["token"], parent_label_logit=owner["parent"],
                          candidate_label_logit=owner["candidate"],
                          parent_nll=logz0-owner["parent"], candidate_nll=logz1-owner["candidate"],
                          label_delta=delta_label, direction_at_zero=expected_delta-delta_label,
                          nll_change=(logz1-logz0)-delta_label)
            for name in ("parent", "candidate"):
                rivals = [row[name + "_rival"] for row in parts if row[name + "_rival"] is not None]
                _require(bool(rivals), "global rival exists because vocabulary >= 2")
                rival = min(rivals, key=lambda item: (-item["value"], item["token"]))
                result[name + "_rival_token"] = rival["token"]
                result[name + "_rival_logit"] = rival["value"]
                result[name + "_target_margin"] = owner[name] - rival["value"]
        _require(all(not isinstance(value, float) or math.isfinite(value) for value in result.values()),
                 "finite merged statistics")
        output.append(result)
    return {
        "schema": "hepta.vocab-shard.merged.v1", "manifest_sha256": digest,
        "vocabulary_size": manifest["vocabulary_size"], "endpoint_dtype": manifest["endpoint_dtype"],
        "canonical_shard_order": list(range(len(ordered))), "rows": output,
        "rounding": "binary64 math.exp/math.log and signed math.fsum; no clipping; not outward bounds",
        "work": {
            "worker_endpoint_scalars_read": sum(m["work"]["endpoint_scalars_read"] for m in ordered),
            "worker_exp_calls": sum(m["work"]["exp_calls"] for m in ordered),
            "worker_signed_moment_products": sum(m["work"]["signed_moment_products"] for m in ordered),
            "merge_exp_calls": 2 * len(output) * len(ordered),
            "merge_signed_moment_products": len(output) * len(ordered),
        },
    }


def account_job_payload(directory):
    """Account every regular file in one dedicated, already assembled job payload.

    This does not authorize execution. Actual runtime envelope bytes and offline
    policy must also be admitted by the runtime; they are never overridden here.
    """
    root = Path(directory)
    _require(root.is_dir() and not root.is_symlink(), "payload directory")
    paths = []
    entries = 0
    for path in root.rglob("*"):
        entries += 1
        _require(entries <= 2 * MAX_PAYLOAD_FILES, "bounded payload traversal")
        _require(not path.is_symlink(), "no symbolic payload entries")
        if path.is_dir():
            continue
        _require(path.is_file(), "regular payload file")
        paths.append(path)
        _require(len(paths) <= MAX_PAYLOAD_FILES, "bounded payload file count")
    _require(bool(paths), "nonempty payload")
    sizes = [(path, path.stat().st_size) for path in sorted(paths)]
    _require(all(size <= MAX_FILE_BYTES for _, size in sizes), "per-file 4 MiB input cap")
    total = sum(size for _, size in sizes)
    _require(total <= MAX_JOB_INPUT_BYTES, "whole-job 8 MiB input cap")
    files = []
    for path, size in sizes:
        raw = path.read_bytes()
        _require(len(raw) == size, "payload changed during read")
        files.append({"path": str(path.relative_to(root)), "bytes": size,
                      "sha256": hashlib.sha256(raw).hexdigest()})
    return {"files": files, "input_bytes": total, "max_file_bytes": MAX_FILE_BYTES,
            "max_job_input_bytes": MAX_JOB_INPUT_BYTES,
            "scope": "one dedicated local payload directory; runtime envelope and authorization remain separate"}
