"""Authenticated existing128 inputs for the compiled terminal-permutation profile."""
from pathlib import Path
import hashlib
import json
import math
import os
import struct
import ctypes
import platform
import sys

PROFILE = "hepta.joint-renewal.analytic-terminal-permutation.normalized-policy-delta-guard.v1"
CREATOR_PROFILE = "hepta.terminal-permutation.program-owner.v1"
ARITHMETIC = "hepta.terminal-score-word-permutation.nonnegative-delta.f64.v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, "duplicate JSON key"
        result[key] = value
    return result


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def write_bytes(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def pin(path, digest, size=None):
    raw = Path(path).read_bytes()
    assert sha(raw) == digest, str(path)
    if size is not None:
        assert len(raw) == size, str(path)
    return raw


def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def model_payload(model):
    network = model["network"]
    assert len(network["w1"]) == len(network["b1"]) == 48
    assert all(len(row) == 85 for row in network["w1"])
    assert len(network["w2"]) == len(network["b2"]) == 4
    assert all(len(row) == 48 for row in network["w2"])
    words = [x for row in network["w1"] for x in row] + network["b1"]
    words += [x for row in network["w2"] for x in row] + network["b2"]
    assert len(words) == 4324 and all(math.isfinite(x) for x in words)
    return struct.pack("<4324d", *words)


def prepare(root, out, protocol):
    old = Path(protocol["old_native_root"])
    inputs = root / "inputs"
    inputs.mkdir(exist_ok=False)
    runtime = loads(pin(root / "bin/BINARY_RUNTIME_RECEIPT.json",
                        protocol["runtime_receipt_sha256"]))
    assert runtime["schema"] == "hepta.terminal-permutation-binary-runtime.v1"
    assert runtime["source_commit"] == protocol["runtime_source_commit"]
    assert runtime["source_tree"] == protocol["runtime_source_tree"]
    assert runtime["binary_build_profile"] == protocol["binary_build_profile"] == "release"
    assert runtime["binary_sha256"] == protocol["binary_sha256"]
    assert runtime["binary_bytes"] == protocol["binary_bytes"]
    assert runtime["implementation_sha256"] == protocol["implementation_sha256"]
    assert runtime["creator_implementation_sha256"] == protocol["creator_implementation_sha256"]
    assert runtime["source_identity_receipt_sha256"] == protocol["source_identity_receipt_sha256"]
    assert runtime["official_artifact_id"] == protocol["official_artifact_id"]
    assert runtime["official_archive_sha256"] == protocol["official_archive_sha256"]
    assert runtime["new_model_forwards"] == runtime["new_research_handler_calls"] == 0
    binary = Path(runtime["binary"])
    assert str(binary) == protocol["binary_path"]
    assert binary.is_absolute() and binary.stat().st_size == protocol["binary_bytes"]
    assert file_sha(binary) == protocol["binary_sha256"]
    for item in runtime["libraries"]:
        pin(item["path"], item["sha256"], item["bytes"])
    assert platform.platform() == runtime["platform"]
    assert Path("/proc/sys/kernel/random/boot_id").read_text().strip() == runtime["kernel_boot_id"]
    loader_names = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")
    assert all(os.environ.get(name) is None for name in loader_names)
    assert runtime["loader_environment_variables_cleared"] == {name: False for name in loader_names}
    source_identity = loads(pin(root / "bin/SOURCE_IMPLEMENTATION_IDENTITY.json",
                               protocol["source_identity_receipt_sha256"]))
    assert source_identity["source_commit"] == runtime["source_commit"]
    assert source_identity["source_tree"] == runtime["source_tree"]
    assert source_identity["implementation_sha256"] == runtime["implementation_sha256"]
    assert source_identity["creator_implementation_sha256"] == runtime["creator_implementation_sha256"]
    assert len(source_identity["files"]) == 17
    environment = loads(pin(root / "bin/PYTHON_PLANNING_ENVIRONMENT.json",
                            protocol["python_environment_receipt_sha256"]))
    assert environment["passed"] is True
    assert environment["new_model_forwards"] == environment["new_research_handler_calls"] == 0
    assert environment["platform"] == runtime["platform"]
    assert environment["kernel_boot_id"] == runtime["kernel_boot_id"]
    assert environment["loader_environment"] == {name: None for name in loader_names}
    assert environment["python"]["version"] == sys.version
    assert str(Path(sys.executable).resolve()) == environment["python"]["resolved_path"]
    pin(environment["python"]["resolved_path"], environment["python"]["sha256"],
        environment["python"]["bytes"])
    pin(environment["numpy"]["package_file"], environment["numpy"]["package_file_sha256"])
    assert environment["numpy"]["version"] == protocol["resources"]["numpy"]
    assert environment["fegetround"] == ctypes.CDLL(None).fegetround() == 0
    feature_receipt = loads(pin(root / "bin/SERDE_FEATURE_RECEIPT.json",
                                protocol["serde_feature_receipt_sha256"]))
    assert feature_receipt["preserve_order_in_feature_tree"] is False
    assert feature_receipt["source_commit"] == protocol["serde_feature_source_commit"]
    assert feature_receipt["exit_code"] == 0
    assert feature_receipt["stdout_sha256"] == protocol["serde_feature_stdout_sha256"]
    assert feature_receipt["cargo_lock_sha256"] == runtime["cargo_lock_sha256"]
    pin(root / "bin/SERDE_FEATURE_TREE.stdout", protocol["serde_feature_stdout_sha256"])
    reuse = loads(pin(root / "bin/SERDE_FEATURE_REUSE_PROOF.json",
                      protocol["serde_feature_reuse_proof_sha256"]))
    assert reuse["schema"] == "hepta.terminal-permutation.serde-feature-explicit-reuse.v1"
    assert reuse["current_source_commit"] == runtime["source_commit"]
    assert reuse["current_source_tree"] == runtime["source_tree"]
    assert reuse["original_feature_source_commit"] == feature_receipt["source_commit"]
    assert reuse["original_feature_receipt_sha256"] == protocol["serde_feature_receipt_sha256"]
    assert reuse["original_feature_tree_sha256"] == protocol["serde_feature_stdout_sha256"]
    assert reuse["original_cargo_lock_sha256"] == runtime["cargo_lock_sha256"]
    assert reuse["original_command"] == feature_receipt["command"]
    assert reuse["current_build_command"] == runtime["build_command"]
    assert reuse["preserve_order_in_feature_tree"] is False
    assert reuse["original_receipt_retained_without_relabeling"] is True
    assert reuse["current_source_cargo_tree_execution_claimed"] is False
    changes = reuse["git_comparison"]["changed_files"]
    assert len(changes) == 1 and changes[0]["filename"] == "docs/rea-native/compatibility/REA_6_8_0_LEDGER.json"
    # This historical proof was written before release intake. Its pending flag
    # remains unchanged; the separately authenticated actual runtime receipt above
    # supplies the later successful identity query, never a relabeled cargo-tree run.

    pins = protocol["inputs"]
    old_manifest = loads(pin(old / "execution_v1/MANIFEST.json", pins["old_native_manifest_sha256"]))
    input_pin = old_manifest["INPUT_MANIFEST.private.json"]
    old_inputs = loads(pin(old / "execution_v1/INPUT_MANIFEST.private.json",
                          input_pin["sha256"], input_pin["bytes"]))
    lineage = loads(pin(old / "execution_v1/INPUT_LINEAGE.private.json", pins["old_native_lineage_sha256"]))
    old_result = loads(pin(old / "execution_v1/RESULT.json", pins["old_native_result_sha256"]))
    assert old_result["state_coverage_complete"] is True
    assert old_result["native_audit_states"] == 59256
    old_seal = loads(pin(old / "SOURCE_SEAL.json", pins["old_native_source_seal_sha256"]))
    assert old_seal["runtime_baseline"] == protocol["old_runtime_source_commit"]
    copied = {}
    for name in ("base4324.safetensors", "original_checkpoint.json"):
        item = old_inputs[name]
        raw = pin(old / "inputs" / name, item["sha256"], item["bytes"])
        write_bytes(inputs / name, raw)
        copied[name] = raw
    base_raw, checkpoint_raw = copied["base4324.safetensors"], copied["original_checkpoint.json"]
    assert sha(base_raw) == pins["base_sha256"]
    assert sha(checkpoint_raw) == pins["checkpoint_sha256"]
    checkpoint_text = checkpoint_raw.decode()
    payload = model_payload(loads(checkpoint_raw))
    length = struct.unpack("<Q", base_raw[:8])[0]
    assert 0 < length <= len(base_raw) - 8
    header = loads(base_raw[8:8 + length])
    assert set(header) == {"__metadata__", "network.f64"}
    assert header["network.f64"] == {"dtype": "F64", "shape": [4324], "data_offsets": [0, 34592]}
    assert base_raw[8 + length:] == payload
    assert header["__metadata__"] == {
        "schema": "hepta.fit53.lossless-network-overlay.v1",
        "original_checkpoint_json": checkpoint_text,
        "original_checkpoint_sha256": sha(checkpoint_raw)}
    worlds = []
    assert len(lineage["worlds"]) == 128
    for ordinal in range(128):
        name = f"world_{ordinal:03}.public.json"
        item = old_inputs[name]
        raw = pin(old / "inputs" / name, item["sha256"], item["bytes"])
        assert len(raw) <= 16 * 1024
        public = loads(raw)
        assert isinstance(public, dict)
        assert lineage["worlds"][ordinal]["ordinal"] == ordinal
        assert sha(raw) == lineage["worlds"][ordinal]["public_sha256"]
        write_bytes(inputs / name, raw)
        worlds.append({"public_json": raw.decode(), "expected_public_sha256": sha(raw)})
    assert len({world["expected_public_sha256"] for world in worlds}) == 128
    assert sum(row["states"] for row in lineage["worlds"]) == 59256
    state_dir = out / "runtime_state"
    config = {"state_dir": str(state_dir), "controller_workspace_roots": [str(inputs)],
              "hosts": {"research_disabled": {"ssh_target": "unused", "remote_state_dir": "/tmp/hepta-terminal-unused",
                         "platform": "linux", "allow_execute": False, "allow_pty": False, "allow_write": False}}}
    write_json(inputs / "RUNTIME_CONFIG.json", config)
    create_params = {
        "profile": CREATOR_PROFILE,
        "expected_implementation_sha256": protocol["creator_implementation_sha256"],
        "base_path": str(inputs / "base4324.safetensors"), "expected_base_sha256": sha(base_raw),
        "checkpoint_json": checkpoint_text, "expected_checkpoint_sha256": sha(checkpoint_raw)}
    create_request = {"kind": "program_create", "params": create_params}
    write_json(inputs / "PROGRAM_CREATE.request.json", create_request)
    common_params = {
        "operation": "plan", "profile": PROFILE,
        "expected_implementation_sha256": protocol["implementation_sha256"],
        "base_path": create_params["base_path"], "expected_base_sha256": sha(base_raw),
        "checkpoint_json": checkpoint_text, "expected_checkpoint_sha256": sha(checkpoint_raw),
        "declared_edit_cost": protocol["declared_edit_cost"], "minimum_net_gain": protocol["minimum_net_gain"]}
    assert len((inputs / "PROGRAM_CREATE.request.json").read_bytes()) <= 3 * 1024 * 1024
    return {"inputs": inputs, "state_dir": state_dir, "binary": binary, "runtime": runtime,
            "base_raw": base_raw, "checkpoint_raw": checkpoint_raw, "network_payload": payload,
            "common_params": common_params, "worlds": worlds, "lineage": lineage["worlds"],
            "old_root": old, "old_manifest": old_manifest, "old_inputs": old_inputs}


def bind_program_requests(prepared, candidate_id):
    assert isinstance(candidate_id, str) and len(candidate_id) == 69 and candidate_id.startswith("wsp1_")
    int(candidate_id[5:], 16)
    assert candidate_id[5:] == candidate_id[5:].lower()
    common = dict(prepared["common_params"], candidate_program_artifact_id=candidate_id)
    for ordinal, world in enumerate(prepared["worlds"]):
        request = {"kind": "audit", "params": dict(common, worlds=[world])}
        raw = (json.dumps(request, separators=(",", ":"), allow_nan=False) + "\n").encode()
        assert len(raw) <= 3 * 1024 * 1024
        write_bytes(prepared["inputs"] / f"world_{ordinal:03}.request.json", raw)
    guard = {"kind": "guard", "params": dict(common, worlds=prepared["worlds"], operation="roundtrip")}
    write_json(prepared["inputs"] / "GUARD.request.json", guard)
    assert (prepared["inputs"] / "GUARD.request.json").stat().st_size <= 3 * 1024 * 1024
    prepared["params"] = guard["params"]
    manifest = {path.name: {"bytes": path.stat().st_size, "sha256": file_sha(path)}
                for path in sorted(prepared["inputs"].iterdir()) if path.is_file()}
    prepared["manifest"] = manifest
    return manifest
