"""Finite zero-model acceptance/rejection fixtures for the final evidence collector."""
import argparse
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import time
import zipfile

START_WALL, START_CPU = time.monotonic(), time.process_time()
CHECKS = []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def save(path, obj):
    raw = encode(obj)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert path.read_bytes() == raw

def reject(name, fn):
    try:
        fn()
    except (ValueError, RuntimeError) as exc:
        CHECKS.append({"name": name, "result": "rejected", "exception_type": type(exc).__name__})
    else:
        raise AssertionError("invalid fixture accepted: " + name)

def accept(name, fn):
    value = fn()
    CHECKS.append({"name": name, "result": "accepted"})
    return value

def module(name, raw, path):
    obj = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader=None))
    obj.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), obj.__dict__)
    return obj

def episode(numerical=False, stage="", count=0):
    length = 0 if numerical else 1
    return {"seed": 0, "mission": "old", "success": not numerical, "length": length,
        "n_pickups": 0, "decision_attempts": 1, "failure_stage": stage, "failure_nonfinite_values": count,
        "initial_row_sha256": "0"*64, "article": 0, "obj_type": 0, "obj_color": 0,
        "actions": [] if numerical else [2], "numerical_failure": numerical,
        "terminated": not numerical, "truncated": False,
        "make_requested": 1, "make_returned": 1, "reset_requested": 1, "reset_returned": 1,
        "step_requested": length, "step_returned": length, "close_requested": 1, "close_returned": 1}

def count_fixtures(core):
    good, failed = episode(), episode(True, "fc.output", 1)
    accept("finite_episode_schema", lambda: core.validate_episode(good, 0, "old", "torch_f16"))
    accept("real_FC_nonfinite_schema", lambda: core.validate_episode(failed, 0, "old", "torch_f16"))
    for name, patch in (("integer_success_is_not_bool", {"success": 1}),
                        ("float_seed_is_not_int", {"seed": 0.0}),
                        ("incomplete_close", {"close_returned": 0}),
                        ("action_length_mismatch", {"actions": []})):
        bad = {**good, **patch}
        reject(name, lambda b=bad: core.validate_episode(b, 0, "old", "torch_f16"))
    bad = {**failed, "failure_stage": "LN_cache_output"}
    reject("diagnostic_cache_not_scored_as_model_loss", lambda: core.validate_episode(bad, 0, "old", "torch_f16"))
    load = {"nonfinite_parameters": 0, "runtime_parameter_hash": "1"*64, "dtype": "torch.float16",
            "epsilon": 1e-5, "construction_CPU_RNG_restored": True, "restored_CPU_RNG_sha256": "2"*64}
    seal = {"parameters_unchanged": True, "Torch_RNG_unchanged": True,
            "runtime_parameter_hash": "1"*64, "rng_hash": "2"*64}
    modules = {name: {"entered": 2, "returned": 2, "input_checks": 2, "output_checks": 2}
               for name in ("obj_emb", "col_emb", "state_emb", "word_emb", "instr",
                            "conv1", "film1", "conv2", "film2", "fc")}
    modules.update({name: {"entered": 1, "returned": 1, "input_checks": 1, "output_checks": 1}
                    for name in ("ln", "head")})
    counts = {"decisions": {"decision_attempts": 2, "valid_decisions": 1, "nonfinite_decisions": 1,
        "full_model_requested_rows": 2, "full_model_returned_rows": 1,
        "partial_LN_cache_requested_calls": 1, "partial_LN_cache_returned_calls": 1}, "modules": modules}
    endpoint = {"role": "causal_control", "backend": "torch_f16"}
    result = {"role": "causal_control", "load_summary": load, "state_seal": seal, "counts": counts, "episodes": 2}
    qualified = {"load_summary": copy.deepcopy(load)}
    accept("actual_FC_failure_prefix_ledger", lambda: core.validate_counts(endpoint, [good, failed], result, qualified))
    wrong = copy.deepcopy(result)
    wrong["counts"]["modules"]["head"].update(entered=2, input_checks=2)
    reject("later_module_cannot_execute_after_FC_failure", lambda: core.validate_counts(endpoint, [good, failed], wrong, qualified))
    wrong = copy.deepcopy(result)
    wrong["counts"]["decisions"]["partial_LN_cache_requested_calls"] = 2
    reject("diagnostic_cache_call_undercount_or_overcount", lambda: core.validate_counts(endpoint, [good, failed], wrong, qualified))
    cast = copy.deepcopy(result)
    cast["load_summary"]["nonfinite_parameters"] = 64
    cast["counts"] = {"decisions": {"decision_attempts": 2, "nonfinite_decisions": 2,
                                  "parameter_load_rejected_decisions": 2},
                      "modules": {name: {} for name in core.MODULES}}
    cast_qualified = {"load_summary": copy.deepcopy(cast["load_summary"])}
    accept("bad_cast_keeps_two_seeds_and_zero_full_rows", lambda: core.validate_counts(endpoint,
        [episode(True, "parameter_cast", 64), episode(True, "parameter_cast", 64)], cast, cast_qualified))

