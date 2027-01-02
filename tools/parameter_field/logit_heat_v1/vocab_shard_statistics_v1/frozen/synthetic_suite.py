"""Predeclared synthetic checks. No model files, network or real hidden captures."""
import copy
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import tempfile
import time
import traceback

import core
import independent_oracle

GROUPS = [
    "f64_equal_partition", "f32_unequal_partition", "cross_shard_ties",
    "unlabelled_protection", "shifted_extreme_logits", "arrival_permutation",
    "missing_and_duplicate_messages", "stale_identity_bindings",
    "dtype_and_row_binding", "missing_and_overlapping_columns",
    "label_owner_integrity", "empty_nonfinite_bounded_domain",
    "unequal_local_kl_negative_control", "whole_job_payload_caps",
]


def pack(rows, dtype):
    values = [value for row in rows for value in row]
    code = "f" if dtype == "<f4" else "d"
    return struct.pack("<" + str(len(values)) + code, *values)


def unpack_rows(blob, dtype, rows, vocabulary):
    code = "f" if dtype == "<f4" else "d"
    values = struct.unpack("<" + str(rows * vocabulary) + code, blob)
    return [list(values[i*vocabulary:(i+1)*vocabulary]) for i in range(rows)]


def make_case(parent, candidate, parts, labels, dtype="<f8", name="synthetic"):
    n, vocabulary = len(parent), len(parent[0])
    if any(len(row) != vocabulary for row in parent+candidate) or len(candidate) != n:
        raise AssertionError("fixture shape")
    a, b = pack(parent, dtype), pack(candidate, dtype)
    manifest = {
        "schema": "hepta.vocab-shard.manifest.v1", "vocabulary_size": vocabulary,
        "row_ids": list(range(100, 100+n)), "labels": labels, "endpoint_dtype": dtype,
        "parent_id": hashlib.sha256(b"synthetic-parent:" + a).hexdigest(),
        "candidate_id": hashlib.sha256(b"synthetic-candidate:" + b).hexdigest(),
        "hidden_id": hashlib.sha256(("synthetic-no-real-hidden:" + name).encode()).hexdigest(),
        "arithmetic_profile": "actual-endpoint-bytes-and-canonical-fsum-v1",
        "partition": [{"shard_id": i, "columns": list(columns)} for i, columns in enumerate(parts)],
    }
    aa, bb = unpack_rows(a, dtype, n, vocabulary), unpack_rows(b, dtype, n, vocabulary)
    messages = []
    for shard in manifest["partition"]:
        columns = shard["columns"]
        local_a = pack([[row[i] for i in columns] for row in aa], dtype)
        local_b = pack([[row[i] for i in columns] for row in bb], dtype)
        messages.append(core.summarize(manifest, shard["shard_id"], columns, local_a, local_b))
    return manifest, messages, a, b


def standard_case(dtype="<f8", equal=False, labels=True):
    parent = [
        [-20., -2.5, 1., 1., .25, -8., 0., 4., 4., -16., 2.],
        [3., -12., 0., 2., -4., 1., 5., 5., -2., -8., -1.],
        [-100., -90., -80., -70., -60., -50., -40., -30., -20., -10., 0.],
    ]
    changes = [
        [1., 0., -.5, 1., 0., 2., -.25, -1., .5, 0., -.5],
        [-1., 1., .25, 0., 1., -2., 2., 0., 5., .5, 0.],
        [3., -1., 2., -.5, 1., 0., .5, -1., 2., 1., -.25],
    ]
    candidate = [[x+y for x, y in zip(a, d)] for a, d in zip(parent, changes)]
    if equal:
        for a, b in zip(parent, candidate):
            a.append(-.75)
            b.append(.25)
        parts = [list(range(i, i+3)) for i in range(0, 12, 3)]
    else:
        parts = [[0], [2, 5, 7], [1, 3, 4, 6, 8, 9, 10]]
    return make_case(parent, candidate, parts, [0, 8, 10] if labels else None, dtype, "standard")


def checked_case(case, tolerance="1e-11"):
    manifest, messages, parent, candidate = case
    merged = core.merge(manifest, messages)
    truth = independent_oracle.reference(
        parent, candidate, manifest["endpoint_dtype"], len(manifest["row_ids"]),
        manifest["vocabulary_size"], manifest["labels"])
    check = independent_oracle.compare(merged["rows"], truth, tolerance)
    return {
        "oracle_comparison": check, "manifest": manifest, "merged": merged,
        "parent_endpoint_bytes_hex": parent.hex(), "candidate_endpoint_bytes_hex": candidate.hex(),
        "worker_statistics": messages,
    }


def reject(call):
    try:
        call()
    except core.ProtocolError as exc:
        return {"rejected": True, "reason": str(exc)}
    raise AssertionError("invalid input was not rejected with ProtocolError")


def f64_equal_partition():
    return checked_case(standard_case("<f8", equal=True))


def f32_unequal_partition():
    case = standard_case("<f4")
    result = checked_case(case)
    if case[1][0]["rows"][0]["parent_rival"] is not None:
        raise AssertionError("singleton label-owner shard must have no local rival")
    return result


