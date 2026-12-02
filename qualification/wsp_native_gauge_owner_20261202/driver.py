"""Frozen actual-container qualification for the independent native-neutral owner.

Three native handler requests only: creator, identical creator reuse, one owned
normalized roundtrip on the preselected ordinal78. This does not requalify128.
"""
from fractions import Fraction
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import math
import os
import re
import resource
import stat
import struct
import subprocess
import time
import traceback

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "native_confidence_gauge_v1"
WALL0, CPU0 = time.monotonic(), time.process_time()
CREATE_PROFILE = "hepta.confidence-gauge.canonical-neutral-owner.v1"
OWNED_PROFILE = "hepta.joint-renewal.confidence-gauge.owned-normalized-policy-delta-guard.v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected, max_bytes=None):
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    raw = path.read_bytes()
    after = path.lstat()
    assert (info.st_ino, info.st_dev, info.st_size, info.st_mtime_ns) == (
        after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns)
    assert max_bytes is None or len(raw) <= max_bytes
    assert sha(raw) == expected, str(path)
    return raw


def write(path, value):
    raw = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def json_words(value):
    if isinstance(value, float):
        assert math.isfinite(value)
        return ("f64", struct.pack("<d", value))
    if isinstance(value, list):
        return ("list", tuple(json_words(x) for x in value))
    if isinstance(value, dict):
        return ("object", tuple((k, json_words(value[k])) for k in sorted(value)))
    return (type(value).__name__, value)


def private_file(path):
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
    assert info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600
    return {"path": str(path), "mode": "0600", "nlink": 1, "uid": info.st_uid,
            "bytes": info.st_size, "sha256": sha(path.read_bytes())}


def private_directory(path):
    info = path.lstat()
    assert stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
    assert stat.S_IMODE(info.st_mode) == 0o700
    return {"path": str(path), "mode": "0700", "uid": info.st_uid}


def tensor(raw, name, words):
    length = struct.unpack("<Q", raw[:8])[0]
    assert length <= 1024 * 1024
    header = json.loads(raw[8:8 + length])
    item = header[name]
    assert item == {"dtype": "F64", "shape": [words], "data_offsets": [0, 8 * words]}
    payload = raw[8 + length:]
    assert len(payload) == 8 * words
    return header, payload


