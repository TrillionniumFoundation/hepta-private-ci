"""One immutable H CPU single-row qualification; no training/final worlds or retries."""
import argparse
import datetime
import hashlib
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
HERE = Path(__file__).resolve().parent
OUT = HERE / "execution_v1"
OWNED = False
SCIENCE_EXIT = None
SCIENCE_STARTED = False
CHILDREN = []
FROZEN_SOURCE_BYTES = {}
FROZEN_FILE_PINS = {}
REQUEST = "wsp3fa-babyai-single-row-h-cpu-qualification-20261202-v1"
PYTHON = "/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/venv/bin/python"
LIMITS = {"whole": 1160, "setup_science": 1080, "archive": 67108864,
          "uncompressed": 100663296, "rss": 8589934592}

def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()

def file_pin(path):
    path = Path(path)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return {"bytes": path.stat().st_size, "sha256": h.hexdigest()}

def save(path, value):
    b = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != b:
        raise RuntimeError("disk readback mismatch")
    return {"bytes": len(b), "sha256": sha_bytes(b)}

def event(stage, **fields):
    b = (json.dumps({"stage": stage, "UTC": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    **fields}, sort_keys=True, allow_nan=False) + "\n").encode()
    with (OUT / "EVENTS.jsonl").open("ab") as f:
        f.write(b); f.flush(); os.fsync(f.fileno())

def budget(end="setup_science"):
    if time.monotonic() - START_WALL >= LIMITS[end]:
        raise TimeoutError("frozen H qualification deadline: " + end)

def same(path, pin):
    if file_pin(path) != pin:
        raise RuntimeError("immutable file identity: " + str(path))

def child_run(name, argv):
    budget()
    row = {"name": name, "requested": True, "returned": False, "returncode": None}
    CHILDREN.append(row)
    event("child_requested", **row)
    wall, cpu = time.monotonic(), time.process_time()
    p = None
    try:
        with (OUT / (name + ".stdout")).open("xb") as out, (OUT / (name + ".stderr")).open("xb") as err:
            p = subprocess.Popen(argv, stdout=out, stderr=err, env=os.environ.copy(), start_new_session=True)
            row["pid"] = p.pid
            try:
                rc = p.wait(timeout=max(0.001, START_WALL + LIMITS["setup_science"] - time.monotonic()))
                row.update(returned=True, returncode=rc)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                row.update(returned=True, returncode=p.returncode, timed_out=True,
                           partial_science_cost="Preserve all prefixes; absence of a counter is not zero work.")
                raise
            finally:
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
        if rc:
            raise RuntimeError(name + " exited nonzero: " + str(rc))
        return rc
    finally:
        row["wall_seconds"] = time.monotonic() - wall
        row["parent_CPU_seconds"] = time.process_time() - cpu
        event("child_terminal_or_prefix", **row)

def unpack(pin):
    source = HERE / "QUALIFICATION_INPUTS.zip"
    same(source, pin)
    raw = source.read_bytes()
    if len(raw) > LIMITS["archive"]:
        raise RuntimeError("input size cap")
    with (OUT / "FROZEN_INPUTS.zip").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    work = OUT / "work"
    work.mkdir()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or z.testzip() is not None:
            raise RuntimeError("input ZIP integrity")
        manifest_raw = z.read("INPUT_MANIFEST.json")
        manifest = json.loads(manifest_raw)
        if set(names) != set(manifest["files"]) | {"INPUT_MANIFEST.json"}:
            raise RuntimeError("input member set")
        if sum(i.file_size for i in z.infolist()) > LIMITS["archive"]:
            raise RuntimeError("decoded input cap")
        for name in names:
            budget()
            if Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
                raise RuntimeError("input member path")
            data = z.read(name)
            if name != "INPUT_MANIFEST.json":
                if {"bytes": len(data), "sha256": sha_bytes(data)} != manifest["files"][name]:
                    raise RuntimeError("input member pin: " + name)
            dest = work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
    return work, manifest, sha_bytes(manifest_raw)