def archive_fixture(collector, out):
    member = b"x"
    manifest = encode({"schema": "hepta-artifact-manifest-v1", "files": [{"path": "x", **pin(member)}]})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("x", member); z.writestr("MANIFEST.json", manifest)
    raw = buffer.getvalue()
    packed = {"archive": pin(raw), "complete_member_readback": True, "posthoc_RSS_acceptance": True,
              "science_status": "final_chunk_complete", "members": 2}
    accept("complete_bounded_synthetic_archive", lambda: collector.authenticate_archive(
        raw, packed, pin(raw), {"archive_bytes": 65536, "uncompressed_bytes": 65536}))
    touched = []
    original = zipfile.ZipFile.testzip
    def forbidden_crc(self):
        touched.append(True)
        raise AssertionError("CRC executed before declared decoded cap")
    zipfile.ZipFile.testzip = forbidden_crc
    try:
        reject("decoded_cap_checked_before_CRC", lambda: collector.authenticate_archive(
            raw, packed, pin(raw), {"archive_bytes": 65536, "uncompressed_bytes": 0}))
        assert touched == []
    finally:
        zipfile.ZipFile.testzip = original
    path = out / "size_fixture.bin"
    path.write_bytes(b"abc")
    original_open = Path.open
    def no_file_read(self, *args, **kwargs):
        if self == path:
            raise AssertionError("data read before size rejection")
        return original_open(self, *args, **kwargs)
    Path.open = no_file_read
    try:
        reject("expected_size_checked_before_read", lambda: collector.load_pin(out, {
            "path": path.name, "bytes": 2, "sha256": sha(b"ab")}))
        reject("absolute_size_cap_checked_before_read", lambda: collector.load_pin(out, {
            "path": path.name, "bytes": 134217729, "sha256": "0"*64}))
    finally:
        Path.open = original_open

