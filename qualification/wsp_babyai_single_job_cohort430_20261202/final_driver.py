"""One fixed fresh-cohort native job, with sixteen synchronous scientific segments.

The original interrupted trial remains separate. No worlds before the new authorized closure.
"""
import argparse
import datetime
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import zipfile

START_WALL, START_CPU = time.monotonic(), time.process_time()
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
SOURCE_ROOT = Path(__file__).resolve().parent
ROOT = SOURCE_ROOT.parent
OUT = None
OWNED = False
SCIENCE_STARTED = False
SCIENCE_EXIT = None
CHILDREN = []
CAPTURED = {}
PINS = {}
CLOSURE = {}
CLOSURE_SHA = None
COHORT_INDEX = 2
SEGMENTS = []
LIMITS = {"whole": 1160, "setup_science": 1080, "archive": 67108864,
          "uncompressed": 100663296, "rss": 8589934592, "file": 134217728}
PYTHON = "/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/venv/bin/python"

def require(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def bad(v):
        raise RuntimeError("nonfinite JSON literal")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def bounded(path, expected=None, cap=134217728):
    path = Path(path)
    before = path.stat()
    require(path.is_file() and not path.is_symlink() and 0 <= before.st_size <= cap,
            "bounded regular input")
    if expected is not None:
        require(type(expected) is int and before.st_size == expected, "input size before read")
    with path.open("rb") as stream:
        raw = stream.read(before.st_size + 1)
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(len(raw) == before.st_size and all(getattr(before, f) == getattr(after, f) for f in fields),
            "input changed during read")
    return raw

def local_path(name):
    require(type(name) is str and name and not Path(name).is_absolute()
            and ".." not in Path(name).parts and "\\" not in name, "relative closure path")
    path = ROOT / name
    require(path.resolve().is_relative_to(ROOT), "closure input escaped root")
    return path

def save_bytes(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "exclusive output byte readback")
    return pin(raw)

def save(path, obj):
    return save_bytes(path, (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())

def file_pin(path):
    path = Path(path)
    before = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "file changed during hashing")
    return {"bytes": before.st_size, "sha256": h.hexdigest()}

def budget(phase="setup_science"):
    if time.monotonic() - START_WALL >= LIMITS[phase]:
        raise TimeoutError("fixed whole fresh-cohort deadline: " + phase)

def event(stage, **fields):
    raw = (json.dumps({"stage": stage, "UTC": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      **fields}, sort_keys=True, allow_nan=False) + "\n").encode()
    with (OUT / "EVENTS.jsonl").open("ab") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def module_from_bytes(name, raw, path):
    spec = importlib.util.spec_from_loader(name, loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def stop_child_bounded(child, row):
    """One local termination attempt, bounded by five seconds and the whole-job deadline."""
    require(row.get("termination_attempted") is not True, "never repeat uncertain child termination")
    row["termination_attempted"] = True
    end = min(START_WALL + LIMITS["whole"], time.monotonic() + 5.0)
    try:
        os.killpg(child.pid, signal.SIGKILL)
        row["killpg_delivered"] = True
    except ProcessLookupError:
        row["killpg_delivered"] = False
        row["process_group_already_absent"] = True
    remaining = end - time.monotonic()
    if remaining <= 0:
        row["termination_unresolved"] = True
        raise TimeoutError("no cooperative time remains to reap child")
    try:
        rc = child.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        row["termination_unresolved"] = True
        row["returned"] = False
        raise TimeoutError("child did not reap within the fixed cleanup budget")
    row.update(returned=True, returncode=rc, termination_unresolved=False)

def child_run(name, argv):
    budget()
    row = {"name": name, "requested": True, "returned": False, "returncode": None}
    CHILDREN.append(row)
    event("child_requested", **row)
    wall, cpu = time.monotonic(), time.process_time()
    child = None
    try:
        with (OUT / (name + ".stdout")).open("xb") as out, (OUT / (name + ".stderr")).open("xb") as err:
            child = subprocess.Popen(argv, stdout=out, stderr=err, env=os.environ.copy(), start_new_session=True)
            row["pid"] = child.pid
            try:
                rc = child.wait(timeout=max(0.001, START_WALL + LIMITS["setup_science"] - time.monotonic()))
                row.update(returned=True, returncode=rc)
            except subprocess.TimeoutExpired:
                row.update(timed_out=True,
                           work_accounting="Complete retained prefix; missing counters do not mean zero work.")
                stop_child_bounded(child, row)
                raise
            finally:
                if child.poll() is None and row.get("termination_attempted") is not True:
                    stop_child_bounded(child, row)
        require(rc == 0, name + " nonzero exit " + str(rc))
    finally:
        row["wall_seconds"] = time.monotonic() - wall
        row["parent_CPU_seconds"] = time.process_time() - cpu
        event("child_terminal_or_prefix", **row)

def unpack():
    raw = CAPTURED["QUALIFICATION_INPUTS.zip"]
    require(len(raw) <= LIMITS["archive"], "qualified input ZIP cap")
    work = OUT / "work"
    work.mkdir()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        require(len(infos) <= 128 and sum(i.file_size for i in infos) <= LIMITS["archive"],
                "qualified ZIP decoded/member caps before CRC")
        names = [i.filename for i in infos]
        require(len(names) == len(set(names)), "qualified ZIP duplicate member")
        for name in names:
            require(not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name,
                    "qualified input member path")
        require(z.testzip() is None, "qualified input ZIP CRC")
        manifest_raw = z.read("INPUT_MANIFEST.json")
        require(manifest_raw == CAPTURED["INPUT_MANIFEST.json"]
                and sha(manifest_raw) == CLOSURE["input_manifest_sha256"], "exact qualified manifest")
        manifest = parse(manifest_raw)
        require(set(names) == set(manifest["files"]) | {"INPUT_MANIFEST.json"}, "exact qualified input members")
        for name in names:
            budget()
            raw_member = z.read(name)
            if name != "INPUT_MANIFEST.json":
                require(pin(raw_member) == manifest["files"][name], "qualified member pin")
            save_bytes(work / name, raw_member)
    return work, manifest

def runtime_gate(actual, expected, native_raw):
    for key, wanted in expected["required_fields"].items():
        require(actual[key] == wanted, "actual fixed H runtime: " + key)
    require(actual["native_files"] == expected["native_files"], "actual native core inventory")
    require(set(expected["required_CPU_flags"]).issubset(set(actual["cpu"]["flags"].split())), "qualified CPU flags")
    wanted = {key: expected["all_native_files_manifest"][key] for key in ("bytes", "sha256")}
    require(pin(native_raw) == wanted and actual["all_native_files_manifest"] == wanted, "full135 native inventory")

def stable_inputs(work, manifest):
    for name, item in manifest["files"].items():
        budget()
        require(file_pin(work / name) == item, "qualified input changed after final work")
    rows = parse(CAPTURED["NATIVE_FILES.json"])["files"]
    for row in rows:
        budget()
        path = Path(row["path"])
        require(file_pin(path) == {k: row[k] for k in ("bytes", "sha256")}
                and str(path.resolve()) == row["resolved_path"], "native identity changed after final work")
    return len(rows)

def costs():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"parent_CPU_seconds": time.process_time() - START_CPU,
            "descendants_CPU_seconds": child.ru_utime + child.ru_stime - CHILD0.ru_utime - CHILD0.ru_stime,
            "wall_seconds": time.monotonic() - START_WALL,
            "parent_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "largest_descendant_rss_kib": child.ru_maxrss,
            "new_training_steps": 0, "new_LLM_calls": 0, "public_download_bytes": 0,
            "remote_upload_bytes": 0, "installs": 0, "new_cloud_allocations": 0, "GPU_seconds": 0,
            "final_model_and_world_counts": "Use scientific progress and endpoint counters; failed missing prefixes are unknown, never zero.",
            "scope": "Parent from stdlib entry plus all children; nested scientific costs are not additional totals. Original native wall includes interpreter startup."}

def run(closure_sha):
    global OUT, OWNED, SCIENCE_STARTED, SCIENCE_EXIT, CAPTURED, PINS, CLOSURE, CLOSURE_SHA
    require(sys.executable == PYTHON and sys.flags.isolated == 1
            and sys.dont_write_bytecode and sys.pycache_prefix == "/dev/null", "fixed isolated interpreter")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS"):
        require(os.environ.get(key) == "1", "process-local thread cap")
    raw = bounded(ROOT / "FRESH_COHORT430_CLOSURE.json", cap=1048576)
    require(sha(raw) == closure_sha, "caller-pinned separate-cohort closure")
    closure = parse(raw)
    require(closure["schema"] == "hepta.babyai.fresh_cohort.execution_closure.v1"
            and closure["execution_authorized"] is True and closure["backend"] == "H_CPU_FIXED"
            and closure["git_readback_all_sources_equal"] is True, "fresh-cohort execution remains locked")
    require(closure["final_design_sha256"] == "322a9adb26e3ecc5ec7edcccd2d22bfdc3c5c4439ee074553aa4e468fe4333de"
            and closure["new_training_steps"] == 0 and closure["no_backend_switch_after_first_world"] is True,
            "fixed new scientific scope")
    require(closure["activation"]["original_inference_retired"] is True
            and closure["activation"]["new_cohort_only_formal_inference"] is True
            and closure["activation"]["old_remaining_waves_permanently_undispatched"] == list(range(8, 16)),
            "no competing attempt, old-prefix replacement or further original-wave dispatch")
    require(closure["driver_limits"] == LIMITS and closure["cohort_index"] == COHORT_INDEX,
            "fixed whole-job resource/cohort budget")
    expected = closure["native_execution"]
    require(expected["host"] == "rog" and expected["executable"] == PYTHON
            and expected["timeout_seconds"] == 1200 and expected["cpu_quota_percent"] == 100
            and expected["memory_max_bytes"] == LIMITS["rss"] and expected["native_task_count"] == 1
            and expected["cohort_index"] == COHORT_INDEX, "fixed one-job native resources")
    for name, item in closure["pinned_files"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name,
                "captured name")
        captured = bounded(local_path(item["path"]), item["bytes"])
        require(pin(captured) == {k: item[k] for k in ("bytes", "sha256")}, "frozen closure input: " + name)
        CAPTURED[name] = captured
    require(CAPTURED["final_driver.py"] == Path(__file__).read_bytes(), "executed driver exact source")
    require(sorted(closure["archived_source_names"]) == sorted(CAPTURED), "all captured inputs archived once")
    design = parse(CAPTURED["FINAL_DESIGN.json"])
    require(sha(CAPTURED["FINAL_DESIGN.json"]) == closure["final_design_sha256"]
            and sha(CAPTURED["SEEDS.json"]) == design["seed_contract"]["seed_file_sha256"]
            and parse(CAPTURED["SEEDS.json"]) == list(range(4300000, 4301024)), "exact full fresh seed file")
    PINS, CLOSURE, CLOSURE_SHA = closure["pinned_files"], closure, closure_sha
    OUT = ROOT / "fresh_cohort430_execution_v1"
    OUT.mkdir()
    OWNED = True
    save_bytes(OUT / "FINAL_CLOSURE.json", raw)
    for name, captured in CAPTURED.items():
        save_bytes(OUT / "FROZEN_SOURCE" / name, captured)
    kernel = module_from_bytes("fresh_frozen_kernel_binding", CAPTURED["kernel_binding.py"],
                               OUT / "FROZEN_SOURCE" / "kernel_binding.py")
    argv = kernel.expected_args(expected, closure_sha, 0)
    require(sys.orig_argv[0] == PYTHON and sys.orig_argv[1:] == argv,
            "actual interpreter command equals the single original whole-cohort request")
    before = kernel.capture(expected, argv, "driver_before_science")
    save(OUT / "KERNEL_BEFORE.json", before)
    save_bytes(OUT / "NATIVE_REQUEST.json", before["request_raw_utf8"].encode())
    save_bytes(OUT / "NATIVE_LAUNCH.json", before["launch_raw_utf8"].encode())
    save(OUT / "INTENT.json", {"closure_sha256": closure_sha, "cohort_index": COHORT_INDEX,
         "segment_indices": list(range(16)), "original_job_id": before["job_id"],
         "original_request_digest": before["request_digest"], "original_launch_nonce": before["launch_nonce"],
         "new_model_forwards_before_intent": 0, "new_cohort_worlds_before_intent": 0,
         "new_training_steps": 0, "automatic_replay": False})
    work, manifest = unpack()
    runtime_dir = OUT / "runtime"
    child_run("RUNTIME_INVENTORY", [PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
         str(OUT / "FROZEN_SOURCE" / "runtime_inventory.py"), "--output", str(runtime_dir)])
    runtime_raw = bounded(runtime_dir / "RUNTIME_IDENTITY.json", cap=1048576)
    native_raw = bounded(runtime_dir / "NATIVE_FILES.json", cap=1048576)
    runtime_gate(parse(runtime_raw), parse(CAPTURED["EXPECTED_RUNTIME.json"]), native_raw)
    save(OUT / "PRE_MODEL_SEAL.json", {"closure_sha256": closure_sha, "cohort_index": COHORT_INDEX,
         "seeds": list(range(4300000, 4301024)), "segment_indices": list(range(16)),
         "profile": closure["fixed_profile"], "runtime_identity_sha256": sha(runtime_raw),
         "input_manifest_sha256": closure["input_manifest_sha256"], "new_final_worlds_before_seal": 0,
         "new_model_forwards_before_seal": 0, "new_training_steps": 0,
         "original_kernel_binding_sha256": file_pin(OUT / "KERNEL_BEFORE.json")["sha256"]})
    (OUT / "segments").mkdir()
    SCIENCE_STARTED = True
    try:
        for index in range(16):
            budget()
            segment = OUT / "segments" / ("segment%02d" % index)
            segment.mkdir()
            name = "SCIENCE_%02d" % index
            row = {"chunk_index": index, "requested": True, "complete": False,
                   "seeds": list(range(4300000 + 64*index, 4300000 + 64*(index+1)))}
            SEGMENTS.append(row)
            save(segment / "INTENT.json", {**row, "closure_sha256": closure_sha,
                 "previous_complete_segment_indices": [r["chunk_index"] for r in SEGMENTS[:-1] if r["complete"]],
                 "shared_immutable_input_root": str(work), "source_captured_once": True})
            event("fixed_segment_requested", **row)
            child_run(name, [PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
                 str(OUT / "FROZEN_SOURCE" / "final_worker.py"), "--root", str(work),
                 "--output", str(segment / "output"), "--captured-root", str(OUT / "FROZEN_SOURCE"),
                 "--inventory", str(runtime_dir / "RUNTIME_IDENTITY.json"),
                 "--closure", str(OUT / "FINAL_CLOSURE.json"), "--closure-sha256", closure_sha,
                 "--chunk-index", str(index), "--deadline-monotonic", str(START_WALL + LIMITS["setup_science"])])
            result = parse(bounded(segment / "output" / "RESULT.json", cap=1048576))
            require(result["status"] == "complete" and result["all_15_labels_complete"] is True
                    and result["chunk_index"] == index and result["closure_sha256"] == closure_sha
                    and result["seeds"] == row["seeds"] and result["new_training_steps"] == 0
                    and result["actual_final_episode_instances"] == 1408,
                    "complete fixed scientific segment")
            row.update(complete=True, result_pin=file_pin(segment / "output" / "RESULT.json"),
                       child_pid=CHILDREN[-1]["pid"], child_name=name)
            save(segment / "COMPLETE.json", row)
            event("fixed_segment_complete", **row)
        SCIENCE_EXIT = 0
    finally:
        if SCIENCE_EXIT is None and CHILDREN and CHILDREN[-1]["name"].startswith("SCIENCE_"):
            SCIENCE_EXIT = CHILDREN[-1]["returncode"]
        save(OUT / "SEGMENT_PROGRESS.json", {"cohort_index": COHORT_INDEX, "segments": SEGMENTS,
             "completed": sum(r["complete"] for r in SEGMENTS), "new_training_steps": 0,
             "missing_work_is_unknown_never_zero": True})
        after = kernel.capture(expected, argv, "driver_after_science")
        save(OUT / "KERNEL_AFTER.json", after)
        kernel.same_binding(before, after)
    require(len(SEGMENTS) == 16 and all(r["complete"] for r in SEGMENTS), "whole fresh cohort complete")
    count = stable_inputs(work, manifest)
    event("all_inputs_stable_after_science", native_files=count)
    runtime_after = OUT / "runtime_after"
    child_run("RUNTIME_INVENTORY_AFTER", [PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
         str(OUT / "FROZEN_SOURCE" / "runtime_inventory.py"), "--output", str(runtime_after)])
    runtime_gate(parse(bounded(runtime_after / "RUNTIME_IDENTITY.json", cap=1048576)),
                 parse(CAPTURED["EXPECTED_RUNTIME.json"]),
                 bounded(runtime_after / "NATIVE_FILES.json", cap=1048576))
    require(max(costs()["parent_max_rss_kib"], costs()["largest_descendant_rss_kib"]) * 1024 <= LIMITS["rss"],
            "posthoc observed-RSS acceptance ceiling")
    return {"status": "fresh_cohort_complete", "cohort_index": COHORT_INDEX, "all16_segments_complete": True,
            "all15_complete": True, "actual_final_episode_instances": 22528, "model_constructors": 96,
            "segment_results": [r["result_pin"] for r in SEGMENTS],
            "runtime_identity_sha256": sha(runtime_raw), "input_manifest_sha256": closure["input_manifest_sha256"]}

def package(outcome, error):
    budget("whole")
    source_errors = []
    for name, item in PINS.items():
        expected = {k: item[k] for k in ("bytes", "sha256")}
        try:
            current = file_pin(local_path(item["path"]))
            if current != expected:
                source_errors.append({"name": name, "expected": expected, "actual": current})
        except BaseException as exc:
            source_errors.append({"name": name, "exception_type": type(exc).__name__})
        require(file_pin(OUT / "FROZEN_SOURCE" / name) == expected, "initial captured source changed")
    save(OUT / "SOURCE_STABILITY.json", {"all_source_files_unchanged": not source_errors,
         "source_errors": source_errors, "archived_source": "Exact bytes captured before this chunk."})
    if source_errors:
        outcome = {**outcome, "status": "fresh_cohort_incomplete", "source_identity_failure": True}
        if error is None:
            error = {"type": "SourceIdentityChanged", "source_errors": source_errors}
    receipt = {"schema": "hepta.babyai.fresh_cohort.h_receipt.v1", "closure_sha256": CLOSURE_SHA,
        "cohort_index": COHORT_INDEX, "segments": SEGMENTS, "outcome": outcome, "error": error, "science_started": SCIENCE_STARTED,
        "science_exit_code": SCIENCE_EXIT, "children": CHILDREN, "cost": costs(),
        "automatic_replay": False, "failed_prefix_not_zero_work": True}
    save(OUT / "H_RECEIPT.json", receipt)
    included = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file() or path.name in ("FINAL_EVIDENCE.zip", "PACK_RECEIPT.json", "MANIFEST.json"):
            continue
        rel = path.relative_to(OUT)
        if "__pycache__" in rel.parts or rel.parts[0] == "work":
            continue
        included.append({"path": rel.as_posix(), **file_pin(path)})
    require(len(included) < 2048, "evidence member cap")
    save(OUT / "MANIFEST.json", {"schema": "hepta-artifact-manifest-v1", "files": included})
    rows = included + [{"path": "MANIFEST.json", **file_pin(OUT / "MANIFEST.json")}]
    total = sum(row["bytes"] for row in rows)
    require(total <= LIMITS["uncompressed"], "uncompressed evidence cap; prefix preserved")
    start_wall, start_cpu = time.monotonic(), time.process_time()
    target = OUT / "FINAL_EVIDENCE.zip"
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for row in rows:
            budget("whole")
            path = OUT / row["path"]
            require(file_pin(path) == {k: row[k] for k in ("bytes", "sha256")}, "member stable before compression")
            z.write(path, row["path"])
    require(target.stat().st_size <= LIMITS["archive"], "compressed cap; oversized artifact preserved")
    with zipfile.ZipFile(target) as z:
        infos = z.infolist()
        require(len(infos) == len(rows) and sum(i.file_size for i in infos) == total,
                "readback declared decoded extent")
        require(z.testzip() is None and set(z.namelist()) == {row["path"] for row in rows},
                "complete archive CRC and member set")
        for row in rows:
            budget("whole")
            require(pin(z.read(row["path"])) == {k: row[k] for k in ("bytes", "sha256")}, "member readback")
    budget("whole")
    rss_ok = max(costs()["parent_max_rss_kib"], costs()["largest_descendant_rss_kib"]) * 1024 <= LIMITS["rss"]
    packed = {"archive": file_pin(target), "members": len(rows), "uncompressed_bytes": total,
        "complete_member_readback": True, "science_status": outcome.get("status"),
        "posthoc_RSS_acceptance": rss_ok, "pack_CPU_seconds": time.process_time() - start_cpu,
        "pack_wall_seconds": time.monotonic() - start_wall, "whole_cost": costs(),
        "archive_contains_private_provider_lineage": True}
    save(OUT / "PACK_RECEIPT.json", packed)
    require(rss_ok, "post-package observed-RSS ceiling")
    print(json.dumps(packed, sort_keys=True), flush=True)
    return error is None and not source_errors and outcome.get("status") == "fresh_cohort_complete"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--closure-sha256", required=True)
    args = parser.parse_args()
    outcome, error = {"status": "fresh_cohort_incomplete"}, None
    try:
        outcome = run(args.closure_sha256)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2000],
                 "science_started": SCIENCE_STARTED, "science_exit_code": SCIENCE_EXIT,
                 "segments": SEGMENTS, "children": CHILDREN, "cost": costs(),
                 "missing_work_is_unknown_never_zero": True}
        if OWNED:
            save(OUT / "FAILURE.json", error)
    accepted = False
    if OWNED:
        try:
            accepted = package(outcome, error)
        except BaseException as exc:
            save(OUT / "PACKAGE_FAILURE.json", {"type": type(exc).__name__, "message": str(exc)[:2000],
                 "original_error": error, "segments": SEGMENTS, "children": CHILDREN, "cost": costs(),
                 "complete_prefix_retained": True, "automatic_replay": False})
    if not accepted:
        raise SystemExit(2)

if __name__ == "__main__":
    main()
