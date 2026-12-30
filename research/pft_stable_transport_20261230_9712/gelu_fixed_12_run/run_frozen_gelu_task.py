"""Execute the sealed GELU fit and native replay under separate fixed time caps."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

INPUT_SHA = "e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592"
PROTOCOL_SHA = "28622cc2c21437353611abbbca595b77364b3d0ed7c89937ab6dc4182ebde9af"
MANIFEST_SHA = "1f21b834d3476868975c67b3ac4d7e1351ec2142e3d0235e9d2fc4c910c72bab"
INPUT_MANIFEST_SHA = "d5100e2448079a733856c23e1a584c63e2b8979d19a3f0f1d186a8ce6aaf1fa4"
ARCHIVE_SHA = "09c4e1d9547d2072c21544f1cd9dbaf681293a9813fa7c5f08938d85bb102d20"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def now():
    return datetime.now(timezone.utc).isoformat()

def save(path, record):
    temporary = path.with_name(path.name + ".partial")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)
    path.chmod(0o600)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-root", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--controller-sha256", required=True)
    args = parser.parse_args()
    assert sha(__file__) == args.controller_sha256
    root = args.task_root
    source = root / "frozen_runner_v1"
    output = root / "run_20261230_v1"
    output.mkdir(mode=0o700, exist_ok=False)
    receipt_path = output / "GELU_EXECUTION_RECEIPT.private.json"
    started = time.perf_counter()
    receipt = {
        "schema": "pft-gelu-fixed-native-execution-receipt-v1",
        "started_at_utc": now(), "outer_timeout_seconds": 600,
        "fit_timeout_seconds": 240, "native_timeout_seconds": 240,
        "controller_source_sha256": args.controller_sha256,
        "source_archive_sha256": ARCHIVE_SHA,
        "source_manifest_sha256": MANIFEST_SHA,
        "protocol_sha256": PROTOCOL_SHA, "input_manifest_sha256": INPUT_MANIFEST_SHA,
        "input_sha256": INPUT_SHA, "optimization_retries": 0,
        "candidate_selection_performed": False, "production_writes": 0,
        "stages": [], "error": None, "completed_both_stages": False,
    }
    common = [
        "--inputs", str(root / "LAYA_GELU_INPUTS.private.npz"),
        "--input-manifest", str(source / "GELU_INPUT_MANIFEST.json"),
        "--protocol", str(source / "GELU_PROTOCOL.json"),
        "--protocol-sha256", PROTOCOL_SHA,
        "--source-manifest", str(source / "GELU_RUNNER_SOURCE_MANIFEST.json"),
        "--source-manifest-sha256", MANIFEST_SHA,
        "--source-root", str(source),
    ]
    environment = os.environ.copy()
    environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                       MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    bootstrap = ("import sys,runpy;"
                 "sys.path.insert(0," + repr(str(args.dependencies)) + ");"
                 "sys.path.insert(0," + repr(str(source)) + ");"
                 "entry=sys.argv.pop(1);sys.argv[0]=entry;"
                 "runpy.run_path(entry,run_name='__main__')")
    def verify_sources():
        assert sha(root / "FROZEN_GELU_SOURCE.zip") == ARCHIVE_SHA
        assert sha(source / "GELU_RUNNER_SOURCE_MANIFEST.json") == MANIFEST_SHA
        manifest = json.loads((source / "GELU_RUNNER_SOURCE_MANIFEST.json").read_text())
        assert len(manifest["files"]) == 13
        for entry in manifest["files"]:
            path = source / entry["path"]
            assert path.is_file() and not path.is_symlink()
            assert path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"]
        assert sha(root / "LAYA_GELU_INPUTS.private.npz") == INPUT_SHA
        assert sha(source / "GELU_PROTOCOL.json") == PROTOCOL_SHA
        assert sha(source / "GELU_INPUT_MANIFEST.json") == INPUT_MANIFEST_SHA

    def stage(label, entry, stage_args):
        row = {"stage": label, "started_at_utc": now(), "timeout_seconds": 240,
               "returncode": None, "timed_out": False}
        receipt["stages"].append(row)
        save(receipt_path, receipt)
        tick = time.perf_counter()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        stdout_path = output / (label + ".stdout.log")
        stderr_path = output / (label + ".stderr.log")
        try:
            with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
                completed = subprocess.run(
                    [args.python, "-I", "-B", "-c", bootstrap, str(source / entry)]
                    + common + stage_args, cwd=source, env=environment,
                    stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                    timeout=240, check=False)
                row["returncode"] = completed.returncode
        except subprocess.TimeoutExpired:
            row["timed_out"] = True
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            row.update(completed_at_utc=now(), wall_seconds_including_import=time.perf_counter()-tick,
                       cpu_user_seconds=after.ru_utime-before.ru_utime,
                       cpu_system_seconds=after.ru_stime-before.ru_stime,
                       cumulative_child_peak_rss_kib=after.ru_maxrss)
            for key, path in [("stdout", stdout_path), ("stderr", stderr_path)]:
                if path.is_file():
                    row[key] = {"filename": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}
            save(receipt_path, receipt)
        print(json.dumps({"stage": label, "returncode": row["returncode"],
                          "timed_out": row["timed_out"], "wall_seconds": row["wall_seconds_including_import"]}), flush=True)
        if row["timed_out"] or row["returncode"] != 0:
            raise RuntimeError("bounded stage failed: " + label)

    try:
        verify_sources()
        receipt["preflight_frozen_identity_verified"] = True
        save(receipt_path, receipt)
        fit_directory = output / "fit"
        stage("fit", "run_gelu_protocol.py", ["--out", str(fit_directory)])
        seal_path = fit_directory / "GELU_FIT_SEAL.json"
        seal = json.loads(seal_path.read_text())
        assert seal["input_sha256"] == INPUT_SHA
        assert seal["protocol_sha256"] == PROTOCOL_SHA
        assert seal["source_manifest_sha256"] == MANIFEST_SHA
        assert seal["all_planned_candidates_recorded"] == 12
        assert seal["no_selection_performed"] is True
        assert sha(fit_directory / "GELU_F64_RESULTS.json") == seal["results_sha256"]
        assert sha(fit_directory / "GELU_CANDIDATES.private.npz") == seal["candidate_archive_sha256"]
        fit_result = json.loads((fit_directory / "GELU_F64_RESULTS.json").read_text())
        assert fit_result["complete"] and len(fit_result["records"]) == 12
        seal_sha = sha(seal_path)
        receipt["fit_seal_verified_before_native"] = {
            "fit_seal_sha256": seal_sha, "results_sha256": seal["results_sha256"],
            "candidate_archive_sha256": seal["candidate_archive_sha256"],
            "planned_records": 12, "exported_candidates": fit_result["exported_candidates"],
            "failed_candidates": fit_result["failed_candidates"], "verified_at_utc": now()}
        save(receipt_path, receipt)
        verify_sources()
        if time.perf_counter()-started >= 360:
            raise TimeoutError("insufficient remaining outer budget for full native cap")
        stage("native", "replay_gelu_candidates.py",
              ["--out", str(output / "native"), "--fit-seal", str(seal_path),
               "--fit-seal-sha256", seal_sha])
        native_result = json.loads((output / "native" / "GELU_NATIVE_RESULTS.json").read_text())
        assert native_result["fit_seal_sha256"] == seal_sha
        verify_sources()
        receipt["completed_both_stages"] = True
        receipt["input_and_source_bytes_unchanged"] = True
    except BaseException as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        files = []
        for path in sorted(output.rglob("*")):
            if path.is_file() and path != receipt_path and not path.name.endswith(".partial"):
                files.append({"path": str(path.relative_to(output)), "bytes": path.stat().st_size, "sha256": sha(path)})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["artifacts"] = files
        receipt["completed_at_utc"] = now()
        receipt["outer_cost"] = {
            "wall_seconds": time.perf_counter()-started,
            "controller_cpu_user_seconds": usage.ru_utime, "controller_cpu_system_seconds": usage.ru_stime,
            "child_cpu_user_seconds": children.ru_utime, "child_cpu_system_seconds": children.ru_stime,
            "child_peak_rss_kib": children.ru_maxrss}
        save(receipt_path, receipt)
        print(json.dumps({"completed_both_stages": receipt["completed_both_stages"],
                          "error": receipt["error"],
                          "receipt_sha256": sha(receipt_path), "receipt_bytes": receipt_path.stat().st_size,
                          "artifacts": files, "outer_cost": receipt["outer_cost"]}), flush=True)
    return 0 if receipt["completed_both_stages"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
