#!/usr/bin/env python3
"""One existing original4324 candidate: inspect, actual session, retained replay.

No optimization, new world, external state/score certificate or model promotion.
All old input bytes and their disclosed gradient-trained origin remain fixed.
"""
import time
WALL0 = time.monotonic()
import argparse
import ctypes
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import subprocess
import sys
import traceback

ROOT = Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-actual-20261202-3fa")
OLD = Path("/home/qian-qi/hepta-runtime-wsp-policy-delta-actual-20261201-3fa")
INPUT = OLD / "input-v4-normalized"
CASE = OLD / "actual-debug-v2-normalized/gd128_world112"
SOURCE_COMMIT = "77a24fae1fadc69e605c659dd76e379f0747aac6"
SOURCE_TREE = "42b64cc1be968dbe6dfae7ee190ca2aadd5ce0ac"
CPU0 = resource.getrusage(resource.RUSAGE_SELF)
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
LIMIT = 180.
CLEANUP = 5.
PIN_INPUT = {
    "INPUT_MANIFEST.json": "7cc585e4bdbad0d085499db6607b28904e9d88b20b165ebadfe18eb8206be492",
    "KEEP.MODEL.json.gz": "b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24",
    "GD128_FULL.MODEL.json.gz": "133b5cdbdda6e80e3bbad2e9c5533e6ce013b4184a971dfcf1f8509d3bc6a557",
    "WORLD112_PUBLIC.json": "c7554c7cf066ae3c9f826ef9e89e84788a71bccc3c6dcc1f670bb9e7f7b06c8a",
}
BASE_SHA = "79d0c469c92ee0e06ed2a079b7c4db248071aad49531223ff45f7e93ba19ac71"
BASE_JSON_SHA = "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
CANDIDATE_JSON_SHA = "8cb128c578c0e04bd1619f2229ea83b91362f43adaaccbf9ecdf054585ed0510"
CANDIDATE_CONTAINER_SHA = "5c3e4f2a95a43ab51b7f5e317aa8ee4778aed7c8c24f8bfd71cdf285c0a68f1f"
OLD_RESULT_SHA = "4cc9f5551609c3c318891198d9bb60c1465cd471b51b9bef030a3070b4c4c6cf"
LOADER_NAMES = ("LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT", "GLIBC_TUNABLES")
ATTEMPTS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def loads(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()


def deadline():
    remaining = LIMIT - (time.monotonic() - WALL0)
    if remaining <= 0:
        raise TimeoutError("whole declared 180 second budget exhausted")
    return remaining


def metadata(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def capture(path, cap=4*1024*1024, private=False):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert 0 <= before.st_size <= cap, str(path)
        if private:
            assert before.st_uid == os.geteuid() and stat.S_IMODE(before.st_mode) == 0o600
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    assert metadata(before) == metadata(after) == metadata(os.stat(path, follow_symlinks=False))
    assert len(raw) == before.st_size
    return raw


def stream_pin(path, wanted, size):
    path = Path(path)
    assert path.is_absolute() and 0 < size <= 1024*1024*1024
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size
        value = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
    assert value == wanted
    assert metadata(before) == metadata(after) == metadata(os.stat(path, follow_symlinks=False))
    return value


def pin(path, wanted, cap=4*1024*1024, private=False):
    raw = capture(path, cap, private)
    assert sha(raw) == wanted, str(path)
    return raw


def write(path, raw):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert capture(path, max(len(raw), 1), private=True) == raw
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_json(path, value):
    raw = encode(value)
    write(path, raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def private_dir(path):
    st = Path(path).lstat()
    assert stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid()
    assert stat.S_IMODE(st.st_mode) == 0o700 and not Path(path).is_symlink()


def parameters(raw):
    model = loads(raw)
    n = model["network"]
    assert len(n["w1"]) == len(n["b1"]) == 48
    assert all(len(row) == 85 for row in n["w1"])
    assert len(n["w2"]) == len(n["b2"]) == 4
    assert all(len(row) == 48 for row in n["w2"])
    words = [v for row in n["w1"] for v in row] + n["b1"]
    words += [v for row in n["w2"] for v in row] + n["b2"]
    assert len(words) == 4324 and all(math.isfinite(v) for v in words)
    return model, struct.pack("<4324d", *words)


def decompress(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        result = stream.read(1024*1024 + 1)
        assert len(result) <= 1024*1024 and stream.read(1) == b""
    return result


def f64_structure_equal(before, after):
    if type(before) is dict:
        return (type(after) is dict and set(before) == set(after)
                and all(f64_structure_equal(before[k], after[k]) for k in before))
    if type(before) is list:
        return (type(after) is list and len(before) == len(after)
                and all(f64_structure_equal(x, y) for x, y in zip(before, after)))
    if type(before) is float:
        return type(after) is float and struct.pack("<d", before) == struct.pack("<d", after)
    return type(before) is type(after) and before == after


def group_absent(pgid):
    try:
        os.killpg(pgid, 0)
        return False
    except ProcessLookupError:
        return True


def clean_process(proc, end):
    receipt = {"kill_attempted": False, "leader_reaped": False,
               "owned_process_group_disappeared": False}
    if proc.poll() is None:
        receipt["kill_attempted"] = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=max(0., end-time.monotonic()))
        receipt["leader_reaped"] = True
    except subprocess.TimeoutExpired:
        return receipt
    while time.monotonic() < end:
        if group_absent(proc.pid):
            receipt["owned_process_group_disappeared"] = True
            break
        time.sleep(min(.02, max(0., end-time.monotonic())))
    return receipt


def invoke(out, binary, binding_sha, seal_sha, label, argv, request=None, timeout=60.):
    remaining = deadline()
    assert remaining > CLEANUP, "no budget reserved for owned cleanup"
    assert label not in {item["label"] for item in ATTEMPTS}
    requested = {"label": label, "ordinal": len(ATTEMPTS),
                 "argv": [str(binary), *argv], "binding_sha256": binding_sha,
                 "source_seal_sha256": seal_sha, "request": request,
                 "request_file_sha256": sha(capture(argv[-1])) if request else None,
                 "new_model_forward_claimed_at_intent": False}
    intent = write_json(out / (label + ".REQUESTED.json"), requested)
    ATTEMPTS.append({"label": label, "intent": intent, "started": False})
    start = time.monotonic()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    proc = None
    failure = None
    cleaned = None
    stdout_path, stderr_path = out / (label + ".stdout"), out / (label + ".stderr")
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            proc = subprocess.Popen([str(binary), *argv], stdin=subprocess.DEVNULL,
                                    stdout=stdout, stderr=stderr, start_new_session=True,
                                    cwd=out, env=dict(os.environ))
            ATTEMPTS[-1]["started"] = True
            ATTEMPTS[-1]["pid"] = proc.pid
            proc.wait(timeout=min(timeout, remaining-CLEANUP))
        if not group_absent(proc.pid):
            raise RuntimeError("completed leader retained an unresolved process group")
        assert proc.returncode == 0, f"{label} exit {proc.returncode}"
        raw = capture(stdout_path, 2*1024*1024, private=True)
        err = capture(stderr_path, 1024*1024, private=True)
        value = loads(raw)
        assert type(value) is dict
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)}
        if proc is not None:
            cleaned = clean_process(proc, min(time.monotonic()+CLEANUP, WALL0+LIMIT))
        value = None
        raw = capture(stdout_path, 2*1024*1024, private=True) if stdout_path.exists() else b""
        err = capture(stderr_path, 1024*1024, private=True) if stderr_path.exists() else b""
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"label": label, "ordinal": requested["ordinal"], "intent": intent,
               "started": proc is not None, "returncode": proc.returncode if proc else None,
               "stdout_sha256": sha(raw), "stdout_bytes": len(raw),
               "stderr_sha256": sha(err), "stderr_bytes": len(err),
               "wall_seconds": time.monotonic()-start,
               "child_cpu_seconds": child1.ru_utime+child1.ru_stime-child0.ru_utime-child0.ru_stime,
               "failure": failure, "cleanup": cleaned,
               "new_invocation_after_failure_allowed": False}
    write_json(out / (label + ".RECEIPT.json"), receipt)
    ATTEMPTS[-1]["receipt"] = receipt
    if failure:
        raise RuntimeError(f"{label} failed; immutable prefix retained: {failure}")
    return value