def main(expected_seal):
    os.umask(0o077)
    assert ctypes.CDLL(None).fegetround() == 0
    seal = json.loads(pinned(ROOT / "SOURCE_SEAL.json", expected_seal, 65536))
    for name, digest in seal["files"].items():
        assert Path(name).name == name
        pinned(ROOT / name, digest)
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    assert protocol["maximum_handler_calls"] == 3
    assert protocol["maximum_actual_roundtrips"] == 1
    assert protocol["ordinal"] == 78 and protocol["expected_states"] == 345
    runtime = json.loads(pinned(Path(protocol["runtime_receipt"]), protocol["runtime_receipt_sha256"], 65536))
    binary = Path(runtime["binary"])
    binary_raw = pinned(binary, protocol["binary_sha256"])
    assert len(binary_raw) == protocol["binary_bytes"]
    del binary_raw
    assert runtime["source_commit"] == protocol["runtime_source_commit"]
    assert runtime["source_tree"] == protocol["runtime_source_tree"]
    assert runtime["identities"] == protocol["identities"]
    for item in runtime["libraries"]:
        pinned(Path(item["path"]), item["sha256"])
    old_request = json.loads(pinned(OLD / "inputs/ROUNDTRIP.request.json",
                                   protocol["old_roundtrip_request_sha256"], 3 * 1024 * 1024))
    old_result = json.loads(pinned(OLD / "execution_v1/native/ROUNDTRIP.json",
                                  protocol["old_roundtrip_result_sha256"], 3 * 1024 * 1024))
    params = old_request["params"]
    assert old_request["kind"] == "guard" and params["operation"] == "roundtrip"
    assert len(params["worlds"]) == 128 and old_result["quality"]["worlds_checked"] == 128
    positives = [i for i, row in enumerate(old_result["quality"]["worlds"])
                 if row["root_gross_gain"]["lo"] > 0]
    assert positives == [78, 80, 94] and protocol["ordinal"] == min(positives)
    selected = params["worlds"][protocol["ordinal"]]
    expected_quality = old_result["quality"]["worlds"][protocol["ordinal"]]
    assert selected["expected_public_sha256"] == protocol["public_sha256"] == expected_quality["public_sha256"]
    assert params["maximum_update_l2_norm"] == 0.5
    assert params["declared_edit_cost"] == 0 and params["minimum_net_gain"] == 2**-20
    base = Path(params["base_path"])
    assert base == OLD / "inputs/base4324.safetensors"
    base_raw = pinned(base, params["expected_base_sha256"], 3 * 1024 * 1024)
    neutral = Path(params["path"])
    assert neutral == OLD / "inputs/neutral4373.safetensors"
    neutral_raw = pinned(neutral, protocol["neutral_sha256"], 3 * 1024 * 1024)
    expected_candidate_raw = pinned(Path(old_result["candidate"]["artifact_path"]),
                                    protocol["candidate_sha256"], 3 * 1024 * 1024)
    _, original_payload = tensor(base_raw, "network.f64", 4324)
    _, neutral_payload = tensor(neutral_raw, "network.gauge.f64", 4373)
    _, candidate_payload = tensor(expected_candidate_raw, "network.gauge.f64", 4373)
    assert neutral_payload[:4324 * 8] == candidate_payload[:4324 * 8] == original_payload
    assert neutral_payload[4324 * 8:] == original_payload[4272 * 8:4320 * 8] + original_payload[4323 * 8:4324 * 8]
    changed = sum(neutral_payload[i:i + 8] != candidate_payload[i:i + 8]
                  for i in range(4324 * 8, 4373 * 8, 8))
    assert changed == 28
    displacement = sum((Fraction(struct.unpack("<d", candidate_payload[i:i + 8])[0])
                        - Fraction(struct.unpack("<d", neutral_payload[i:i + 8])[0]))**2
                       for i in range(4324 * 8, 4373 * 8, 8))
    assert displacement <= Fraction(1, 4)
    out = ROOT / "execution_v1"
    out.mkdir(exist_ok=False)
    requests = out / "requests"
    requests.mkdir()
    native = out / "native"
    native.mkdir()
    state = out / "runtime_state"
    config = json.loads(pinned(OLD / "inputs/RUNTIME_CONFIG.json",
                              protocol["old_runtime_config_sha256"], 65536))
    assert config["controller_workspace_roots"] == [str(OLD / "inputs")]
    config["state_dir"] = str(state)
    write(requests / "RUNTIME_CONFIG.json", config)
    attempts, outputs = [], {}
    phase = "native_creator"
    final = None
    create_fields = ("base_path", "expected_base_sha256", "checkpoint_json", "expected_checkpoint_sha256")
    create = {key: params[key] for key in create_fields}
    create.update({"profile": CREATE_PROFILE,
                   "expected_implementation_sha256": protocol["identities"]["--creator-implementation-sha256"]})
    request_pins = [write(requests / "CREATE.request.json", {"kind": "neutral_create", "params": create})]
    write(out / "EXECUTION_INTENT.json", {
        "source_commit": seal["commit"], "source_seal_sha256": expected_seal,
        "runtime_source_commit": protocol["runtime_source_commit"],
        "binary_sha256": protocol["binary_sha256"], "maximum_handler_calls": 3,
        "maximum_actual_roundtrips": 1, "ordinal": 78, "states": 345,
        "historical_expected_changed": False, "whole128_requalified": False,
        "active_model_pointer_changes": 0, "gradient_or_fit_calls": 0})

    def invoke(label, request):
        assert len(attempts) < 3 and time.monotonic() - WALL0 < 300
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.monotonic()
        stdout_path, stderr_path = native / (label + ".json"), native / (label + ".stderr")
        env = dict(os.environ)
        for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT"):
            env.pop(key, None)
        returncode, error = None, None
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                completed = subprocess.run([str(binary), str(requests / "RUNTIME_CONFIG.json"), str(request)],
                                           stdout=stdout, stderr=stderr, env=env, timeout=120)
                returncode = completed.returncode
        except BaseException as exc:
            error = {"kind": type(exc).__name__, "message": str(exc)}
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = {"label": label, "returncode": returncode, "error": error,
                  "request_sha256": sha(request.read_bytes()), "binary_sha256": protocol["binary_sha256"],
                  "cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                  "wall_seconds": time.monotonic() - started, "repeated_scientific_attempt": False,
                  "intentional_creator_idempotence_probe": label == "CREATE_REUSE",
                  "stdout_bytes": stdout_path.stat().st_size, "stdout_sha256": sha(stdout_path.read_bytes()),
                  "stderr_bytes": stderr_path.stat().st_size, "stderr_sha256": sha(stderr_path.read_bytes())}
        attempts.append(result)
        write(native / (label + ".RECEIPT.json"), result)
        assert returncode == 0, "native handler failed or became uncertain"
        assert stdout_path.stat().st_size <= 3 * 1024 * 1024
        value = json.loads(stdout_path.read_bytes())
        outputs[label] = value
        return value

    try:
        first = invoke("CREATE", requests / "CREATE.request.json")
        assert first["native_construction"] and first["model_forward_calls"] == 0 and not first["reused"]
        assert first["original_words"] == 4324 and first["neutral_words"] == 4373
        assert first["mutable_tail_words"] == 49
        assert first["neutral_sha256"] == protocol["neutral_sha256"] and first["byte_length"] == len(neutral_raw)
        assert first["profile"] == CREATE_PROFILE
        assert first["implementation_sha256"] == create["expected_implementation_sha256"]
        assert re.fullmatch(r"wgn1_[0-9a-f]{64}", first["neutral_artifact_id"])
        own_directory = state / "weight-neutral-artifacts-v1" / first["neutral_artifact_id"]
        own_model = own_directory / "model.safetensors"
        assert Path(first["neutral_path"]) == own_model
        assert own_model.read_bytes() == neutral_raw
        assert sorted(p.name for p in own_directory.iterdir()) == ["manifest.json", "model.safetensors"]
        owned_metadata = {"root": private_directory(own_directory.parent),
                          "directory": private_directory(own_directory),
                          "model": private_file(own_model),
                          "manifest": private_file(own_directory / "manifest.json")}
        manifest = json.loads((own_directory / "manifest.json").read_bytes())
        assert manifest["artifact_id"] == first["neutral_artifact_id"]
        without_id = {k: v for k, v in manifest.items() if k != "artifact_id"}
        encoded_id = json.dumps(without_id, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        assert "wgn1_" + sha(b"hepta.canonical-neutral-manifest-id.v1\0" + encoded_id) == first["neutral_artifact_id"]
        assert manifest["base_path"] == str(base) and manifest["base_sha256"] == params["expected_base_sha256"]
        assert manifest["checkpoint_sha256"] == params["expected_checkpoint_sha256"]
        assert manifest["creator_implementation_sha256"] == create["expected_implementation_sha256"]
        assert manifest["neutral_sha256"] == protocol["neutral_sha256"]
        phase = "idempotent_native_creator_reuse"
        second = invoke("CREATE_REUSE", requests / "CREATE.request.json")
        assert second["reused"] and second["model_forward_calls"] == 0
        assert {k: v for k, v in first.items() if k != "reused"} == {k: v for k, v in second.items() if k != "reused"}
        assert own_model.read_bytes() == neutral_raw
        assert len(list(own_directory.parent.iterdir())) == 1
        assert not (state / "weight-artifacts-v1").exists()
        write(out / "CREATOR_ZERO_FORWARD_QUALIFICATION.json", {
            "native_complete_container_equal_to_frozen_external_builder": True,
            "original4324_payload_equal": True, "tail49_copies_old_B": True,
            "idempotence_receipts_equal_except_reused": True, "deterministic_id_independently_derived": True,
            "model_forward_calls": 0, "source_base_preserved": base.read_bytes() == base_raw,
            "source_neutral_preserved": neutral.read_bytes() == neutral_raw,
            "metadata": owned_metadata})
        phase = "single_world_owned_roundtrip"
        remove = {"path", "expected_sha256"}
        owned = {key: value for key, value in params.items() if key not in remove}
        owned.update({"profile": OWNED_PROFILE,
                      "expected_implementation_sha256": protocol["identities"]["--owned-implementation-sha256"],
                      "neutral_artifact_id": first["neutral_artifact_id"], "worlds": [selected]})
        request_pins.append(write(requests / "OWNED_GUARD.request.json", {"kind": "owned_guard", "params": owned}))
        result = invoke("OWNED_ROUNDTRIP", requests / "OWNED_GUARD.request.json")
        assert result["profile"] == OWNED_PROFILE and result["implementation_sha256"] == owned["expected_implementation_sha256"]
        assert result["neutral_artifact_id"] == first["neutral_artifact_id"] and result["native_neutral_owner_verified"]
        assert result["mathematical_source_sha256"] == protocol["mathematical_source_sha256"]
        assert result["accepted"] and not result["source_modified"] and not result["active_model_pointer_changed"]
        assert not result["production_activation_supported"] and not result["production_eligible"]
        assert not result["all_state_net_noninferiority_claimed"] and not result["inference_cost_independently_calibrated"]
        inner = result["result"]
        assert inner["accepted"] and inner["operation"] == "roundtrip"
        assert inner["restored_neutral_bytes"] and inner["original_base_preserved"]
        assert inner["derived_patch"]["changed_words"] == changed
        quality = inner["quality"]
        assert quality["accepted"] and quality["complete_requested_cohort_evaluated"] and quality["all_state_gross_noninferiority"]
        assert quality["worlds_checked"] == 1 and quality["states_enumerated"] == 345 and len(quality["worlds"]) == 1
        exact_quality = json_words(quality["worlds"][0]) == json_words(expected_quality)
        assert exact_quality, "one-world original08 quality row differs, including represented float words"
        artifact_metadata = {}
        for name, expected, kind in (("candidate", expected_candidate_raw, "patch"),
                                     ("restoration", neutral_raw, "restore")):
            receipt = inner[name]
            path = Path(receipt["artifact_path"])
            assert path == state / "weight-artifacts-v1" / receipt["artifact_id"] / "model.safetensors"
            assert receipt["kind"] == kind and path.read_bytes() == expected
            assert receipt["sha256"] == sha(expected) and receipt["byte_length"] == len(expected)
            artifact_metadata[name] = {"directory": private_directory(path.parent),
                                       "model": private_file(path), "receipt": receipt}
        assert len(list((state / "weight-artifacts-v1").iterdir())) == 2
        assert own_model.read_bytes() == neutral_raw and base.read_bytes() == base_raw and neutral.read_bytes() == neutral_raw
        for item in request_pins:
            pinned(Path(item["path"]), item["sha256"])
        for item in runtime["libraries"]:
            pinned(Path(item["path"]), item["sha256"])
        pinned(binary, protocol["binary_sha256"])
        final = {"status": "NATIVE_OWNER_AND_SINGLE_WORLD_ROUNDTRIP_QUALIFIED",
                 "native_creator_qualified_with_actual_checkpoint": True, "creator_model_forward_calls": 0,
                 "creator_idempotence_qualified": True, "single_world_ordinal": 78,
                 "single_world_states": 345, "one_world_quality_row_word_equal_to_original08": exact_quality,
                 "original08_whole128_science_evidence_replaced": False, "owner_whole128_science_requalified": False,
                 "owned_complete_neutral_preserved": True, "workspace_base4324_preserved": True,
                 "workspace_neutral4373_preserved": True, "exact_changed_tail_words": 28,
                 "tail_squared_l2_exact": str(displacement), "tail_l2_radius": 0.5,
                 "creator_metadata": owned_metadata, "artifacts": artifact_metadata, "quality": quality,
                 "production_active_pointer_changed": False, "production_rollback_qualified": False,
                 "process_crash_recovery_qualified": False, "NDU_inference_cost_calibrated": False,
                 "all_state_net_noninferiority_claimed": False, "gradient_or_fit_calls": 0}
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "phase": phase,
                 "error": traceback.format_exc(), "scientific_retry": False,
                 "native_creator_qualified_with_actual_checkpoint": (out / "CREATOR_ZERO_FORWARD_QUALIFICATION.json").exists(),
                 "production_active_pointer_changed": False, "production_rollback_qualified": False,
                 "partial_model_forward_work_not_assumed_zero": True}
    finally:
        write(out / "ATTEMPTS.json", attempts)
        final.update({"phase": phase, "actual_handler_calls": len(attempts),
                      "CPU_seconds": time.process_time() - CPU0 + sum(x["cpu_seconds"] for x in attempts),
                      "timing_scope": "Driver after stdlib imports plus native child rusage, before final RESULT/MANIFEST serialization; provider lifetime is separate.",
                      "wall_seconds": time.monotonic() - WALL0,
                      "source_seal_sha256": expected_seal, "source_commit": seal["commit"],
                      "runtime_source_commit": protocol["runtime_source_commit"],
                      "binary_sha256": protocol["binary_sha256"], "new_worlds": 0, "fresh512_accessed": False})
        write(out / "RESULT.json", final)
        manifest = {str(path.relative_to(out)): {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                    for path in sorted(out.rglob("*")) if path.is_file()}
        write(out / "MANIFEST.json", manifest)
        print(json.dumps({"status": final["status"], "phase": phase,
                          "actual_handler_calls": len(attempts), "CPU_seconds": final["CPU_seconds"],
                          "wall_seconds": final["wall_seconds"]}), flush=True)

    if final["status"] != "NATIVE_OWNER_AND_SINGLE_WORLD_ROUNDTRIP_QUALIFIED":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-seal-sha256", required=True)
    arguments = parser.parse_args()
    assert re.fullmatch(r"[0-9a-f]{64}", arguments.expected_seal_sha256)
    main(arguments.expected_seal_sha256)