def cross_shard_ties():
    case = make_case(
        [[5., 5., 3., 0., 5., 2.]], [[1., 1., 0., 4., 4., 4.]],
        [[0, 3], [1, 4], [2, 5]], [4], name="ties")
    result = checked_case(case)
    row = result["merged"]["rows"][0]
    expected = {"parent_argmax": 0, "candidate_argmax": 3,
                "parent_rival_token": 0, "candidate_rival_token": 3}
    if any(row[key] != value for key, value in expected.items()):
        raise AssertionError("global minimum-token tie rule")
    return result


def unlabelled_protection():
    result = checked_case(standard_case("<f8", labels=False))
    if any("parent_nll" in row or "label" in row for row in result["merged"]["rows"]):
        raise AssertionError("unlabelled protection invented an NLL")
    return result


def shifted_extreme_logits():
    case = make_case(
        [[100000., 99999., -1000., -999., 99998.],
         [999999., 999998., 999997., -999999., -999998.]],
        [[100000.125, 99998.75, -999., -999.5, 99998.5],
         [999999.0, 999998.125, 999996.75, -999998., -999999.]],
        [[0], [1, 2], [3, 4]], [1, 3], "<f4", "large-common-shift")
    return checked_case(case, tolerance="5e-10")


def arrival_permutation():
    manifest, messages, _, _ = standard_case("<f4")
    reference = core.canonical_json(core.merge(manifest, messages))
    count = 0
    for permutation in itertools.permutations(messages):
        actual = core.canonical_json(core.merge(manifest, list(permutation)))
        if actual != reference:
            raise AssertionError("arrival order changed canonical merged bytes")
        count += 1
    return {"permutations": count, "canonical_json_identical": True}


def missing_and_duplicate_messages():
    manifest, messages, _, _ = standard_case()
    return {
        "missing": reject(lambda: core.merge(manifest, messages[:-1])),
        "duplicate": reject(lambda: core.merge(manifest, [messages[0], messages[0], messages[2]])),
    }


def stale_identity_bindings():
    manifest, messages, _, _ = standard_case()
    output = {}
    for key in ("parent_id", "candidate_id", "hidden_id"):
        changed = copy.deepcopy(messages)
        changed[0][key] = "9" * 64
        output[key] = reject(lambda changed=changed: core.merge(manifest, changed))
    old_manifest = copy.deepcopy(manifest)
    old_manifest["parent_id"] = "8" * 64
    output["stale_whole_manifest"] = reject(lambda: core.merge(old_manifest, messages))
    return output


def dtype_and_row_binding():
    manifest, messages, _, _ = standard_case("<f4")
    changed = copy.deepcopy(messages)
    changed[0]["endpoint_dtype"] = "<f8"
    wrong_dtype = reject(lambda: core.merge(manifest, changed))
    changed = copy.deepcopy(messages)
    changed[0]["row_ids"] = list(reversed(changed[0]["row_ids"]))
    wrong_rows = reject(lambda: core.merge(manifest, changed))
    columns = manifest["partition"][0]["columns"]
    wrong_bytes = reject(lambda: core.summarize(
        manifest, 0, columns, b"\x00" * 24, b"\x00" * 24))
    return {"dtype": wrong_dtype, "rows": wrong_rows, "byte_length": wrong_bytes}


def missing_and_overlapping_columns():
    manifest, messages, _, _ = standard_case()
    missing = copy.deepcopy(manifest)
    missing["partition"][2]["columns"].pop()
    overlap = copy.deepcopy(manifest)
    overlap["partition"][2]["columns"][0] = 0
    changed = copy.deepcopy(messages)
    changed[1]["columns"] = [2, 5, 8]
    return {
        "missing_manifest_column": reject(lambda: core.validate_manifest(missing)),
        "overlap_manifest_column": reject(lambda: core.validate_manifest(overlap)),
        "actual_message_columns": reject(lambda: core.merge(manifest, changed)),
    }


def label_owner_integrity():
    manifest, messages, _, _ = standard_case()
    missing = copy.deepcopy(messages)
    missing[0]["rows"][0]["label"] = None
    duplicated = copy.deepcopy(messages)
    duplicated[1]["rows"][0]["label"] = copy.deepcopy(messages[0]["rows"][0]["label"])
    return {"missing_owner": reject(lambda: core.merge(manifest, missing)),
            "non_owner_claim": reject(lambda: core.merge(manifest, duplicated))}


def empty_nonfinite_bounded_domain():
    manifest, messages, _, _ = standard_case()
    empty = copy.deepcopy(manifest)
    empty["partition"][0]["columns"] = []
    one = copy.deepcopy(manifest)
    one.update(vocabulary_size=1, labels=[0, 0, 0], partition=[{"shard_id": 0, "columns": [0]}])
    too_many_rows = copy.deepcopy(manifest)
    too_many_rows["row_ids"] = list(range(17))
    too_many_rows["labels"] = [0] * 17
    too_many_tokens = copy.deepcopy(manifest)
    too_many_tokens["vocabulary_size"] = 50305
    output = {
        "empty_shard": reject(lambda: core.validate_manifest(empty)),
        "vocabulary_one": reject(lambda: core.validate_manifest(one)),
        "row_cap": reject(lambda: core.validate_manifest(too_many_rows)),
        "vocabulary_cap": reject(lambda: core.validate_manifest(too_many_tokens)),
    }
    for name, value in (("nan", float("nan")), ("positive_infinity", float("inf")),
                        ("negative_infinity", -float("inf")), ("logit_domain", 1000001.)):
        bad = struct.pack("<3d", value, 0., 0.)
        good = struct.pack("<3d", 0., 0., 0.)
        output[name] = reject(lambda bad=bad: core.summarize(manifest, 0, [0], bad, good))
    return output