def runtime_gate(actual, expected, native_path):
    for key, value in expected["required_fields"].items():
        if actual[key] != value:
            raise RuntimeError("H runtime field mismatch: " + key)
    if actual["native_files"] != expected["native_files"]:
        raise RuntimeError("H named native identities")
    if not set(expected["required_CPU_flags"]).issubset(set(actual["cpu"]["flags"].split())):
        raise RuntimeError("H required CPU flags")
    declared = expected["all_native_files_manifest"]
    same(native_path, {k: declared[k] for k in ("bytes", "sha256")})
    if actual["all_native_files_manifest"] != {k: declared[k] for k in ("bytes", "sha256")}:
        raise RuntimeError("H full native manifest mismatch")

def check_stable_inputs(work, manifest):
    for name, pin in manifest["files"].items():
        budget()
        same(work / name, pin)
    native = json.loads((work / "NATIVE_FILES.json").read_bytes())
    for item in native["files"]:
        budget()
        path = Path(item["path"])
        same(path, {k: item[k] for k in ("bytes", "sha256")})
        if str(path.resolve()) != item["resolved_path"]:
            raise RuntimeError("native target changed")
    return len(native["files"])

def costs():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"parent_CPU_seconds": time.process_time() - START_CPU,
            "descendants_CPU_seconds": child.ru_utime + child.ru_stime - CHILD0.ru_utime - CHILD0.ru_stime,
            "wall_seconds": time.monotonic() - START_WALL,
            "parent_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "largest_descendant_rss_kib": child.ru_maxrss,
            "new_training_steps": 0, "new_final_worlds": 0, "new_LLM_calls": 0,
            "public_download_bytes": 0, "new_remote_upload_bytes": 0, "installs": 0,
            "new_cloud_allocations": 0, "GPU_seconds": 0, "billed_amount": None,
            "scope": "Parent and all child work from main-file standard-library import completion; initial interpreter/import startup excluded here but full H supervisor wall timing retained separately."}

