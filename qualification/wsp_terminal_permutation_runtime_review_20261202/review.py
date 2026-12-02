"""Independent artifact-only review of the completed fixed131 native qualification.
No subprocess, model invocation, training, candidate search, or raw-law evaluation.
"""
from time import monotonic, process_time
START, CPU0 = monotonic(), process_time()
import hashlib
import json
import math
import os
from pathlib import Path
from fractions import Fraction as F
import stat
import struct
import sys

PINS = {
    "RESULT.json": "c21ab95b73bf096faf04162014795e7b1a84bdea8285db4dcf44a66900208368",
    "MANIFEST.json": "57435e7f0696cdc0aea5784ff65f40ec432c746fcd23e7edb1f2c047c6c8c7e6",
    "native/GUARD.json": "85fe1ada5250f0315cfeed80e509dcd728d46f8cbaae3ba1eeaedb5bb516bcee",
    "native/PROGRAM_CREATE.json": "49bb69cad9e88fda1d6262b25d9c77ef503255b4f0f69ca76f33b3ff49836065",
    "native/PROGRAM_REUSE.json": "ed603ed499b373f2270224b37a91ced03de0672e2409aa1a4e87ae2ff40264cc",
}
PROTOCOL_SHA = "0771b354bde3d9863b0b8b6aca04cd1ed3663e36cd274066c6e7386ba0ab035a"
SEAL_SHA = "c17640a94267e4d3e1c81fa3777bc5fa3517f7b31b7a8c9411bc8f86ab6861d3"

def budget():
    assert monotonic() - START <= 120, "artifact-only review wall budget"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out = {}
    for key, value in pairs:
        assert key not in out, "duplicate JSON key"
        out[key] = value
    return out