def audit_ir(value, source, checkpoint, payload, identities):
    assert value["schema"] == "hepta.weight.authenticated-circuit.v1"
    assert value["source_overlay_authenticated"] is True and value["model_forward_calls"] == 0
    assert value["full_container_sha256"] == sha(source) and value["container_bytes"] == len(source)
    assert value["checkpoint_sha256"] == sha(checkpoint)
    assert value["implementation_sha256"] == identities["circuit_implementation_sha256"]
    ir = value["ir"]
    assert ir["network_words"] == 4324 and ir["network_payload_sha256"] == sha(payload)
    assert ir["checkpoint_sha256"] == sha(checkpoint)
    assert len(ir["inputs"]) == 85
    assert ir["inputs"][3]["name"] == "sunk_charges" and ir["inputs"][83]["name"] == "bank_7"
    assert [x["index"] for x in ir["inputs"]] == list(range(85))
    assert [sum(x["group"] == group for x in ir["inputs"]) for group in
            ("public_state_and_schedule", "current_causal_mass", "fixed_deadline_predictive_bank")] == [43, 33, 9]
    assert "raw native sum" in ir["inputs"][83]["meaning"]
    assert ir["sunk_charge_weight_words"] == [85*j+3 for j in range(48)]
    assert ir["hidden_signed_permutation_scope"].startswith("AlgebraicOnly")
    assert all(ir[name] is False for name in (
        "output_nullspace_is_hidden_rotation", "first_passage_operator_present",
        "reset_hit_operator_present", "transition_law_qualified", "native_forward_executed"))
    owners = [0] * 4324
    node_ids = [node["id"] for node in ir["nodes"]]
    assert len(node_ids) == len(set(node_ids))
    for node in ir["nodes"]:
        for dep in node["dependencies"]:
            if dep["source"] == "node":
                assert dep["id"] in node_ids
        for span in node["parameters"]:
            indices = [span["first_word"] + j*span["stride_words"] for j in range(span["word_count"])]
            assert indices and all(0 <= j < 4324 for j in indices)
            raw = b"".join(payload[8*j:8*j+8] for j in indices)
            assert sha(raw) == span["exact_word_sha256"]
            for j in indices:
                owners[j] += 1
    assert owners == [1]*4324
    belief = next(node for node in ir["nodes"] if node["id"] == "BeliefLogit")
    assert [(x["first_word"], x["word_count"]) for x in belief["parameters"]] == [(4272, 48), (4323, 1)]
    return {"authenticated_words": 4324, "nodes": len(node_ids),
            "parameter_span_coverage_exactly_once": True, "new_model_forwards": 0}


