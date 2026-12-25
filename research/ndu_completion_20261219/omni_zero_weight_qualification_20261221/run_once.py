"""SOURCE ONLY. One bounded install plus one separately owned zero-weight qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from zero_common import (LIMITS, SOURCES, check_manifest, environment, identity, manifest,
                         read_json, require, verify, write_json)
from owned_run import load_owner, run_owned

def file_inventory(directory):
    directory = Path(directory)
    require(not any(p.is_symlink() for p in directory.rglob("*")), "owned_target_symlink")
    return {str(p.relative_to(directory)): identity(p) for p in sorted(directory.rglob("*")) if p.is_file()}

def fetch_wheels(wheels, directory, deadline, record):
    directory.mkdir(exist_ok=False)
    paths, total_uncompressed = [], 0
    for item in wheels:
        require(time.monotonic() < deadline, "wheel_download_deadline")
        url = urllib.parse.urlsplit(item["url"])
        require(url.scheme == "https" and url.hostname == "files.pythonhosted.org" and
                not url.username and not url.password and not url.query and not url.fragment, "official_wheel_url")
        filename = Path(url.path).name
        require(filename == item["filename"] and filename.endswith(".whl"), "wheel_filename")
        path = directory / filename
        h, size = hashlib.sha256(), 0
        request = urllib.request.Request(item["url"], headers={"Accept-Encoding": "identity"})
        with urllib.request.urlopen(request, timeout=min(30, max(0.1, deadline-time.monotonic()))) as response:
            final = urllib.parse.urlsplit(response.geturl())
            require(response.status == 200 and final.scheme == "https" and
                    final.hostname == "files.pythonhosted.org", "official_wheel_response")
            require(response.headers.get("Content-Encoding", "identity") == "identity", "wheel_encoding")
            with path.open("xb") as target:
                while True:
                    require(time.monotonic() < deadline, "wheel_download_deadline")
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    size += len(block)
                    require(size <= item.get("max_bytes", LIMITS["file_bytes"]) and
                            size <= LIMITS["file_bytes"], "wheel_file_limit")
                    target.write(block)
                    h.update(block)
                target.flush()
                os.fsync(target.fileno())
            declared = response.headers.get("Content-Length")
            require(declared is None or int(declared) == size, "wheel_content_length")
        require(h.hexdigest() == item["sha256"] and
                (item.get("size") is None or size == item["size"]), "complete_wheel_identity")
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            require(len(members) < 20000, "bounded_wheel_member_count")
            for member in members:
                rel = Path(member.filename)
                require(not rel.is_absolute() and ".." not in rel.parts and
                        not stat.S_ISLNK(member.external_attr >> 16), "wheel_member_path")
                require(member.file_size <= LIMITS["file_bytes"], "uncompressed_file_limit")
                total_uncompressed += member.file_size
            require(total_uncompressed <= 512 * 1024 * 1024, "declared_install_disk_budget")
            require(archive.testzip() is None, "complete_wheel_crc")
        row = {"event": "wheel_verified", "name": item["name"], "version": item["version"],
               "file": filename, "bytes": size, "sha256": h.hexdigest(),
               "resolved_url": response.geturl(),
               "members": len(members), "largest_uncompressed_member": max(x.file_size for x in members),
               "cumulative_uncompressed_bytes": total_uncompressed}
        record(row)
        paths.append(path)
    return paths

def archive_evidence(evidence, path):
    expected = file_inventory(evidence)
    with Path(path).open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:xz") as archive:
            for name in expected:
                archive.add(evidence / name, arcname="evidence/" + name, recursive=False)
        raw.flush()
        os.fsync(raw.fileno())
    observed = {}
    with tarfile.open(path, "r:xz") as archive:
        for member in archive:
            require(member.isfile() and member.name.startswith("evidence/"), "evidence_archive_member")
            name = member.name[len("evidence/"):]
            require(name in expected and name not in observed, "archive_unique_input")
            h = hashlib.sha256()
            with archive.extractfile(member) as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    h.update(block)
            observed[name] = {"bytes": member.size, "sha256": h.hexdigest()}
    require(observed == expected and file_inventory(evidence) == expected, "archive_roundtrip_and_source_identity")
    result = {**identity(path), "members": len(expected), "allmembers_verified": True}
    require(result["bytes"] <= LIMITS["file_bytes"], "archive_artifact_limit")
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", required=True, type=Path)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--summary", required=True, type=Path)
    p.add_argument("--freeze-sha256", required=True)
    p.add_argument("--publication", required=True)
    args = p.parse_args()
    for key in ("inputs", "work", "archive", "summary"):
        setattr(args, key, getattr(args, key).resolve())
    require(len({args.work, args.archive, args.summary}) == 3, "distinct_output_paths")
    for output in (args.work, args.archive, args.summary):
        require(not output.is_relative_to(args.inputs) and not output.is_relative_to(HERE),
                "outputs_outside_frozen_inputs_and_sources")
    os.umask(0o077)
    started = time.monotonic()
    require(not args.archive.exists() and not args.summary.exists(), "create_only_artifacts")
    args.work.mkdir(parents=True, exist_ok=False)
    evidence = args.work / "evidence"
    evidence.mkdir()
    record_file = (evidence / "outer_events.jsonl").open("x", encoding="utf-8")
    io_errors, all_events = [], []
    def record(item):
        all_events.append(item)
        try:
            record_file.write(json.dumps(item, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n")
            record_file.flush()
            os.fsync(record_file.fileno())
        except Exception:
            io_errors.append(traceback.format_exc())
    result = {"schema": "hepta.omni.zero-weight-owned-run.v1", "passed": False,
              "source_publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "install_attempts": 0, "qualification_attempts": 0, "weight_download_attempts": 0}
    target = args.work / "target"
    try:
        result["identity_before"] = verify(HERE, args.inputs, args.freeze_sha256)
        result["environment_before"] = environment()
        require(shutil.disk_usage(args.work).free >= LIMITS["minimum_free_disk_bytes"], "qualification_disk_budget")
        snapshot = evidence / "source"
        snapshot.mkdir()
        for name in (*SOURCES, "SOURCE_FREEZE.json"):
            shutil.copyfile(HERE / name, snapshot / name)
        Owner, info_dict = load_owner(args.inputs / "runtime" / "ownership.py")
        deadline = started + LIMITS["wall_seconds"]
        wheels = read_json(HERE / "WHEELS.json")
        paths = fetch_wheels(wheels, args.work / "wheelhouse", min(deadline, time.monotonic()+180), record)
        require(not io_errors and not target.exists(), "fresh_install_after_wheel_receipts")
        (args.work / "tmp").mkdir()
        (args.work / "cache").mkdir()
        overrides = {"TMPDIR": str(args.work / "tmp"), "HF_HOME": str(args.work / "cache"),
                     "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
                     "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONDONTWRITEBYTECODE": "1",
                     "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}
        os.environ.update(overrides)  # Scoped to this owned process and its children; no config writes.
        result["owned_environment_overrides"] = overrides
        pip = [sys.executable, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "install",
               "--no-index", "--no-deps", "--no-compile", "--no-cache-dir", "--retries", "0",
               "--target", str(target), "--report", str(evidence / "pip_report.json"), *map(str, paths)]
        result["install_attempts"] = 1
        result["install"] = run_owned(Owner, info_dict, pip, evidence / "install",
                                      LIMITS["pip_seconds"], deadline, record, io_errors)
        require(result["install"]["passed"], "actual_owned_install_failed")
        require((evidence / "pip_report.json").is_file(), "pip_report_missing")
        before_target = file_inventory(target)
        write_json(evidence / "TARGET_FILES_BEFORE.json", before_target)
        command = [sys.executable, "-I", "-B", str(HERE / "qualify_zero.py"), "--inputs", str(args.inputs),
                   "--target", str(target), "--output", str(evidence / "qualification"),
                   "--freeze-sha256", args.freeze_sha256, "--publication", args.publication]
        result["qualification_attempts"] = 1
        result["qualification_process"] = run_owned(Owner, info_dict, command, evidence / "qualification_process",
                                      LIMITS["qualification_seconds"], deadline, record, io_errors)
        require(result["qualification_process"]["passed"], "actual_owned_qualification_failed")
        result["qualification_manifest"] = check_manifest(evidence / "qualification")
        q = read_json(evidence / "qualification" / "RESULT.json")
        require(q["schema"] == "hepta.omni.zero-weight-qualification.v1" and q["passed"] is True and
                q["checkpoint_tensor_bytes_read"] == 0 and q["model_inference_calls"] == 0 and
                q["calls_to_stream_reader_or_installer"] == 0 and q["optimizer_updates"] == 0 and
                q["source_publication"] == args.publication and
                q["identity_before"] == q["identity_after"] == result["identity_before"], "qualification_result_gate")
        result["passed"] = True
    except BaseException:
        result["error"] = traceback.format_exc()
        result["passed"] = False
    finally:
        try:
            result["identity_after"] = verify(HERE, args.inputs, args.freeze_sha256)
            require(result.get("identity_before") == result["identity_after"], "source_or_inputs_changed")
            if target.exists():
                after_target = file_inventory(target)
                write_json(evidence / "TARGET_FILES_AFTER.json", after_target)
                if "before_target" in locals():
                    require(after_target == before_target, "installed_files_changed_during_qualification")
            result["environment_after"] = environment(require_capacity=False)
            if "environment_before" in result:
                require(result["environment_before"]["executable"] == result["environment_after"]["executable"],
                        "interpreter_identity_changed")
        except BaseException:
            result["passed"] = False
            result["after_error"] = traceback.format_exc()
        result["elapsed_work_seconds"] = time.monotonic() - started
        result["qualification_state"] = ("started" if result.get("qualification_process", {}).get("started")
                                           else "not_started")
        result["outer_OS_exit_requires_external_tool_receipt"] = True
        record({"event": "outer_finished", "passed_before_log_close": result["passed"]})
        try:
            record_file.close()
        except Exception:
            io_errors.append(traceback.format_exc())
        result["event_io_errors"] = io_errors
        if io_errors:
            result["passed"] = False
            write_json(evidence / "EVENTS_MEMORY_FALLBACK.json", all_events)
        write_json(evidence / "RESULT.json", result)
        output_manifest = manifest(evidence)
    archive = archive_evidence(evidence, args.archive)
    summary = {"schema": result["schema"] + ".external-summary", "passed": result["passed"],
               "evidence_manifest": output_manifest, "archive": archive,
               "planned_outer_exit": 0 if result["passed"] else 1,
               "actual_outer_exit_is_external": True}
    write_json(args.summary, summary)
    print(json.dumps(summary, sort_keys=True))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
