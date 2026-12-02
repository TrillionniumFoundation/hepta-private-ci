"""Synthetic source checks for one native cohort scope; no models, worlds or processes."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

START_WALL, START_CPU = time.monotonic(), time.process_time()

def raw(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def pin(value):
    return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source, inputs, output = map(Path, (args.source, args.inputs, args.output))
    output.mkdir()
    C = module("synthetic_fresh_collector", source / "collector.py")
    K = module("synthetic_fresh_kernel", source / "kernel_binding.py")
    A = module("synthetic_fresh_records", source / "authenticated_records.py")
    checks = []

    def passed(name, thunk):
        value = thunk()
        checks.append({"case": name, "accepted": True, "expected": "accept"})
        return value

    def rejected(name, thunk):
        try:
            thunk()
        except (ValueError, RuntimeError, KeyError) as exc:
            checks.append({"case": name, "accepted": False, "expected": "reject",
                           "exception": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("invalid synthetic case accepted: " + name)

    family = (source / "FAMILY.design.json").read_bytes()
    endpoints = (inputs / "ENDPOINTS.json").read_bytes()
    selected = (inputs / "SIX_SELECTION_LINEAGE.json").read_bytes()
    six = (inputs / "SIX_FAMILY_COMPLETE.json").read_bytes()
    passed("exact_new_family_and_unchanged15_identities", lambda: A.fixed_bindings(family, endpoints, selected, six))
    rejected("old_cohort_family_cannot_substitute", lambda: A.fixed_bindings(
        (inputs / "OLD_FAMILY.json").read_bytes(), endpoints, selected, six))
    closure_sha = "c" * 64
    expected = {"host": "rog", "executable": "/synthetic/python",
                "argv_prefix": ["-I", "-B", "-X", "pycache_prefix=/dev/null", "/synthetic/driver.py"],
                "idempotency_key": "synthetic-single-native-cohort", "cohort_index": 2, "native_task_count": 1,
                "cpu_quota_percent": 100, "memory_max_bytes": 8589934592, "timeout_seconds": 1200,
                "env": {"OMP_NUM_THREADS": "1"}, "execution_mode": "operator", "platform": "linux",
                "ack_loss_recovery": "original_unknown_plus_kernel_launch_and_durable_terminal_v1"}
    argv = expected["argv_prefix"] + ["--closure-sha256", closure_sha]
    assert all(K.expected_args(expected, closure_sha, index) == argv for index in range(16))
    checks.append({"case": "all16_segments_share_one_exact_native_argv", "accepted": True, "expected": "accept"})
    for bad in (True, -1, 16):
        rejected("invalid_segment_index_%r" % bad, lambda bad=bad: K.expected_args(expected, closure_sha, bad))

    job_id = "abc-123-def"
    unit = "hepta-runtime-job-" + job_id
    job_dir = "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/" + job_id
    request = {"job_id": job_id, "job_dir": job_dir, "unit": unit,
               "executable": expected["executable"], "args": argv, "request_digest": "a"*64,
               "request_fingerprint": "a"*64, "launch_nonce": "b"*32, "terminal_publication_protocol": 1}
    for key in ("cpu_quota_percent", "memory_max_bytes", "timeout_seconds", "env", "execution_mode", "platform"):
        request[key] = copy.deepcopy(expected[key])
    launch = {"backend": "systemd", "launcher_pid": None, "unit": unit}
    request_raw, launch_raw = raw(request), raw(launch)

    def metadata(value, name, inode):
        info = {"path": job_dir + "/" + name, "bytes": len(value), "sha256": pin(value)["sha256"],
                "device": 100, "inode": inode, "uid": 1000, "gid": 1000, "mode": 384,
                "mtime_ns": 1796210000123456789, "ctime_ns": 1796210000123456789}
        official = {"path": info["path"], "size": info["bytes"], "sha256": info["sha256"], "mode": 384,
                    "version": "%s:%s:%s:%s:%s" % (info["device"], info["inode"], info["bytes"],
                                                   info["mtime_ns"], info["ctime_ns"]),
                    "metadata": {"uid": 1000, "gid": 1000, "link_count": 1}}
        return info, official

    request_meta, request_info = metadata(request_raw, "request.json", 101)
    launch_meta, launch_info = metadata(launch_raw, "launch.json", 102)
    start = {"reused": False, "job": {"id": job_id, "host": "rog", "idempotency_key": expected["idempotency_key"],
             "remote_job_dir": job_dir, "unit": unit, "request_digest": request["request_digest"],
             "executable": expected["executable"], "args": argv, "launch_state": "launched", "launch_error": None},
             "launch": {"backend": "systemd", "launcher_pid": None, "ok": True, "unit": unit}}
    status = {"job_id": job_id, "launch_nonce": request["launch_nonce"], "state": "succeeded", "exit_code": 0,
              "output_complete": True, "output_durable": True, "terminal_publication_confirmed": True,
              "timed_out": False, "cancelled": False,
              "log_truncated": {"stdout": False, "stderr": False},
              "log_synced": {"stdout": True, "stderr": True}, "log_errors": {"stdout": None, "stderr": None}}

    def auth(s=start, st=status, req=request_raw):
        return C.authenticate_native(s, req, st, launch_raw, request_info, launch_info, expected, closure_sha)

    native = passed("one_acknowledged_original_native_chain", auth)
    unknown = copy.deepcopy(start)
    unknown["job"]["launch_state"] = "launch_unknown"
    unknown["job"]["launch_error"] = "Remote launch outcome unavailable"
    unknown["launch"] = {"job_id": job_id, "state": "launch_unknown", "outcome": "unknown",
                         "status_authoritative": False, "automatic_retry": False, "reconcile_via": "process_status"}
    passed("original_unknown_retained_with_complete_chain", lambda: auth(s=unknown))
    malformed = copy.deepcopy(unknown)
    malformed["launch"]["automatic_retry"] = True
    rejected("unknown_replay_flag_rejected", lambda: auth(s=malformed))
    wrong_status = copy.deepcopy(status)
    wrong_status["launch_nonce"] = "d" * 32
    rejected("different_supervisor_nonce", lambda: auth(st=wrong_status))
    wrong_status = copy.deepcopy(status)
    wrong_status["output_durable"] = False
    rejected("missing_durable_terminal", lambda: auth(st=wrong_status))
    wrong_request = copy.deepcopy(request)
    wrong_request["args"] = argv + ["--chunk-index", "0"]
    rejected("old_perchunk_native_argv", lambda: auth(req=raw(wrong_request)))

    phases = ["driver_before_science"]
    phases += [p for _ in range(16) for p in ("worker_before_worlds", "worker_after_worlds")]
    phases += ["driver_after_science"]
    paths = ["KERNEL_BEFORE.json"]
    paths += ["segments/segment%02d/output/KERNEL_%s.json" % (i, side)
              for i in range(16) for side in ("BEFORE", "AFTER")]
    paths += ["KERNEL_AFTER.json"]
    members = {"NATIVE_REQUEST.json": request_raw, "NATIVE_LAUNCH.json": launch_raw}
    cg = "/user.slice/user-1000.slice/user@1000.service/app.slice/" + unit + ".service"
    children = [{"name": "RUNTIME_INVENTORY", "pid": 2000, "requested": True, "returned": True, "returncode": 0}]
    children += [{"name": "SCIENCE_%02d" % i, "pid": 1001+i, "requested": True, "returned": True, "returncode": 0}
                 for i in range(16)]
    children += [{"name": "RUNTIME_INVENTORY_AFTER", "pid": 2001, "requested": True, "returned": True, "returncode": 0}]
    for position, (path, phase) in enumerate(zip(paths, phases)):
        parent = position in (0, 33)
        pid = 1000 if parent else 1001+(position-1)//2
        snapshot = {"schema": "hepta.babyai.final.kernel_binding.v1", "phase": phase,
                    "captured_before_first_model_or_world": phase in ("driver_before_science", "worker_before_worlds"),
                    "no_job_start_or_limit_mutation_by_capture": True, "pid": pid, "ppid": 999 if parent else 1000,
                    "boot_id": "00000000-0000-0000-0000-000000000000", "job_id": job_id, "unit": unit,
                    "cgroup_path": cg, "proc_cgroup_text": "0::" + cg + "\n",
                    "cpu_max_text": "100000 100000\n", "cpu_quota": {"quota_microseconds": 100000, "period_microseconds": 100000},
                    "memory_max_text": "8589934592\n", "memory_max_bytes": 8589934592,
                    "mount": {"mount_root": "/", "mount_point": "/sys/fs/cgroup", "filesystem": "cgroup2"},
                    "request": request, "launch": launch, "request_raw_utf8": request_raw.decode(),
                    "launch_raw_utf8": launch_raw.decode(), "request_digest": request["request_digest"],
                    "launch_nonce": request["launch_nonce"], "request_pin": pin(request_raw), "launch_pin": pin(launch_raw),
                    "request_metadata": request_meta, "launch_metadata": launch_meta, "monotonic_seconds": position}
        members[path] = raw(snapshot)
    members["H_RECEIPT.json"] = raw({"children": children})
    passed("complete34_snapshots_one_parent16_children", lambda: C.authenticate_kernel_chain(members, native, expected, K))

    def changed_snapshot(path, key, value):
        clone = copy.deepcopy(members)
        snapshot = json.loads(clone[path])
        snapshot[key] = value
        clone[path] = raw(snapshot)
        return clone

    for name, path, key, value in (
        ("wrong_cpu_hard_limit", paths[5], "cpu_max_text", "200000 100000\n"),
        ("wrong_memory_hard_limit", paths[5], "memory_max_bytes", 4294967296),
        ("wrong_actual_child_ancestry", paths[5], "ppid", 9999),
        ("backwards_segment_clock", paths[7], "monotonic_seconds", 0),
        ("native_file_version_not_same_inode", paths[5], "request_metadata", {**request_meta, "inode": 9999}),
    ):
        bad = changed_snapshot(path, key, value)
        rejected(name, lambda bad=bad: C.authenticate_kernel_chain(bad, native, expected, K))
    missing = copy.deepcopy(members)
    del missing[paths[-1]]
    rejected("missing_whole_after_snapshot", lambda: C.authenticate_kernel_chain(missing, native, expected, K))

    source_files = {"synthetic_source.txt": b"synthetic-source"}
    closure = {"_raw": b"synthetic-complete-closure", "archived_source_names": list(source_files),
               "fixed_profile": {"synthetic": True}, "input_manifest_sha256": "e"*64}
    members["FINAL_CLOSURE.json"] = closure["_raw"]
    members["FROZEN_SOURCE/synthetic_source.txt"] = source_files["synthetic_source.txt"]
    members["SOURCE_STABILITY.json"] = raw({"all_source_files_unchanged": True, "source_errors": []})
    native_raw = b"[]\n"
    runtime = {"python": "synthetic", "native_files": [], "all_native_files_manifest": pin(native_raw)}
    expected_runtime = {"required_fields": {"python": "synthetic"}, "native_files": [],
                        "all_native_files_manifest": pin(native_raw)}
    for directory in ("runtime", "runtime_after"):
        members[directory+"/RUNTIME_IDENTITY.json"] = raw(runtime)
        members[directory+"/NATIVE_FILES.json"] = native_raw
    members["PRE_MODEL_SEAL.json"] = raw({"closure_sha256": closure_sha, "cohort_index": 2,
        "seeds": list(range(4300000, 4301024)), "segment_indices": list(range(16)),
        "profile": closure["fixed_profile"], "new_final_worlds_before_seal": 0,
        "new_model_forwards_before_seal": 0, "new_training_steps": 0,
        "runtime_identity_sha256": pin(raw(runtime))["sha256"],
        "input_manifest_sha256": closure["input_manifest_sha256"],
        "original_kernel_binding_sha256": pin(members["KERNEL_BEFORE.json"])["sha256"]})
    segments = []
    for index in range(16):
        path = "segments/segment%02d/" % index
        members[path+"output/RESULT.json"] = raw({"synthetic_segment": index})
        row = {"chunk_index": index, "requested": True, "complete": True,
               "child_name": "SCIENCE_%02d" % index, "child_pid": 1001+index,
               "result_pin": pin(members[path+"output/RESULT.json"])}
        segments.append(row)
        members[path+"COMPLETE.json"] = raw(row)
        members[path+"INTENT.json"] = raw({"chunk_index": index, "closure_sha256": closure_sha,
            "previous_complete_segment_indices": list(range(index)), "source_captured_once": True})
    outcome = {"status": "fresh_cohort_complete", "all16_segments_complete": True, "all15_complete": True,
               "actual_final_episode_instances": 22528, "model_constructors": 96,
               "segment_results": [r["result_pin"] for r in segments]}
    members["H_RECEIPT.json"] = raw({"schema": "hepta.babyai.fresh_cohort.h_receipt.v1",
        "closure_sha256": closure_sha, "cohort_index": 2, "outcome": outcome, "error": None,
        "science_exit_code": 0, "automatic_replay": False, "segments": segments, "children": children})
    members["SEGMENT_PROGRESS.json"] = raw({"cohort_index": 2, "completed": 16, "new_training_steps": 0,
                                           "segments": segments})
    passed("whole_cohort_complete_shared_source_once",
           lambda: C.authenticate_whole_source(members, closure, closure_sha, source_files, expected_runtime))
    for name, path, key, value in (
        ("missing_preceding_segment_barrier", "segments/segment07/INTENT.json", "previous_complete_segment_indices", [0]),
        ("wrong_full_cohort_seed_interval", "PRE_MODEL_SEAL.json", "seeds", list(range(4200000, 4201024))),
        ("only15_complete_segments", "SEGMENT_PROGRESS.json", "completed", 15),
        ("shared_source_drift", "SOURCE_STABILITY.json", "all_source_files_unchanged", False),
    ):
        bad = copy.deepcopy(members)
        value_before = json.loads(bad[path]); value_before[key] = value; bad[path] = raw(value_before)
        rejected(name, lambda bad=bad: C.authenticate_whole_source(bad, closure, closure_sha, source_files, expected_runtime))
    assert not any(name == "torch" or name.startswith("torch.") or name == "gymnasium"
                   or name.startswith("gymnasium.") for name in sys.modules)
    report = {"schema": "hepta.babyai.fresh_cohort.synthetic_checks.v1",
              "status": "SYNTHETIC_SOURCE_CHECKS_PASS", "cases": checks, "case_count": len(checks),
              "new_model_forwards": 0, "new_activations": 0, "new_worlds": 0, "new_optimizer_steps": 0,
              "actual_OS_processes_or_signals_by_fixture": 0, "actual_cgroup_capture_calls": 0,
              "metadata_is_explicitly_synthetic": True, "not_an_actual_runtime_qualification": True,
              "CPU_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result = raw(report)
    with (output/"RESULT.json").open("xb") as stream:
        stream.write(result)
        stream.flush()
        os.fsync(stream.fileno())
    assert (output/"RESULT.json").read_bytes() == result
    print(json.dumps({"status": report["status"], "cases": len(checks), "result": pin(result)}), flush=True)

if __name__ == "__main__":
    main()