def audited_journal(state, session_id, params, base, ir_result, candidate):
    assert session_id.startswith("wss1_") and len(session_id) == 69
    int(session_id[5:], 16)
    directory = state / "weight-research-sessions-v1" / session_id
    private_dir(state)
    private_dir(directory.parent)
    private_dir(directory)
    seal = loads(capture(directory / "COMPLETE.json", private=True))
    assert seal["schema"] == "hepta.weight.finite-session-complete.v1"
    entries = seal["members"]
    assert [x["name"] for x in entries] == sorted(set(x["name"] for x in entries))
    assert {p.name for p in directory.iterdir()} == {x["name"] for x in entries} | {"COMPLETE.json"}
    for item in entries:
        assert Path(item["name"]).name == item["name"]
        raw = pin(directory / item["name"], item["sha256"], 8*1024*1024, private=True)
        assert len(raw) == item["bytes"]
    raw_request = capture(directory / "request.json", private=True)
    assert loads(raw_request) == params and sha(raw_request) == seal["request_sha256"]
    assert capture(directory / "source.safetensors", private=True) == base
    assert capture(directory / "proposal_00.json", private=True) == candidate
    assert loads(capture(directory / "circuit.json", private=True)) == ir_result
    admitted = loads(capture(directory / "attempt_00_admitted.json", private=True))
    assert admitted["native_guard_dispatch_entered"] is False
    assert admitted["counters"] == {"attempts_reserved": 1, "cumulative_changed_words_reserved": 147,
                                     "world_evaluation_slots_reserved": 1, "native_guard_calls_started": 0}
    kernel_path = directory / "attempt_00_result.json"
    kernel = loads(capture(kernel_path, private=True))
    final = loads(capture(directory / "RESULT.json", private=True))
    return directory, kernel, final, {"member_count": len(entries)+1,
                                      "completion_sha256": sha(capture(directory / "COMPLETE.json", private=True)),
                                      "kernel_receipt_sha256": sha(capture(kernel_path, private=True))}


