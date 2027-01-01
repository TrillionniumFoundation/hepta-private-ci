#!/usr/bin/env python3
"""Execute a sealed native comparison package; never compile or download.

The owner requires a new working directory and records every attempted stage.
RUN_PLAN.json is sealed after publishing CLOUD_INPUTS.zip, outside that ZIP.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time
import zipfile


def sha(path):
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
    temporary.replace(path)


def relative(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or str(path) != name:
        raise ValueError("noncanonical package member")
    return Path(*path.parts)


def cap_resources(requested, records):
    """Apply upper bounds without raising an inherited hard limit."""
    for name, maximum in requested.items():
        key = getattr(resource, name)
        before = resource.getrlimit(key)
        cap = maximum if before[1] == resource.RLIM_INFINITY else min(maximum, before[1])
        item = {"requested_maximum": maximum, "before": list(before),
                "applied_cap": cap, "status": "attempted", "after": None}
        records[name] = item
        try:
            if cap <= 0:
                raise ValueError("inherited hard limit prevents execution: " + name)
            resource.setrlimit(key, (cap, cap))
            item.update(status="applied", after=list(resource.getrlimit(key)),
                        full_requested_cap_available=cap == maximum)
        except BaseException as error:
            item.update(status="failed", after=list(resource.getrlimit(key)),
                        error_type=type(error).__name__, error=str(error))
            raise


def load_optional(path):
    if not path.is_file():
        return {"available": False, "reason": "not_written"}
    result = {"available": True, "sha256": sha(path), "bytes": path.stat().st_size}
    try:
        result["value"] = read_json(path)
    except Exception as error:
        result["parse_error"] = type(error).__name__ + ": " + str(error)
    return result


class StopRequested(Exception):
    pass


def stop(signum, _frame):
    raise StopRequested("owner received signal " + str(signum))


def collect_work(stage, record):
    work = load_optional(stage / "WORK.json")
    summary = load_optional(stage / "SUMMARY.json")
    record["work_receipt"], record["summary_receipt"] = work, summary
    record["native_work_complete"] = False
    record["unknown_work_after_last_receipt"] = record.get("process_started", False)
    w, s = work.get("value"), summary.get("value")
    if not isinstance(w, dict) or not isinstance(s, dict):
        return False
    record["native_work"] = w.get("work")
    passed = (record.get("exit_code") == 0 and s.get("stage") == record["phase"]
              and s.get("status") == "completed" and s.get("complete") is True
              and s.get("passed") is True and "in_flight" in w and w["in_flight"] is None
              and isinstance(w.get("work"), dict) and s.get("work") == w["work"])
    if passed:
        record["native_work_complete"] = True
        record["unknown_work_after_last_receipt"] = False
    else:
        record["counter_interpretation"] = "saved prefix only; no zero imputation for unfinished operations"
    return passed


def run_stage(name, argv, out, execution, receipt, deadline, reserve):
    record = {"phase": name, "argv": argv, "status": "started", "exit_code": None,
              "process_started": False, "native_work_complete": False,
              "native_work": None, "unknown_work_after_last_receipt": False,
              "child_process_group_rule": "inherit owner/runner user group; no detached native session",
              "expected_process_group_id": os.getpgrp()}
    execution["phases"].append(record)
    save(receipt, execution)
    start, usage = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    try:
        remaining = deadline-time.monotonic()-reserve
        if remaining <= 0:
            raise TimeoutError("reserved archive interval reached before launch")
        env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "TZ") if key in os.environ}
        env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", RAYON_NUM_THREADS="1")
        with (out / (name+".stdout")).open("wb") as stdout, (out / (name+".stderr")).open("wb") as stderr:
            process = subprocess.Popen(argv, cwd=out, env=env, stdout=stdout, stderr=stderr)
            record.update(process_started=True, pid=process.pid, unknown_work_after_last_receipt=True)
            save(receipt, execution)
            record["exit_code"] = process.wait(timeout=max(.001, deadline-time.monotonic()-reserve))
            record["status"] = "returned"
    except BaseException as error:
        record.update(status="interrupted" if isinstance(error, (StopRequested, KeyboardInterrupt)) else "failed",
                      error_type=type(error).__name__, error=str(error))
    finally:
        if process is not None and process.poll() is None:
            record["termination_requested"] = True
            try:
                process.terminate()
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
            except ProcessLookupError:
                pass
        if process is not None:
            record["termination_confirmed"] = process.poll() is not None
            record["exit_code"] = process.poll()
        else:
            record["termination_confirmed"] = True
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record["wall_seconds"] = time.monotonic()-start
        record["cpu_seconds"] = after.ru_utime+after.ru_stime-usage.ru_utime-usage.ru_stime
        for stream in ("stdout", "stderr"):
            path = out / (name+"."+stream)
            record[stream] = {"sha256": sha(path), "bytes": path.stat().st_size} if path.exists() else None
        gate = collect_work(out / name, record)
        record["completion_gate"] = gate and record["status"] == "returned"
        save(receipt, execution)
    return record["completion_gate"]


def preflight_identity(directory, initializer):
    summary, work = read_json(directory / "SUMMARY.json"), read_json(directory / "WORK.json")
    if (summary.get("stage") != "preflight" or summary.get("status") != "completed"
            or summary.get("complete") is not True or summary.get("passed") is not True
            or "in_flight" not in work or work["in_flight"] is not None or summary.get("work") != work.get("work")
            or (directory / "PASSED").read_text() != "hepta.reflected.effective32.preflight.v1:64:passed\n"
            or (directory / "INITIALIZER.f64le").read_bytes() != initializer.read_bytes()):
        raise ValueError("preflight evidence or initializer binding failed")
    return {name: sha(directory / name) for name in ("SUMMARY.json", "WORK.json", "PASSED", "INITIALIZER.f64le")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--working-dir", type=Path, required=True)
    parser.add_argument("--run-plan", type=Path, required=True)
    parser.add_argument("--bootstrap-receipt", type=Path)
    parser.add_argument("--deadline-monotonic", type=float)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    started, own_cpu = time.monotonic(), time.process_time()
    out, package = args.working_dir.resolve(), args.package_root.resolve()
    archive_path = args.archive.resolve()
    if archive_path.exists() or archive_path == out or out in archive_path.parents:
        raise ValueError("archive must be new and outside execution directory")
    out.mkdir(parents=True, exist_ok=False)
    receipt = out / "EXECUTION.json"
    execution = {"schema": "hepta.hcsn.reflected-comparison.owner.v1", "status": "started", "phases": [],
                 "owner_sha256": sha(Path(__file__)), "environment": {"python": sys.version, "machine": platform.machine(), "platform": platform.platform(), "libc": platform.libc_ver()},
                 "counter_rule": "Only completed native receipts are totals; incomplete receipts remain prefixes with explicit unknown work"}
    save(receipt, execution)
    maximum_archive, reserve = 32*1024*1024, 45
    inputs, files, input_specs, bootstrap_start = {}, [], {}, None
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        plan, manifest = read_json(args.run_plan), read_json(args.manifest)
        if plan.get("status") != "sealed_for_one_execution" or plan.get("schema") != "hepta.hcsn.reflected-comparison.run-plan.v1":
            raise ValueError("run plan is not sealed")
        if sha(args.manifest) != plan["package_manifest_sha256"]:
            raise ValueError("package manifest identity mismatch")
        files = manifest["files"]
        by_name = {x["path"]: x for x in files}
        if len(by_name) != len(files):
            raise ValueError("duplicate package manifest paths")
        for item in files:
            path = package / relative(item["path"])
            if path.is_symlink() or path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
                raise ValueError("package file identity mismatch: " + item["path"])
        binary = args.binary.resolve()
        if binary != package / relative(manifest["binary_path"]) or sha(Path(__file__)) != by_name[manifest["owner_path"]]["sha256"]:
            raise ValueError("owner/binary differs from sealed package")
        protocol_path = package / relative(manifest["protocol_path"])
        if sha(protocol_path) != plan["protocol_sha256"]:
            raise ValueError("scientific protocol identity mismatch")
        protocol = read_json(protocol_path)
        host = plan["resources"]
        if (host["outer_wall_seconds"] != 600 or host["cpu_affinity_count"] != 1
                or host["address_space_bytes"] != 2*1024**3 or host["artifact_limit_bytes"] != maximum_archive
                or not 30 <= host["archive_reserve_seconds"] <= 90):
            raise ValueError("resource plan differs from fixed envelope")
        reserve = host["archive_reserve_seconds"]
        deadline = args.deadline_monotonic if args.deadline_monotonic is not None else started+host["outer_wall_seconds"]
        if not math.isfinite(deadline) or deadline > started+600.1:
            raise ValueError("invalid or expanded outer deadline")
        affinity = sorted(os.sched_getaffinity(0))
        if not affinity:
            raise ValueError("no available CPU")
        os.sched_setaffinity(0, {affinity[0]})
        execution["environment"].update(affinity_before=affinity,
            affinity_after=sorted(os.sched_getaffinity(0)), resources=host,
            pid=os.getpid(), parent_pid=os.getppid(), process_group_id=os.getpgrp(),
            resource_limit_adjustments={})
        cap_resources({"RLIMIT_AS": host["address_space_bytes"], "RLIMIT_CPU": 600,
                       "RLIMIT_FSIZE": 64*1024*1024, "RLIMIT_NOFILE": 256},
                      execution["environment"]["resource_limit_adjustments"])
        cpuinfo = Path("/proc/cpuinfo").read_text() if Path("/proc/cpuinfo").is_file() else ""
        cpu_model = next((line.split(":", 1)[1].strip() for line in cpuinfo.splitlines() if line.startswith("model name")), None)
        limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE")}
        execution["environment"].update(cpu_model=cpu_model, affinity_before=affinity,
            affinity_after=sorted(os.sched_getaffinity(0)), resources=host, actual_rlimits=limits,
            limit_scope="Requested per-process maxima reduced to lower inherited hard limits; at most2GiB RLIMIT_AS, not a cgroup total-memory limit")
        (out / "inputs").mkdir()
        input_specs = protocol["parent"]["allowed_input_members"]
        for name, item in input_specs.items():
            path = args.inputs.resolve() / relative(item["destination"])
            if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
                raise ValueError("pinned input identity mismatch: " + name)
            destination = out / "inputs" / relative(item["destination"])
            shutil.copyfile(path, destination)
            if sha(destination) != item["sha256"]:
                raise ValueError("staged input identity mismatch: " + name)
            inputs[name] = destination
        execution["input_identities"] = protocol["parent"]["allowed_input_members"]
        execution["package_manifest_sha256"] = sha(args.manifest)
        execution["run_plan_sha256"] = sha(args.run_plan)
        execution["binary_sha256"] = sha(binary)
        provenance = out / "provenance"
        provenance.mkdir()
        shutil.copyfile(args.manifest, provenance / "INPUT_MANIFEST.json")
        shutil.copyfile(args.run_plan, provenance / "RUN_PLAN.json")
        if args.bootstrap_receipt:
            shutil.copyfile(args.bootstrap_receipt, provenance / "BOOTSTRAP_RECEIPT.json")
            bootstrap = read_json(args.bootstrap_receipt)
            bootstrap_start = bootstrap.get("started_monotonic")
        for item in files:
            if item["path"] == manifest["binary_path"]:
                continue
            destination = provenance / "source" / relative(item["path"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package / relative(item["path"]), destination)
        initial, fit, development = (str(inputs[x]) for x in ("initializer", "fit", "development"))
        prior = None
        for phase in protocol["workflow"]["phase_order"]:
            if sha(binary) != execution["binary_sha256"]:
                raise ValueError("binary changed between stages")
            if phase == "preflight":
                argv = [str(binary), "preflight", initial, fit, str(out / phase)]
            else:
                current = preflight_identity(out / "preflight", inputs["initializer"])
                if prior is not None and current != prior:
                    raise ValueError("preflight receipt changed between stages")
                prior = current
                execution["preflight_identities"] = current
                argv = [str(binary), "initial"] if phase == "initial" else [str(binary), "arm", phase]
                argv += [initial, fit, development, str(out / "preflight"), str(out / phase)]
            if not run_stage(phase, argv, out, execution, receipt, deadline, reserve):
                raise RuntimeError("native stage incomplete: " + phase)
        execution["status"] = "completed"
    except BaseException as error:
        execution.update(status="incomplete", error_type=type(error).__name__, error=str(error))
    finally:
        final_inputs, changed_sources = {}, []
        for name, path in inputs.items():
            item = input_specs[name]
            original = args.inputs.resolve() / relative(item["destination"])
            try:
                final_inputs[name] = {"sha256": sha(path), "bytes": path.stat().st_size,
                                     "source_sha256": sha(original)}
                final_inputs[name]["matches_frozen_input"] = (final_inputs[name]["sha256"] == final_inputs[name]["source_sha256"] == item["sha256"] and final_inputs[name]["bytes"] == item["bytes"])
            except Exception as error:
                final_inputs[name] = {"matches_frozen_input": False, "error": type(error).__name__}
        for item in files:
            try:
                path = package / relative(item["path"])
                if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
                    changed_sources.append(item["path"])
            except Exception:
                changed_sources.append(item["path"])
        execution["final_input_identities"] = final_inputs
        execution["changed_package_files"] = changed_sources
        if any(not value["matches_frozen_input"] for value in final_inputs.values()) or changed_sources:
            execution["status"] = "incomplete"
            execution["final_integrity_failure"] = True
        execution["owner_wall_seconds_before_archive"] = time.monotonic()-started
        execution["owner_cpu_seconds_before_archive"] = time.process_time()-own_cpu
        execution["phase_wall_sum"] = sum(x.get("wall_seconds", 0) for x in execution["phases"])
        execution["phase_cpu_sum"] = sum(x.get("cpu_seconds", 0) for x in execution["phases"])
        execution["unknown_native_phases"] = [x["phase"] for x in execution["phases"] if x.get("unknown_work_after_last_receipt")]
        execution["nested_intervals_not_summed"] = True
        save(receipt, execution)
    archive_started = time.monotonic()
    manifest_rows = []
    for path in sorted(out.rglob("*")):
        if path.is_symlink():
            raise ValueError("unexpected output symlink; raw files retained")
        if path.is_file():
            manifest_rows.append({"path": str(path.relative_to(out)), "bytes": path.stat().st_size, "sha256": sha(path)})
    save(out / "ARTIFACTS.json", {"files": manifest_rows, "raw_bytes": sum(x["bytes"] for x in manifest_rows), "excluded_scientific_files": []})
    archive_failure = None
    try:
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(out.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(out))
        if archive_path.stat().st_size > maximum_archive:
            raise ValueError("final ZIP exceeds32MiB")
    except BaseException as error:
        archive_failure = {"status": "artifact_incomplete", "error_type": type(error).__name__, "error": str(error),
            "raw_files_preserved_in_execution_directory": True, "complete_raw_storage": "task-owned runtime only",
            "raw_persistence_after_runtime_release": "not guaranteed", "delivered_receipt_is_complete_artifact": False,
            "science_not_retried": True}
        if archive_path.exists():
            retained = archive_path.with_name("UNDELIVERED_" + archive_path.name)
            archive_path.replace(retained)
            archive_failure["retained_archive"] = {"name": retained.name, "bytes": retained.stat().st_size, "sha256": sha(retained)}
        save(out / "ARCHIVE_FAILURE.json", archive_failure)
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in ("EXECUTION.json", "ARTIFACTS.json", "ARCHIVE_FAILURE.json"):
                archive.write(out / name, name)
    complete_archive = archive_failure is None
    identity = {"schema": "hepta.hcsn.reflected-comparison.result-identity.v1", "sha256": sha(archive_path), "bytes": archive_path.stat().st_size,
                "scientific_status": execution["status"], "artifact_complete": complete_archive,
                "archive_wall_seconds": time.monotonic()-archive_started, "owner_wall_through_archive": time.monotonic()-started,
                "scientific_retries": 0, "all_evidence_directory": out.name,
                "artifact_failure": archive_failure}
    if isinstance(bootstrap_start, (int, float)) and math.isfinite(bootstrap_start):
        identity["bootstrap_and_owner_wall_through_archive"] = time.monotonic()-bootstrap_start
    save(archive_path.with_name("RESULT_IDENTITY.json"), identity)
    print(json.dumps(identity, sort_keys=True))
    return 0 if execution["status"] == "completed" and complete_archive else 1


if __name__ == "__main__":
    raise SystemExit(main())