def run(freeze_sha):
    global OWNED, SCIENCE_STARTED, SCIENCE_EXIT, FROZEN_SOURCE_BYTES, FROZEN_FILE_PINS
    if sys.executable != PYTHON or sys.flags.isolated != 1 or not sys.dont_write_bytecode or sys.pycache_prefix != "/dev/null":
        raise RuntimeError("frozen isolated interpreter command")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        if os.environ.get(key) != "1":
            raise RuntimeError("frozen process-local thread environment: " + key)
    raw = (HERE / "SOURCE_FREEZE.json").read_bytes()
    if sha_bytes(raw) != freeze_sha:
        raise RuntimeError("source freeze argument")
    freeze = json.loads(raw)
    if freeze["execution_authorized"] is not True or freeze["git_readback_all_files_equal"] is not True:
        raise RuntimeError("source not execution-ready")
    for name, pin in freeze["files"].items():
        captured = (HERE / name).read_bytes()
        if {"bytes": len(captured), "sha256": sha_bytes(captured)} != pin:
            raise RuntimeError("captured frozen source mismatch: " + name)
        FROZEN_SOURCE_BYTES[name] = captured
    FROZEN_FILE_PINS = dict(freeze["files"])
    if freeze["request_id"] != REQUEST:
        raise RuntimeError("request identity")
    OUT.mkdir()
    OWNED = True
    with (OUT / "SOURCE_FREEZE.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    save(OUT / "INTENT.json", {"request": REQUEST, "source_freeze_sha256": freeze_sha,
         "source_commit": freeze["commit"], "backend_fixed_before_scores": True,
         "new_model_forward_requests_before_intent": 0, "new_optimizer_steps": 0, "new_final_worlds": 0,
         "hard_supervisor_wall_seconds": 1200, "cooperative_seconds": 1160,
         "cgroup_CPUQuota_percent": 100, "cgroup_MemoryMax_bytes": 8589934592})
    for name, captured in FROZEN_SOURCE_BYTES.items():
        dest = OUT / "FROZEN_SOURCE" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(captured); f.flush(); os.fsync(f.fileno())
        if dest.read_bytes() != captured:
            raise RuntimeError("captured-source disk readback")
    event("owned_output_created", captured_source_files=len(FROZEN_SOURCE_BYTES))
    work, manifest, manifest_sha = unpack(freeze["input_zip"])
    if manifest_sha != freeze["input_manifest_sha256"]:
        raise RuntimeError("input manifest frozen binding")
    protocol = json.loads((work / "QUALIFICATION_PROTOCOL.json").read_bytes())
    if (protocol["execution_authorized"] is not True or protocol["new_final_worlds"] != 0
            or protocol["qualification_resources"]["new_optimizer_steps"] != 0):
        raise RuntimeError("H qualification scope")
    closure_path = HERE.parent / "six_family_lineage_v1" / "SIX_FAMILY_COMPLETE.json"
    if file_pin(closure_path)["sha256"] != protocol["six_family_closure"]["sha256"]:
        raise RuntimeError("six family outer closure identity")
    with (OUT / "SIX_FAMILY_COMPLETE.json").open("xb") as f:
        f.write(closure_path.read_bytes()); f.flush(); os.fsync(f.fileno())
    fresh = OUT / "runtime"
    child_run("RUNTIME_INVENTORY", [PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
        str(OUT / "FROZEN_SOURCE" / "runtime_inventory.py"), "--output", str(fresh)])
    runtime_raw = (fresh / "RUNTIME_IDENTITY.json").read_bytes()
    actual = json.loads(runtime_raw)
    expected = json.loads((work / "EXPECTED_RUNTIME.json").read_bytes())
    runtime_gate(actual, expected, fresh / "NATIVE_FILES.json")
    save(OUT / "PRE_MODEL_SEAL.json", {"request": REQUEST, "source_freeze_sha256": freeze_sha,
        "source_commit": freeze["commit"], "input_zip": freeze["input_zip"],
        "input_manifest_sha256": manifest_sha, "runtime_identity_sha256": sha_bytes(runtime_raw),
        "all_native_files": expected["all_native_files_manifest"],
        "six_family_complete_sha256": protocol["six_family_closure"]["sha256"],
        "new_model_forwards": 0, "new_training_steps": 0, "new_final_worlds": 0,
        "batch_size": 1, "endpoint_count": 15, "old_dynamic_batch_parity_inherited": False})
    SCIENCE_STARTED = True
    try:
        SCIENCE_EXIT = child_run("SCIENCE", [PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
             str(work / "qualifier.py"), "--root", str(work),
             "--inventory", str(fresh / "RUNTIME_IDENTITY.json"),
             "--deadline-monotonic", str(START_WALL + LIMITS["setup_science"])])
    finally:
        if CHILDREN and CHILDREN[-1]["name"] == "SCIENCE":
            SCIENCE_EXIT = CHILDREN[-1].get("returncode")
    result = json.loads((work / "output" / "RESULT.json").read_bytes())
    if (result["status"] != "complete" or result["all_15_labels_qualified"] is not True
            or result["training_steps"] != 0 or result["final_test_worlds"] != 0):
        raise RuntimeError("all15 qualification completion gate")
    stable_count = check_stable_inputs(work, manifest)
    event("inputs_and_native_pins_stable_after_science", native_files=stable_count)
    if max(costs()["parent_max_rss_kib"], costs()["largest_descendant_rss_kib"]) * 1024 > LIMITS["rss"]:
        raise RuntimeError("posthoc observed per-process RSS acceptance ceiling")
    return {"status": "qualification_complete", "scientific_result": file_pin(work / "output" / "RESULT.json"),
            "all15_qualified": True, "source_commit": freeze["commit"],
            "input_manifest_sha256": manifest_sha, "runtime_identity_sha256": sha_bytes(runtime_raw)}