def loads(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def stable_read(path, limit=8 * 1024 * 1024):
    budget()
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert 0 <= before.st_size <= limit
        data = bytearray()
        while True:
            block = os.read(descriptor, 1024 * 1024)
            if not block:
                break
            budget()
            data.extend(block)
            assert len(data) <= limit
        after = os.fstat(descriptor)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        assert all(getattr(before, field) == getattr(after, field) for field in fields)
        assert len(data) == before.st_size
        return bytes(data), before
    finally:
        os.close(descriptor)

def sha_file(path, expected_bytes):
    budget()
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size == expected_bytes
        hasher = hashlib.sha256()
        seen = 0
        while True:
            block = os.read(descriptor, 1024 * 1024)
            if not block:
                break
            budget()
            hasher.update(block)
            seen += len(block)
        after = os.fstat(descriptor)
        assert seen == expected_bytes
        assert all(getattr(before, field) == getattr(after, field)
                   for field in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
        return hasher.hexdigest()
    finally:
        os.close(descriptor)

def json_file(path, wanted=None):
    raw, metadata = stable_read(path)
    if wanted is not None:
        assert digest(raw) == wanted, str(path)
    return loads(raw), raw, metadata

def private_dir(path):
    metadata = path.lstat()
    assert stat.S_ISDIR(metadata.st_mode) and not path.is_symlink()
    assert metadata.st_uid == os.geteuid() and stat.S_IMODE(metadata.st_mode) == 0o700

def check_enclosure(public, exact):
    assert len(public) == len(exact) == 2
    assert F(public[0]) <= exact[0] <= exact[1] <= F(public[1])

def mean(bands):
    return tuple(sum((pair[side] for pair in bands), F(0)) / len(bands) for side in (0, 1))

def main(root):
    os.umask(0o077)
    out = root / "runtime_independent_review_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    execution = root / "execution_v1"
    protocol, _, _ = json_file(root / "PROTOCOL.json", PROTOCOL_SHA)
    result, _, _ = json_file(execution / "RESULT.json", PINS["RESULT.json"])
    manifest, _, _ = json_file(execution / "MANIFEST.json", PINS["MANIFEST.json"])
    _, seal_raw, _ = json_file(root / "SOURCE_SEAL.json", SEAL_SHA)
    assert result["source_seal_sha256"] == digest(seal_raw)
    assert result["actual_requests"] == 131
    assert result["state_coverage_complete"] is True
    assert result["native_states"] == result["matched_states"] == 59256
    assert result["strict_native08_word_parity"] is True
    assert result["native08_baseline_action_parity"] is True
    assert not result["source_changes"] and not result["runtime_changes"] and not result["input_changes"]
    total = 0
    for name, item in manifest.items():
        relative = Path(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        total += item["bytes"]
        assert total <= 1024 * 1024 * 1024
        assert sha_file(execution / relative, item["bytes"]) == item["sha256"], name
    actual = {str(path.relative_to(execution)) for path in execution.rglob("*") if path.is_file()}
    assert actual == set(manifest) | {"MANIFEST.json"}

    calls = {}
    labels = ["PROGRAM_CREATE", "PROGRAM_REUSE"] + [f"world_{ordinal:03}" for ordinal in range(128)] + ["GUARD"]
    attempts, _, _ = json_file(execution / "ATTEMPTS.json")
    assert len(attempts) == 131
    for ordinal, label in enumerate(labels, 1):
        record, _, _ = json_file(execution / "native" / (label + ".RECEIPT.json"))
        intent, _, _ = json_file(execution / "native" / (label + ".REQUESTED.json"))
        assert record == attempts[ordinal - 1]
        assert record["returncode"] == 0 and record["error"] is None
        assert not record["repeated_attempt"] and not record["process_cleanup_unresolved"]
        assert intent["ordinal"] == ordinal and intent["label"] == record["label"] == label
        assert record["binary_sha256"] == intent["binary_sha256"] == protocol["binary_sha256"]
        assert record["source_seal_sha256"] == intent["source_seal_sha256"] == SEAL_SHA
        assert intent["start_new_session"] is True and intent["completion_claimed"] is False
        request = Path(intent["command"][2])
        assert request.parent == root / "inputs"
        raw, _ = stable_read(request)
        assert digest(raw) == intent["request_sha256"] == record["request_sha256"]
        assert manifest[f"native/{label}.json"]["sha256"] == record["stdout_sha256"]
        assert manifest[f"native/{label}.stderr"]["sha256"] == record["stderr_sha256"]
        assert record["stderr_bytes"] == 0
        if label in ("PROGRAM_CREATE", "PROGRAM_REUSE", "GUARD"):
            calls[label], _, _ = json_file(execution / "native" / (label + ".json"), PINS["native/" + label + ".json"])

    first, reuse, guard = (calls[name] for name in ("PROGRAM_CREATE", "PROGRAM_REUSE", "GUARD"))
    base, _ = stable_read(root / "inputs/base4324.safetensors")
    checkpoint, checkpoint_raw, _ = json_file(root / "inputs/original_checkpoint.json", protocol["inputs"]["checkpoint_sha256"])
    assert digest(base) == protocol["inputs"]["base_sha256"]
    network = checkpoint["network"]
    words = [x for row in network["w1"] for x in row] + network["b1"]
    words += [x for row in network["w2"] for x in row] + network["b2"]
    assert len(words) == 4324 and all(math.isfinite(x) for x in words)
    payload = struct.pack("<4324d", *words)
    header_length = struct.unpack("<Q", base[:8])[0]
    assert base[8 + header_length:] == payload
    header = loads(base[8:8 + header_length])
    assert header["network.f64"] == {"dtype": "F64", "shape": [4324], "data_offsets": [0, 34592]}
    assert header["__metadata__"]["original_checkpoint_json"].encode() == checkpoint_raw

    owner_records = []
    store = execution / "runtime_state/weight-program-artifacts-v1"
    private_dir(store)
    ids = [first["baseline_program_artifact_id"], first["candidate_program_artifact_id"]]
    assert len(set(ids)) == 2 and sorted(path.name for path in store.iterdir()) == sorted(ids)
    for index, kind in enumerate(("restoration", "candidate")):
        record = first[kind]
        assert record == reuse[kind] == guard[kind]
        model_path, manifest_path = Path(record["artifact_path"]), Path(record["manifest_path"])
        assert model_path.parent == manifest_path.parent == store / ids[index]
        private_dir(model_path.parent)
        assert sorted(path.name for path in model_path.parent.iterdir()) == ["manifest.json", "model.safetensors"]
        model, model_meta = stable_read(model_path)
        artifact, artifact_raw, meta = json_file(manifest_path)
        for item in (model_meta, meta):
            assert item.st_uid == os.geteuid() and stat.S_IMODE(item.st_mode) == 0o600
        assert model == base and digest(model) == record["model_sha256"] == protocol["inputs"]["base_sha256"]
        canonical = dict(artifact)
        assert canonical.pop("artifact_id") == ids[index] == record["artifact_id"]
        raw = json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        assert "wsp1_" + digest(b"hepta.compiled-structural-program-manifest.v1\0" + raw) == ids[index]
        assert artifact["operator_implementation_sha256"] == protocol["implementation_sha256"]
        assert artifact["creator_implementation_sha256"] == protocol["creator_implementation_sha256"]
        assert artifact["base_sha256"] == artifact["model_sha256"] == digest(base)
        assert artifact["checkpoint_sha256"] == digest(checkpoint_raw)
        assert artifact["network_payload_sha256"] == digest(payload)
        assert artifact["byte_length"] == len(model)
        assert artifact["network_words"] == 4324 and artifact["changed_network_words"] == 0
        assert artifact["restoration_artifact_id"] == (None if index == 0 else ids[0])
        owner_records.append({"kind": kind, "complete_bytes_equal": True, "private_mode_verified": True,
                              "canonical_id_verified": True, "manifest_sha256": digest(artifact_raw)})
    assert first["baseline_reused"] is first["candidate_reused"] is False
    assert reuse["baseline_reused"] is reuse["candidate_reused"] is True
    for item in (first, reuse):
        assert item["model_forward_calls"] == 0 and item["behavior_evaluated"] is False
        assert item["active_model_pointer_changed"] is False
    assert guard["accepted"] is True and guard["operation"] == "roundtrip"
    assert guard["implementation_sha256"] == protocol["implementation_sha256"]
    assert guard["changed_network_words"] == 0 and guard["tensor_patch_used"] is False
    assert guard["original_model_bytes_preserved"] is True
    assert guard["program_restoration_artifact_verified"] is True
    assert guard["active_model_pointer_changed"] is False and guard["artifacts_published"] is False

    quality = guard["quality"]
    rows = quality["worlds"]
    assert len(rows) == 128 and quality["complete_requested_cohort_evaluated"] is True
    assert quality["all_state_gross_noninferiority"] is True
    assert quality["inference_cost_independently_calibrated"] is False
    assert quality["all_state_net_noninferiority_claimed"] is False
    assert sum(row["states_enumerated"] for row in rows) == 59256
    assert sum(row["changed_actions"] for row in rows) == 4477
    assert sum(row["actual_policy_endpoint_calls"] for row in rows) == 46107
    assert sum(row["actual_verifier_endpoint_calls"] for row in rows) == 59256
    roots = []
    for ordinal, row in enumerate(rows):
        assert row["accepted"] is True and row["all_state_gross_noninferiority"] is True
        assert row["certified_negative_states"] == row["unresolved_states"] == 0
        assert row["changed_stop_or_continuation_actions"] == 0
        assert row["changed_network_words"] == row["native_additional_head_calls"] == 0
        assert row["shared_endpoint_reuse_count"] == 0
        pair = (F(row["root_gross_gain"]["lo"]), F(row["root_gross_gain"]["hi"]))
        assert F(0) <= pair[0] <= pair[1]
        roots.append(pair)
        joint = result["quality"]["joint_root_checks"][ordinal]
        assert joint["world"] == ordinal
        assert max(pair[0], F(joint["intersection"][0])) <= min(pair[1], F(joint["intersection"][1]))
    zero_roots = sum(pair == (F(0), F(0)) for pair in roots)
    assert zero_roots == 96
    native_mean = quality["uniform_cohort_mean_gross_gain"]
    check_enclosure([native_mean["lo"], native_mean["hi"]], mean(roots))
    for cohort, lo, hi in zip(result["quality"]["cohorts"], (0, 64, 0), (64, 128, 128), strict=True):
        check_enclosure(cohort["mean_gross_gain"], mean(roots[lo:hi]))
        assert cohort["native_exact_zero_root_intervals"] == sum(pair == (F(0), F(0)) for pair in roots[lo:hi])

    comparisons, _, _ = json_file(execution / "WORLD_COMPARISONS.private.json")
    assert len(comparisons) == 128
    witnesses = []
    for comparison in comparisons:
        name = Path(comparison["root_exact_witness"])
        assert not name.is_absolute() and ".." not in name.parts
        witness, _, _ = json_file(execution / "comparisons" / name)
        witnesses.append(witness)
    frontier = result["conditional_NDU_frontier"]
    for cohort, lo, hi in zip(frontier["cohorts"], (0, 64, 0), (64, 128, 128), strict=True):
        for exact_key, public_key in (("gross_delta", "mean_gross_gain"),
            ("decision_checks", "mean_decision_checks"), ("policy_endpoint_calls", "mean_policy_endpoint_calls"),
            ("word_swaps", "mean_word_swaps"), ("restricted_oracle_gap", "mean_restricted_oracle_gap")):
            exact = mean([tuple(F(x) for x in row[exact_key]) for row in witnesses[lo:hi]])
            check_enclosure(cohort[public_key], exact)
        slack = mean([tuple(F(x) for x in row["gross_delta"]) for row in witnesses[lo:hi]])[0] - F(protocol["minimum_net_gain"])
        assert F(cohort["gross_lower_minus_threshold"]) <= slack
    assert not frontier["inference_cost_calibrated"] and not frontier["all_state_net_noninferiority_claimed"]
    assert all(row["all_eligible_terminal_bands_decisive"] is True for row in comparisons)
    review = {
        "schema": "hepta.terminal-permutation.independent-artifact-review.v1", "status": "PASS",
        "input_pins": PINS, "protocol_sha256": PROTOCOL_SHA, "source_seal_sha256": SEAL_SHA,
        "complete_execution_manifest_members_verified": len(manifest), "verified_bytes": total,
        "all131_intent_receipt_output_bindings_verified": True,
        "owner": owner_records, "original4324_complete_container_and_words_preserved": True,
        "native_guard_full128_root_values_and_aggregate_intervals_verified": True,
        "exact_root_witness_aggregate_cost_frontiers_recomputed": True,
        "zero_gross_roots": zero_roots, "states": 59256, "terminal_swaps": 4477,
        "mean_gross_gain": native_mean,
        "scope": "Artifact-only independent readback, full manifest hashing, canonical owner ID/full bytes, raw native guard and exact saved root-witness arithmetic. No second neural or full state-DP recomputation.",
        "new_handler_calls": 0, "new_model_forwards": 0, "new_solver_calls": 0,
        "production_activation_or_active_pointer_rollback_claimed": False,
        "actual_NDU_prices_calibrated": False, "all_state_net_noninferiority_claimed": False,
        "cpu_seconds": process_time() - CPU0, "wall_seconds": monotonic() - START,
        "timing_scope": "After timer import, before other stdlib imports; interpreter startup and final report serialization excluded",
    }
    raw = (json.dumps(review, indent=2, allow_nan=False) + "\n").encode()
    with (out / "REVIEW.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"status": "PASS", "sha256": digest(raw), "bytes": len(raw),
                      "members": len(manifest), "cpu_seconds": review["cpu_seconds"],
                      "wall_seconds": review["wall_seconds"]}))

if __name__ == "__main__":
    assert len(sys.argv) == 2
    main(Path(sys.argv[1]).resolve(strict=True))