def artifact_bytes(receipt, state, expected, expected_kind):
    assert receipt["kind"] == expected_kind and receipt["reused"] is False
    identity = receipt["artifact_id"]
    assert identity.startswith("wa1_") and len(identity) == 68
    int(identity[4:], 16)
    directory = state / "weight-artifacts-v1" / identity
    assert Path(receipt["artifact_path"]) == directory / "model.safetensors"
    assert Path(receipt["manifest_path"]) == directory / "manifest.json"
    private_dir(directory.parent)
    private_dir(directory)
    raw = capture(directory / "model.safetensors", private=True)
    assert raw == expected and receipt["sha256"] == sha(expected) and receipt["byte_length"] == len(expected)
    manifest = capture(directory / "manifest.json", private=True)
    return {"artifact_sha256": sha(raw), "manifest_sha256": sha(manifest),
            "full_bytes_verified": True, "private_owner_metadata_verified": True,
            "independent_canonical_artifact_id_rederivation_claimed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--source-seal", required=True)
    parser.add_argument("--source-seal-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    source_dir = Path(__file__).resolve().parent
    seal_raw = pin(args.source_seal, args.source_seal_sha256)
    seal = loads(seal_raw)
    assert seal["schema"] == "hepta.circuit-session.actual-driver-source.v1"
    assert seal["runtime_source_commit"] == SOURCE_COMMIT and seal["runtime_source_tree"] == SOURCE_TREE
    frozen = {}
    for name, item in seal["files"].items():
        assert name in {"driver.py", "PROTOCOL.json"}
        frozen[name] = pin(source_dir / name, item["sha256"])
        assert len(frozen[name]) == item["bytes"]
    assert set(frozen) == {"driver.py", "PROTOCOL.json"}
    protocol = loads(frozen["PROTOCOL.json"])
    assert protocol["runtime_source_commit"] == SOURCE_COMMIT and protocol["maximum_native_guard_calls"] == 1
    binding_raw = pin(args.binding, args.binding_sha256)
    binding = loads(binding_raw)
    assert binding["schema"] == "hepta.circuit-session.bound-research-binary.v1"
    assert binding["source_commit"] == SOURCE_COMMIT and binding["source_tree"] == SOURCE_TREE
    assert binding["qualification_controls_passed"] is True and binding["new_private_model_forwards"] == 0
    binary = Path(binding["binary"])
    stream_pin(binary, binding["binary_sha256"], binding["binary_bytes"])
    assert platform.platform() == binding["platform"]
    assert Path("/proc/sys/kernel/random/boot_id").read_text().strip() == binding["kernel_boot_id"]
    assert binding["loader_environment"] == {name: None for name in LOADER_NAMES}
    assert all(os.environ.get(name) is None for name in LOADER_NAMES)
    assert ctypes.CDLL(None).fegetround() == binding["fegetround"] == 0
    for row in binding["libraries"]:
        stream_pin(row["path"], row["sha256"], row["bytes"])
    assert len(binding["libraries"]) >= 2
    identities = binding["implementation_identities"]
    assert identities["session_profile"] == "hepta.joint-renewal.finite-weight-session.v1"
    assert all(len(identities[name]) == 64 for name in (
        "session_implementation_sha256", "circuit_implementation_sha256", "policy_implementation_sha256"))

    out = ROOT / "execution_v1"
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    private_dir(out)
    captured = out / "FROZEN_SOURCE"
    captured.mkdir(mode=0o700)
    for name, raw in frozen.items():
        write(captured / name, raw)
    write(captured / "SOURCE_SEAL.json", seal_raw)
    write(captured / "BINARY_RUNTIME_RECEIPT.json", binding_raw)
    status = {"schema": "hepta.circuit-session.actual4324-validation.v1",
              "runtime_source_commit": SOURCE_COMMIT, "runtime_source_tree": SOURCE_TREE,
              "runtime_binding_sha256": args.binding_sha256, "driver_source_seal_sha256": args.source_seal_sha256,
              "candidate_origin": "existing gradient-trained GD128_FULL; no new training or candidate search",
              "new_independent_worlds": 0, "maximum_native_guard_calls": 1,
              "active_model_pointer_changed": False, "production_eligible": False,
              "global_weight_space_optimum_claimed": False,
              "actual_NDU_host_prices_or_profiles_connected": False}
    original_inputs = {}
    success = False
    try:
        for name, wanted in PIN_INPUT.items():
            original_inputs[INPUT / name] = pin(INPUT / name, wanted)
        manifest = loads(original_inputs[INPUT / "INPUT_MANIFEST.json"])
        for name in ("KEEP.MODEL.json.gz", "GD128_FULL.MODEL.json.gz", "WORLD112_PUBLIC.json"):
            raw = original_inputs[INPUT / name]
            assert manifest["files"][name] == {"bytes": len(raw), "sha256": sha(raw)}
        base = pin(CASE / "KEEP.lossless.safetensors", BASE_SHA)
        old_result_raw = pin(CASE / "ROUNDTRIP_RESULT.json", OLD_RESULT_SHA)
        original_inputs[CASE / "KEEP.lossless.safetensors"] = base
        original_inputs[CASE / "ROUNDTRIP_RESULT.json"] = old_result_raw
        old_result = loads(old_result_raw)
        checkpoint = decompress(original_inputs[INPUT / "KEEP.MODEL.json.gz"])
        candidate = decompress(original_inputs[INPUT / "GD128_FULL.MODEL.json.gz"])
        assert sha(checkpoint) == BASE_JSON_SHA and sha(candidate) == CANDIDATE_JSON_SHA
        old_model, old_payload = parameters(checkpoint)
        new_model, new_payload = parameters(candidate)
        assert {k:v for k,v in old_model.items() if k != "network"} == {
            k:v for k,v in new_model.items() if k != "network"}
        length = struct.unpack("<Q", base[:8])[0]
        header = loads(base[8:8+length])
        assert header["network.f64"] == {"dtype":"F64","shape":[4324],"data_offsets":[0,34592]}
        assert header["__metadata__"]["original_checkpoint_json"] == checkpoint.decode()
        assert header["__metadata__"]["original_checkpoint_sha256"] == BASE_JSON_SHA
        assert base[8+length:] == old_payload
        expected_candidate = base[:8+length] + new_payload
        assert sha(expected_candidate) == CANDIDATE_CONTAINER_SHA
        changed = [j for j in range(4324) if old_payload[8*j:8*j+8] != new_payload[8*j:8*j+8]]
        assert changed == list(range(4128, 4272)) + [4320,4321,4322]
        inputs = out / "inputs"
        inputs.mkdir(mode=0o700)
        write(inputs / "base4324.safetensors", base)
        write(inputs / "original_checkpoint.json", checkpoint)
        write(inputs / "candidate_checkpoint.json", candidate)
        public = original_inputs[INPUT / "WORLD112_PUBLIC.json"]
        write(inputs / "world112.public.json", public)
        write(inputs / "OLD_ROUNDTRIP.json", old_result_raw)
        state = out / "runtime_state"
        config = {"state_dir":str(state),"controller_workspace_roots":[str(inputs)],
                  "hosts":{"research_disabled":{"ssh_target":"unused",
                    "remote_state_dir":"/tmp/hepta-circuit-session-unused","platform":"linux",
                    "allow_execute":False,"allow_pty":False,"allow_write":False}}}
        config_path = inputs / "RUNTIME_CONFIG.json"
        write_json(config_path, config)
        identity = invoke(out, binary, args.binding_sha256, args.source_seal_sha256,
                          "IDENTITY", ["--implementation-identities"], timeout=10.)
        assert identity == identities
        circuit_params = {
            "profile":"hepta.joint-renewal.circuit-ir.v1",
            "expected_implementation_sha256":identities["circuit_implementation_sha256"],
            "path":str(inputs/"base4324.safetensors"),"expected_sha256":BASE_SHA,
            "checkpoint_json":checkpoint.decode(),"expected_checkpoint_sha256":BASE_JSON_SHA}
        inspect_request = {"kind":"inspect","params":circuit_params}
        inspect_path = inputs / "INSPECT.request.json"
        write_json(inspect_path, inspect_request)
        inspected = invoke(out,binary,args.binding_sha256,args.source_seal_sha256,
                           "INSPECT",[str(config_path),str(inspect_path)],inspect_request,30.)
        status["circuit"] = audit_ir(inspected,base,checkpoint,old_payload,identities)
        params = {
            "profile":identities["session_profile"],
            "expected_implementation_sha256":identities["session_implementation_sha256"],
            "session_key":"existing-gd128-world112-native-session-20261202-v1",
            "circuit":circuit_params,"expected_circuit_sha256":inspected["circuit_sha256"],
            "policy_profile":"hepta.joint-renewal.normalized-policy-delta-guard.v1",
            "expected_policy_implementation_sha256":identities["policy_implementation_sha256"],
            "worlds":[{"public_json":public.decode(),"expected_public_sha256":sha(public)}],
            "proposals":[{"proposal_id":"existing-gradient-gd128-world112",
                "checkpoint_path":str(inputs/"candidate_checkpoint.json"),
                "expected_checkpoint_sha256":CANDIDATE_JSON_SHA,"maximum_update_l2_norm":0.5}],
            "budget":{"maximum_attempts":1,"maximum_cumulative_changed_words":147,
                "maximum_world_evaluation_slots":1,"cooperative_evaluation_milliseconds":60000},
            "declared_edit_cost":0.0,"minimum_net_gain":0.0}
        request = {"kind":"session","params":params}
        request_path = inputs / "SESSION.request.json"
        write_json(request_path,request)
        result = invoke(out,binary,args.binding_sha256,args.source_seal_sha256,
                        "SESSION",[str(config_path),str(request_path)],request,75.)
        assert result["stop_reason"] == "qualified_research_candidate_ndu_unpriced"
        assert result["this_call_native_guard_calls"] == 1
        assert result["counters"] == {"attempts_reserved":1,"cumulative_changed_words_reserved":147,
                                      "world_evaluation_slots_reserved":1,"native_guard_calls_started":1}
        assert len(result["attempts"]) == 1
        assert result["original_full_bytes_preserved"] is True
        assert result["ndu_status"] == "Unpriced" and result["active_model_pointer_changed"] is False
        directory,kernel,retained,journal = audited_journal(
            state,result["session_id"],params,base,inspected,candidate)
        assert retained == result
        assert kernel["accepted"] is True and kernel["restored_original_bytes"] is True
        assert kernel["independent_inverse_full_bytes_match"] is True
        assert kernel["independent_original_full_bytes_match"] is True
        assert kernel["derived_patch"]["changed_words"] == 147
        assert kernel["session_counters"] == result["counters"]
        quality = kernel["quality"]
        assert quality["all_state_gross_noninferiority"] is True
        assert quality["full_requested_cohort_qualified"] is True and quality["worlds_checked"] == 1
        assert quality["states_enumerated"] == 415
        assert quality["worlds"][0]["states_checked"] == 415
        assert quality["worlds"][0]["certified_negative_states"] == quality["worlds"][0]["unresolved_states"] == 0
        assert quality["uniform_cohort_mean_gross_gain"]["lo"] > 0
        status["old_quality_complete_f64_word_and_structure_parity"] = f64_structure_equal(
            old_result["quality"], quality)
        status["quality"] = quality
        status["candidate"] = artifact_bytes(kernel["candidate"],state,expected_candidate,"fixed_network_patch")
        status["inverse"] = artifact_bytes(kernel["restoration"],state,base,"fixed_network_restore")
        status["journal"] = journal
        before_journal = {p.name:sha(capture(p,8*1024*1024,private=True)) for p in directory.iterdir()}
        replay = invoke(out,binary,args.binding_sha256,args.source_seal_sha256,
                        "REPLAY",[str(config_path),str(request_path)],request,30.)
        assert replay["retained_result_replayed"] is True and replay["this_call_native_guard_calls"] == 0
        expected_replay = dict(result,retained_result_replayed=True,this_call_native_guard_calls=0)
        assert replay == expected_replay
        assert before_journal == {p.name:sha(capture(p,8*1024*1024,private=True)) for p in directory.iterdir()}
        assert capture(inputs/"base4324.safetensors",private=True) == base
        assert capture(inputs/"candidate_checkpoint.json",private=True) == candidate
        status["native_guard_calls"] = 1
        status["research_handler_calls"] = 3
        status["identity_metadata_processes"] = 1
        status["same_key_replay_new_native_guard_calls"] = 0
        status["same_key_replay_journal_unchanged"] = True
        status["original_and_inverse_all_bytes_verified"] = True
        status["status"] = "ACTUAL4324_CIRCUIT_AND_FINITE_SESSION_PASS"
        success = True
    except BaseException as error:
        status["status"] = "FAILED_PREFIX_RETAINED_NO_RETRY"
        status["failure"] = {"type":type(error).__name__,"message":str(error),
                             "traceback":traceback.format_exc()}
    finally:
        stability = []
        for path, raw in original_inputs.items():
            try:
                assert capture(path) == raw
            except BaseException as error:
                stability.append({"path":str(path),"error":str(error)})
        for name, raw in frozen.items():
            try:
                assert capture(source_dir/name) == raw
            except BaseException as error:
                stability.append({"path":str(source_dir/name),"error":str(error)})
        try:
            stream_pin(binary,binding["binary_sha256"],binding["binary_bytes"])
            assert pin(args.binding,args.binding_sha256) == binding_raw
            assert pin(args.source_seal,args.source_seal_sha256) == seal_raw
            for row in binding["libraries"]:
                stream_pin(row["path"],row["sha256"],row["bytes"])
            assert all(os.environ.get(name) is None for name in LOADER_NAMES)
            assert ctypes.CDLL(None).fegetround() == 0
        except BaseException as error:
            stability.append({"runtime_binding_error":str(error)})
        if stability:
            success = False
            status["status"] = "SOURCE_OR_RUNTIME_STABILITY_FAILED_PREFIX_RETAINED"
        if time.monotonic()-WALL0 > LIMIT:
            success = False
            status["status"] = "WHOLE_DRIVER_BUDGET_EXCEEDED_PREFIX_RETAINED"
        status["stability_errors"] = stability
        status["attempts_started"] = len([x for x in ATTEMPTS if x["started"]])
        write_json(out/"ATTEMPTS.json",ATTEMPTS)
        cpu = resource.getrusage(resource.RUSAGE_SELF)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        status["observed_self_cpu_seconds"] = cpu.ru_utime+cpu.ru_stime-CPU0.ru_utime-CPU0.ru_stime
        status["observed_child_cpu_seconds"] = child.ru_utime+child.ru_stime-CHILD0.ru_utime-CHILD0.ru_stime
        status["wall_seconds_before_final_serialization"] = time.monotonic()-WALL0
        status["timing_scope"] = "wall after time import; CPU after stdlib imports; excludes startup and final serialization"
        status["all_state_net_noninferiority_claimed"] = False
        status["price_calibration_performed"] = False
        status["process_crash_compensation_claimed"] = False
        write_json(out/"RESULT.json",status)
        members = {}
        for path in sorted(out.rglob("*")):
            if path.is_file():
                raw = capture(path,8*1024*1024)
                members[str(path.relative_to(out))] = {"bytes":len(raw),"sha256":sha(raw)}
        write_json(out/"MANIFEST.json",members)
        print(json.dumps({"status":status["status"],"success":success,
                          "new_native_guard_calls":status.get("native_guard_calls"),
                          "output":str(out)},allow_nan=False),flush=True)
    return success


if __name__ == "__main__":
    sys.exit(0 if main() else 2)