def unequal_local_kl_negative_control():
    case = make_case([[0., 0., 0., 0., 0.]], [[4., 0., 0., 0., 0.]],
                     [[0], [1, 2, 3, 4]], [0], name="unequal-local-kl-control")
    result = checked_case(case)
    manifest, messages, _, _ = case
    local_kl = []
    for message in messages:
        row = message["rows"][0]
        z0 = row["parent"]["maximum"] + math.log(row["parent"]["scaled_sum"])
        z1 = row["candidate"]["maximum"] + math.log(row["candidate"]["scaled_sum"])
        local_expected = row["parent_scaled_delta_sum"] / row["parent"]["scaled_sum"]
        local_kl.append(z1-z0-local_expected)
    naive = math.fsum(local_kl) / len(local_kl)
    full = result["merged"]["rows"][0]["kl_parent_candidate"]
    if local_kl != [0., 0.] or not full > 1.5 or not abs(full-naive) > 1.5:
        raise AssertionError("predeclared unequal-width local-KL failure")
    result["negative_control"] = {"shard_widths": [1, 4], "local_kl": local_kl,
                                  "naive_mean_local_kl": naive, "full_vocabulary_kl": full,
                                  "required_gap": 1.5}
    return result


def whole_job_payload_caps():
    with tempfile.TemporaryDirectory(prefix="vocab-payload-tiny-") as temporary:
        path = Path(temporary)
        (path/"source.py").write_bytes(b"synthetic source\n")
        (path/"hidden.bin").write_bytes(b"\x00" * 32)
        (path/"extra-input.json").write_bytes(b"{}")
        admitted = core.account_job_payload(path)
        if admitted["input_bytes"] != 51 or len(admitted["files"]) != 3:
            raise AssertionError("all job files, including source and extra input, must count")
    with tempfile.TemporaryDirectory(prefix="vocab-payload-file-cap-") as temporary:
        path = Path(temporary)
        with (path/"oversized.bin").open("wb") as stream:
            stream.truncate(core.MAX_FILE_BYTES + 1)
        file_rejection = reject(lambda: core.account_job_payload(path))
    with tempfile.TemporaryDirectory(prefix="vocab-payload-job-cap-") as temporary:
        path = Path(temporary)
        for index in range(3):
            with (path/("part"+str(index)+".bin")).open("wb") as stream:
                stream.truncate(3 * 1024 * 1024)
        aggregate_rejection = reject(lambda: core.account_job_payload(path))
    head_total = 50304 * 128 * 4
    shard_raw = head_total // 4
    shard_npy = shard_raw + 2 * 128
    dense_residual = 40 * (50304 // 4) * 4
    budget = {
        "head_raw_total_bytes": head_total, "formal_worker_jobs": 4,
        "head_raw_per_job_bytes": shard_raw, "raw_bytes_per_half_file": shard_raw // 2,
        "planned_npy_header_bytes_per_file": 128,
        "planned_head_two_npy_bytes_per_job": shard_npy,
        "remaining_job_input_bytes_after_head": core.MAX_JOB_INPUT_BYTES-shard_npy,
        "dense_40_row_f32_residual_bytes_per_shard": dense_residual,
        "dense_residual_already_exceeds_remaining": dense_residual > core.MAX_JOB_INPUT_BYTES-shard_npy,
        "actual_physical_jobs_executed": 0,
        "physical_payload_admission": "not attempted; metadata/header estimates do not replace actual file accounting",
    }
    if not budget["dense_residual_already_exceeds_remaining"]:
        raise AssertionError("predeclared complete-job resource limitation")
    return {"tiny_payload": admitted, "file_cap": file_rejection,
            "whole_job_cap": aggregate_rejection, "planned_head_accounting": budget}


def run_suite():
    results = []
    for name in GROUPS:
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            observation = globals()[name]()
            result = {"name": name, "status": "passed", "observation": observation}
        except Exception as exc:
            result = {"name": name, "status": "failed", "exception": type(exc).__name__,
                      "message": str(exc), "traceback": traceback.format_exc()}
        result["wall_seconds"] = time.perf_counter()-wall
        result["cpu_seconds"] = time.process_time()-cpu
        results.append(result)
    return {"groups": results, "group_count": len(results),
            "passed": sum(item["status"] == "passed" for item in results),
            "failed": sum(item["status"] == "failed" for item in results),
            "real_model_loads": 0, "real_hidden_captures_loaded": 0,
            "physical_jobs_executed": 0, "training_performed": False}
