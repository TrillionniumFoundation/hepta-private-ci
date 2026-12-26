"""One authorized saved-feature F32 child and complete failure-prefix archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from outer_io import digest, write_bytes, write_json, checked_members, inventory


def child_limits():
    available=sorted(os.sched_getaffinity(0))
    if not available:raise RuntimeError("No allowed CPU")
    os.sched_setaffinity(0,{available[0]})
    for code, limits in (
        (resource.RLIMIT_CPU, (50, 55)),
        (resource.RLIMIT_AS, (768 << 20, 768 << 20)),
        (resource.RLIMIT_FSIZE, (128 << 20, 128 << 20)),
        (resource.RLIMIT_NOFILE, (256, 256)),
        (resource.RLIMIT_CORE, (0,0))):
        resource.setrlimit(code, limits)


def main():
    entry = time.monotonic()
    p = argparse.ArgumentParser()
    for key in ("source", "source-manifest", "executor-manifest", "commit",
                "publication", "output"):
        p.add_argument("--" + key, required=True)
    args = p.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "INTENT.json", {"argv": sys.argv, "entry": entry,
        "role": "f32_text_first_qualification", "retries": 0})
    errors = []
    returncode = None
    child_elapsed = None
    launched = 0
    timed_out = False
    expected_manifest = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)

    def failure(stage, exc):
        row = {"stage": stage, "type": type(exc).__name__, "message": str(exc),
               "traceback": traceback.format_exc()}
        errors.append(row)
        try: write_json(output / ("OUTER_FAILURE_" + str(len(errors)) + ".json"), row)
        except BaseException as other:
            errors.append({"stage": "failure_retention", "message": repr(other)})

    try:
        if re.fullmatch("[0-9a-f]{40}", args.commit) is None:
            raise ValueError("actual commit")
        _, executor = checked_members(HERE, "EXECUTOR_MANIFEST.json", args.executor_manifest)
        plan = json.loads((HERE / "PLAN.json").read_bytes())
        source = Path(args.source).resolve(strict=True)
        if str(output.absolute()) != plan["output"] or str(source) != plan["source"]:
            raise ValueError("fixed one-shot source/output")
        if args.source_manifest != plan["source_manifest_sha256"]:
            raise ValueError("frozen source identity")
        _, source_manifest = checked_members(source, "SOURCE_MANIFEST.json", args.source_manifest)
        publication_raw = Path(args.publication).read_bytes()
        publication = json.loads(publication_raw)
        if (publication.get("schema") != "ndu.f32-text.publication.v1"
                or publication.get("commit") != args.commit
                or publication.get("source_manifest_sha256") != args.source_manifest
                or publication.get("executor_manifest_sha256") != args.executor_manifest
                or publication.get("source_full_readback_passed") is not True
                or publication.get("authorize_once") != "f32_text_first_qualification"
                or publication.get("original_LP_normal_exit0_full_archive_verified") is not True):
            raise ValueError("actual root publication/once authorization")
        write_bytes(output / "PUBLICATION.original.json", publication_raw)
        for directory, label, mf in ((source, "source", "SOURCE_MANIFEST.json"),
                                    (HERE, "execution", "EXECUTOR_MANIFEST.json")):
            for f in sorted(directory.iterdir()):
                write_bytes(output / "snapshot" / label / f.name, f.read_bytes())
        child_source = output / "snapshot" / "source"
        checked_members(child_source, "SOURCE_MANIFEST.json", args.source_manifest)
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"]="1"
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
            env[key] = "1"
        command = ["/usr/bin/python3.14", "-I", "-B", str(child_source / "run_f32.py"),
                   "--output", str(output / "science"),
                   "--source-manifest", args.source_manifest, "--commit", args.commit,
                   "--publication", str(output / "PUBLICATION.original.json"),
                   "--publication-sha256", hashlib.sha256(publication_raw).hexdigest()]
        write_json(output / "OUTER_ADMISSION.json", {
            "command": command, "source": args.source_manifest,
            "executor": args.executor_manifest, "commit": args.commit,
            "child_limits": {"CPU": [50, 55], "AS": [768 << 20] * 2,
                "FSIZE": [128 << 20] * 2, "NOFILE": [256, 256], "CORE":[0,0], "affinity_CPUs":1},
            "popen_wait_seconds": 60, "cooperative_seconds": 45,
            "argv_executes_checked_snapshot": True})
        with (output / "stdout.bin").open("xb") as stdout, (output / "stderr.bin").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=child_source, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, env=env, start_new_session=True,
                preexec_fn=child_limits)
            launched = 1
            launch = time.monotonic()
            try:
                returncode = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                returncode = process.wait(timeout=5)
            finally:
                child_elapsed = time.monotonic() - launch
                stdout.flush(); stderr.flush()
                os.fsync(stdout.fileno()); os.fsync(stderr.fileno())

        write_json(output / "CHILD_TERMINATION.json", {
            "launched": launched, "returncode": returncode, "timed_out": timed_out,
            "popen_to_terminal_seconds": child_elapsed,
            "child_user_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime - usage_before.ru_utime,
            "child_system_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime - usage_before.ru_stime,
            "child_maxrss_KiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "stdout": {"bytes": (output / "stdout.bin").stat().st_size,
                       "sha256": digest(output / "stdout.bin")},
            "stderr": {"bytes": (output / "stderr.bin").stat().st_size,
                       "sha256": digest(output / "stderr.bin")}})
        if returncode != 0 or timed_out:
            raise RuntimeError("Actual child exit0 is required; no retry")
        science = output / "science"
        process_row = json.loads((science / "PROCESS.json").read_bytes())
        result_row = json.loads((science / "RESULT.json").read_bytes())
        if (process_row.get("status") != "PASSED"
                or process_row.get("exit_code") != 0
                or process_row.get("errors") != []
                or process_row.get("complete_scientific_return") is not True
                or result_row.get("status") != "PASSED"
                or result_row.get("success_gate", {}).get("passed") is not True):
            raise ValueError("Complete scientific and finalization gates")
        expected_manifest = json.loads((science / "FILE_MANIFEST.json").read_bytes())
        actual = inventory(science, ("FILE_MANIFEST.json",))["files"]
        if actual != expected_manifest["files"]:
            raise ValueError("Complete child original-file readback differs")
        if any("FAILURE" in name for name in actual):
            raise ValueError("A retained failure cannot be a passed run")
        readback = json.loads((science / "FRAME_READBACK.json").read_bytes())
        if (readback["frame_count"], readback["capture_count"],
                readback["event_count"]) != (332, 229, 103):
            raise ValueError("Complete original-frame counts")
        admission = json.loads((science / "ADMISSION.json").read_bytes())
        if (admission["source_manifest"] != args.source_manifest
                or admission["commit"] != args.commit
                or admission["publication_sha256"] != hashlib.sha256(publication_raw).hexdigest()):
            raise ValueError("Actual child source/commit binding")
        write_json(output / "CHILD_READBACK.json", {
            "status": "PASSED", "files": len(actual),
            "science_manifest_sha256": digest(science / "FILE_MANIFEST.json"),
            "source_manifest_sha256": args.source_manifest, "commit": args.commit,
            "RESULT_sha256": digest(science / "RESULT.json"),
            "PROCESS_sha256": digest(science / "PROCESS.json"),
            "zero_400_encoder_LP_replay": True})
    except BaseException as exc:
        failure("admission_child_or_readback", exc)

    # Every finalization step is attempted independently, even after a failure.
    execution = {"schema": "ndu.f32-text.execution.v1",
        "status_before_archive": "PASSED" if not errors and returncode == 0 else "FAILED",
        "launched": launched, "actual_child_returncode": returncode,
        "child_wait_timed_out": timed_out, "popen_to_terminal_seconds": child_elapsed,
        "entry_to_finalization_seconds": time.monotonic() - entry,
        "source_manifest_sha256": args.source_manifest,
        "executor_manifest_sha256": args.executor_manifest, "commit": args.commit,
        "errors": list(errors), "retry_count": 0,
        "clock_scope": "60s wait starts after Popen; entry and archive time are additional",
        "authority": "outer actual exit and normal-h durable terminal are additional gates"}
    try:
        write_json(output / "EXECUTION.json", execution)
    except BaseException as exc:
        failure("execution_metadata", exc)
    try:
        complete_manifest = inventory(output, ("FILE_MANIFEST.json",))
        write_json(output / "FILE_MANIFEST.json", complete_manifest)
    except BaseException as exc:
        failure("outer_manifest", exc)

    archive = output.with_name(output.name + ".original.zip")
    archive_row = None
    try:
        # The archive includes any failure files added after the first manifest.
        # It never removes, renames or rewrites the original result directory.
        files = inventory(output)["files"]
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=1, allowZip64=False) as pack:
            for relative in sorted(files):
                pack.write(output / relative, relative)
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        with zipfile.ZipFile(archive, "r") as pack:
            if pack.testzip() is not None or set(pack.namelist()) != set(files):
                raise ValueError("Archive complete member/CRC verification")
            for relative, row in files.items():
                raw = pack.read(relative)
                if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
                    raise ValueError("Archive original bytes: " + relative)
        archive_row = {"path": str(archive), "bytes": archive.stat().st_size,
                       "sha256": digest(archive), "members": len(files),
                       "all_members_crc_sha_verified": True}
        if archive_row["bytes"] > 96 << 20:
            raise ValueError("Post-write ZIP 96 MiB gate exceeded; original ZIP retained")
    except BaseException as exc:
        failure("archive", exc)
        if archive.exists():
            try:
                archive_row = {"path": str(archive), "bytes": archive.stat().st_size,
                               "sha256": digest(archive),
                               "all_members_crc_sha_verified": False}
            except BaseException as other:
                failure("failed_archive_identity", other)

    status = 0 if not errors and returncode == 0 and archive_row is not None else 1
    receipt = {"schema": "ndu.f32-text.outer-receipt.v1",
        "status": "PASSED" if status == 0 else "FAILED",
        "intended_exit_code": status, "actual_child_returncode": returncode,
        "launched": launched, "retry_count": 0, "timeout": timed_out,
        "archive": archive_row, "errors": list(errors),
        "entry_wall_seconds": time.monotonic() - entry,
        "source_manifest_sha256": args.source_manifest,
        "executor_manifest_sha256": args.executor_manifest, "commit": args.commit,
        "receipt_location": "sibling of archive, excluded to avoid a self-hash cycle",
        "normal_h_actual_exit0_complete_durable_still_required": True}
    receipt_path = output.with_name(output.name + ".receipt.json")
    try:
        write_json(receipt_path, receipt)
    except BaseException as exc:
        status = 1
        failure("receipt", exc)
    try:
        print(json.dumps({"status": "PASSED" if status == 0 else "FAILED",
                          "archive": archive_row, "receipt": str(receipt_path),
                          "launched": launched, "actual_child_returncode": returncode},
                         sort_keys=True), flush=True)
    except BaseException as exc:
        status = 1
        failure("outer_stdout", exc)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