def package(outcome, error):
    budget("whole")
    source_errors = []
    for name, expected in FROZEN_FILE_PINS.items():
        try:
            current = file_pin(HERE / name)
            if current != expected:
                source_errors.append({"name": name, "expected": expected, "actual": current})
        except BaseException as exc:
            source_errors.append({"name": name, "exception_type": type(exc).__name__})
        captured = OUT / "FROZEN_SOURCE" / name
        same(captured, expected)
    save(OUT / "SOURCE_STABILITY.json", {"all_source_files_unchanged": not source_errors,
         "source_errors": source_errors, "archived_source": "Initial authenticated bytes captured before execution."})
    if source_errors:
        outcome = {**outcome, "status": "qualification_incomplete", "source_identity_failure": True}
        if error is None:
            error = {"type": "SourceIdentityChanged", "source_errors": source_errors}
    receipt = {"schema": "hepta.babyai.h_cpu.rowwise.receipt.v1", "request": REQUEST,
        "outcome": outcome, "error": error, "science_started": SCIENCE_STARTED,
        "science_exit_code": SCIENCE_EXIT, "children": CHILDREN, "cost": costs(),
        "automatic_replay": False, "new_final_worlds": 0,
        "failed_prefix_not_zero_work": True}
    save(OUT / "H_RECEIPT.json", receipt)
    included = []
    for p in sorted(OUT.rglob("*")):
        if not p.is_file() or p.name in ("QUALIFICATION_EVIDENCE.zip", "PACK_RECEIPT.json", "MANIFEST.json"):
            continue
        rel = p.relative_to(OUT)
        if "__pycache__" in rel.parts:
            continue
        if rel.parts[0] == "work" and (len(rel.parts) < 2 or rel.parts[1] != "output"):
            continue
        included.append({"path": rel.as_posix(), **file_pin(p)})
    save(OUT / "MANIFEST.json", {"schema": "hepta-artifact-manifest-v1", "files": included})
    rows = included + [{"path": "MANIFEST.json", **file_pin(OUT / "MANIFEST.json")}]
    total = sum(row["bytes"] for row in rows)
    if total > LIMITS["uncompressed"]:
        raise RuntimeError("uncompressed evidence cap; full prefix remains")
    pack_start, pack_cpu = time.monotonic(), time.process_time()
    target = OUT / "QUALIFICATION_EVIDENCE.zip"
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for row in rows:
            budget("whole")
            path = OUT / row["path"]
            same(path, {k: row[k] for k in ("bytes", "sha256")})
            z.write(path, row["path"])
    if target.stat().st_size > LIMITS["archive"]:
        raise RuntimeError("compressed evidence cap; complete oversized ZIP retained")
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None or sorted(z.namelist()) != sorted(row["path"] for row in rows):
            raise RuntimeError("full archive readback integrity")
        for row in rows:
            budget("whole")
            raw = z.read(row["path"])
            if {"bytes": len(raw), "sha256": sha_bytes(raw)} != {k: row[k] for k in ("bytes", "sha256")}:
                raise RuntimeError("archive member readback")
    budget("whole")
    rss_ok = max(costs()["parent_max_rss_kib"], costs()["largest_descendant_rss_kib"]) * 1024 <= LIMITS["rss"]
    packed = {"archive": file_pin(target), "members": len(rows), "uncompressed_bytes": total,
        "complete_member_readback": True, "science_status": outcome.get("status"),
        "posthoc_RSS_acceptance": rss_ok, "pack_CPU_seconds": time.process_time() - pack_cpu,
        "pack_wall_seconds": time.monotonic() - pack_start, "whole_cost": costs(),
        "archive_contains_private_provider_lineage": True}
    save(OUT / "PACK_RECEIPT.json", packed)
    if not rss_ok:
        raise RuntimeError("post-package observed-RSS acceptance ceiling")
    print(json.dumps(packed, sort_keys=True), flush=True)
    return error is None and outcome.get("status") == "qualification_complete" and rss_ok and not source_errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    outcome, error = {"status": "qualification_incomplete"}, None
    try:
        outcome = run(args.source_freeze_sha256)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:1000],
                 "science_started": SCIENCE_STARTED, "science_exit_code": SCIENCE_EXIT,
                 "children": CHILDREN, "cost": costs()}
        if OWNED:
            save(OUT / "FAILURE.json", error)
        else:
            print(json.dumps({"status": "pre_ownership_failure", "error": error}, sort_keys=True), flush=True)
            raise
    try:
        package_accepted = package(outcome, error)
    except BaseException as exc:
        save(OUT / "PACK_FAILURE.json", {"type": type(exc).__name__, "message": str(exc)[:1000],
            "cost": costs(), "all_scientific_prefix_preserved": True})
        raise
    if not package_accepted or error is not None or outcome.get("status") != "qualification_complete":
        raise SystemExit(2)

if __name__ == "__main__":
    main()