def native_fixture(collector, kernel):
    job_id, unit = "ab-cd-ef", "hepta-runtime-job-ab-cd-ef"
    job_dir = "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/" + job_id
    expected = {"host": "rog", "executable": "/fixture/python", "argv_prefix": ["-I", "/fixture/driver.py"],
        "idempotency_keys": ["synthetic_fixture_"+str(i) for i in range(16)],
        "cpu_quota_percent": 100, "memory_max_bytes": 8589934592, "timeout_seconds": 600,
        "env": {"FIXTURE": "true"}, "execution_mode": "operator", "platform": "linux",
        "ack_loss_recovery": "original_unknown_plus_kernel_launch_and_durable_terminal_v1"}
    argv = expected["argv_prefix"] + ["--closure-sha256", "a"*64, "--chunk-index", "0"]
    request = {key: expected[key] for key in ("executable", "cpu_quota_percent", "memory_max_bytes",
               "timeout_seconds", "env", "execution_mode", "platform")}
    request.update(job_id=job_id, job_dir=job_dir, unit=unit, args=argv, request_digest="b"*64,
                   request_fingerprint="b"*64, launch_nonce="c"*32, terminal_publication_protocol=1)
    launch = {"backend": "systemd", "launcher_pid": None, "unit": unit}
    rr, lr = encode(request), encode(launch)
    def info(name, raw, inode):
        return {"path": job_dir+"/"+name, "size": len(raw), "sha256": sha(raw),
                "version": "1:%s:%s:3:4" % (inode, len(raw)), "mode": 384,
                "metadata": {"uid": 1000, "gid": 1000, "link_count": 1}}
    ri, li = info("request.json", rr, 2), info("launch.json", lr, 5)
    start = {"reused": False, "job": {"id": job_id, "unit": unit, "host": "rog",
        "remote_job_dir": job_dir, "idempotency_key": expected["idempotency_keys"][0],
        "executable": expected["executable"], "args": argv, "request_digest": "b"*64,
        "launch_state": "launched", "launch_error": None},
        "launch": {"backend": "systemd", "launcher_pid": None, "unit": unit, "ok": True}}
    status = {"job_id": job_id, "launch_nonce": "c"*32, "state": "succeeded", "exit_code": 0,
        "output_complete": True, "output_durable": True, "terminal_publication_confirmed": True,
        "timed_out": False, "cancelled": False, "log_truncated": {"stdout": False, "stderr": False},
        "log_synced": {"stdout": True, "stderr": True}, "log_errors": {"stdout": None, "stderr": None}}
    def authenticate(s=start, st=status, rawlaunch=lr):
        return collector.authenticate_native(s, rr, st, rawlaunch, ri, li, expected, "a"*64, 0)
    normal = accept("original_ACK_receipt_chain", authenticate)
    unknown = copy.deepcopy(start)
    unknown["job"].update(launch_state="launch_unknown", launch_error="Remote launch outcome unavailable")
    unknown["launch"] = {"job_id": job_id, "state": "launch_unknown", "outcome": "unknown",
         "status_authoritative": False, "automatic_retry": False, "reconcile_via": "process_status"}
    recovered = accept("original_UNKNOWN_receipt_chain_preserved", lambda: authenticate(s=unknown))
    assert recovered["mode"] == "original_ack_unknown_execution_evidence_recovered"
    assert unknown["launch"]["outcome"] == "unknown"
    wrong_status = {**status, "launch_nonce": "d"*32}
    reject("different_supervisor_nonce", lambda: authenticate(st=wrong_status))
    reject("missing_original_systemd_launch", lambda: authenticate(rawlaunch=encode({"backend": "detached"})))
    wrong_unknown = copy.deepcopy(unknown)
    wrong_unknown["launch"]["status_authoritative"] = True
    reject("UNKNOWN_cannot_be_rewritten_authoritative", lambda: authenticate(s=wrong_unknown))
    def metadata(raw, info_obj, inode):
        return {"path": info_obj["path"], "bytes": len(raw), "sha256": sha(raw), "device": 1, "inode": inode,
                "uid": 1000, "gid": 1000, "mode": 384, "mtime_ns": 3, "ctime_ns": 4}
    paths = ("KERNEL_BEFORE.json", "work/output/KERNEL_BEFORE.json", "work/output/KERNEL_AFTER.json", "KERNEL_AFTER.json")
    phases = ("driver_before_science", "worker_before_worlds", "worker_after_worlds", "driver_after_science")
    members = {"NATIVE_REQUEST.json": rr, "NATIVE_LAUNCH.json": lr}
    for i, (path, phase) in enumerate(zip(paths, phases)):
        snap = {"schema": "hepta.babyai.final.kernel_binding.v1", "phase": phase,
            "captured_before_first_model_or_world": i < 2, "no_job_start_or_limit_mutation_by_capture": True,
            "job_id": job_id, "unit": unit, "cgroup_path": "/fixture/"+unit+".service",
            "proc_cgroup_text": "0::/fixture/"+unit+".service\n", "cpu_max_text": "100000 100000\n",
            "cpu_quota": {"quota_microseconds": 100000, "period_microseconds": 100000},
            "memory_max_text": "8589934592\n", "memory_max_bytes": 8589934592,
            "mount": {"mount_root": "/", "mount_point": "/sys/fs/cgroup", "filesystem": "cgroup2"},
            "request": request, "launch": launch, "request_raw_utf8": rr.decode(), "launch_raw_utf8": lr.decode(),
            "request_digest": "b"*64, "launch_nonce": "c"*32, "request_pin": pin(rr), "launch_pin": pin(lr),
            "request_metadata": metadata(rr, ri, 2), "launch_metadata": metadata(lr, li, 5),
            "boot_id": "00000000-0000-0000-0000-000000000000", "monotonic_seconds": float(i+1),
            "pid": 10 if i in (0,3) else 11, "ppid": 9 if i in (0,3) else 10}
        members[path] = encode(snap)
    accept("ACK_and_four_kernel_snapshots", lambda: collector.authenticate_kernel_chain(members, normal, expected, kernel))
    accept("UNKNOWN_recovery_requires_same_kernel_chain", lambda: collector.authenticate_kernel_chain(members, recovered, expected, kernel))
    bad = dict(members)
    snap = json.loads(bad["work/output/KERNEL_BEFORE.json"])
    snap.update(cpu_max_text="max 100000\n")
    bad["work/output/KERNEL_BEFORE.json"] = encode(snap)
    reject("unlimited_actual_CPU_is_rejected", lambda: collector.authenticate_kernel_chain(bad, recovered, expected, kernel))
    bad = dict(members)
    snap = json.loads(bad["KERNEL_AFTER.json"])
    snap["launch_metadata"]["inode"] += 1
    bad["KERNEL_AFTER.json"] = encode(snap)
    reject("changed_original_launch_file_identity", lambda: collector.authenticate_kernel_chain(bad, recovered, expected, kernel))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preparation-freeze-sha256", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    freeze_raw = (here/"PREPARATION_FREEZE.json").read_bytes()
    assert sha(freeze_raw) == args.preparation_freeze_sha256
    freeze = json.loads(freeze_raw)
    assert freeze["zero_model_preflight_authorized"] is True and freeze["final_execution_authorized"] is False
    assert freeze["git_readback_all_sources_equal"] is True
    sources = {}
    for name in ("collector_fixtures.py", "collector.py", "authenticated_records.py", "kernel_binding.py"):
        sources[name] = (here/name).read_bytes()
        assert pin(sources[name]) == freeze["files"][name]
    out = Path(args.output)
    out.mkdir()
    try:
        core = module("fixture_core", sources["authenticated_records.py"], here/"authenticated_records.py")
        collector = module("fixture_collector", sources["collector.py"], here/"collector.py")
        kernel = module("fixture_kernel", sources["kernel_binding.py"], here/"kernel_binding.py")
        count_fixtures(core)
        archive_fixture(collector, out)
        native_fixture(collector, kernel)
        save(out/"RESULT.json", {"status": "passed", "checks": CHECKS, "check_count": len(CHECKS),
            "scope": "Synthetic file/record fixtures only, not model outcomes or native execution evidence",
            "source_freeze_sha256": args.preparation_freeze_sha256,
            "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
            "CPU_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
        print(json.dumps({"status": "passed", "checks": len(CHECKS), "new_worlds": 0}), flush=True)
    except BaseException as exc:
        save(out/"FAILURE.json", {"status": "failed", "type": type(exc).__name__, "message": str(exc),
             "completed_checks": CHECKS, "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
             "CPU_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL})
        raise

if __name__ == "__main__":
    main()
