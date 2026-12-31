"""Run one frozen exact-control process and preserve original source and outputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

PINS = {
    "fraction_controls.py": "b0cd1c35e51bb5fb6d82e01f065a579e65fdea3165ccb62bb1ee9362136cdd7c",
    "PROTOCOL.json": "8b2d313fac80ada7eb5bfaec26b667279f47ec805e9edc981e669c42b73a47a4",
    "CIRCUIT_DIRECT_EDIT_ZH.md": "b0df36e0035db4e5b3cba00e20ca30c4fbc03e60cb9d6d9457c2f061f2519813",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", required=True)
    output = Path(parser.parse_args().output_root).resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    start = time.monotonic_ns()
    receipt = {
        "schema": "hepta.circuit-direct-edit.single-ci-process.v1",
        "status": "entered", "outer_timeout_seconds": 40, "automatic_retry": False,
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "scientific_processes_started": 0, "fixed_source_sha256": PINS,
        "github": {k: os.environ.get(k) for k in
                   ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")},
    }
    child = None
    code = 1
    try:
        if os.environ.get("GITHUB_RUN_ATTEMPT", "1") != "1":
            raise RuntimeError("Only the first workflow attempt is admitted")
        (output / "source").mkdir()
        for name, expected in PINS.items():
            data = (source / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise RuntimeError("Frozen source changed: " + name)
            (output / "source" / name).write_bytes(data)
        for name in ("run_ci_once.py", "ROOT_STATIC_REVIEW.json"):
            shutil.copyfile(source / name, output / "source" / name)
        receipt["wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        argv = [sys.executable, "-I", "-B", str(source / "fraction_controls.py"),
                "--output", str(output / "science")]
        receipt["argv"] = argv
        (output / "REQUEST.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with (output / "stdout.log").open("xb") as out, (output / "stderr.log").open("xb") as err:
            child = subprocess.Popen(argv, stdout=out, stderr=err)
            receipt.update(scientific_processes_started=1, child_pid=child.pid)
            (output / "STARTED.json").write_text(json.dumps(receipt, indent=2) + "\n")
            try:
                child.wait(timeout=40)
                receipt["timed_out"] = False
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                receipt["timed_out"] = True
        receipt.update(child_reaped=True, exit_code=child.returncode)
        receipt["sources_unchanged"] = all(
            hashlib.sha256((source / name).read_bytes()).hexdigest() == expected
            for name, expected in PINS.items())
        result_path = output / "science" / "RESULTS.json"
        valid = False
        if result_path.is_file():
            raw = result_path.read_bytes()
            result = json.loads(raw)
            receipt.update(result_sha256=hashlib.sha256(raw).hexdigest(), result_bytes=len(raw))
            names = ("schema", "passed", "groups_planned", "groups_attempted", "groups_passed",
                     "assertions", "actual_counts", "cpu_ns", "wall_ns", "maxrss",
                     "maxrss_unit", "sources_unchanged", "real_users", "model_runs",
                     "training_runs", "native_compilations", "network_calls", "automatic_retries")
            receipt["scientific_summary"] = {k: result[k] for k in names}
            valid = (child.returncode == 0 and not receipt["timed_out"]
                     and receipt["sources_unchanged"] and result["sources_unchanged"]
                     and result["schema"] == "hepta.circuit-direct-edit.fraction-results.v1"
                     and all(type(result[k]) is int and result[k] == 0 for k in
                             ("real_users", "model_runs", "training_runs",
                              "native_compilations", "network_calls"))
                     and result["passed"] is True
                     and result["groups_planned"] == result["groups_attempted"] == result["groups_passed"] == 8
                     and result["automatic_retries"] == 0)
        receipt["status"] = "completed" if valid else "failed"
        code = 0 if valid else 1
    except Exception as exc:
        receipt.update(status="wrapper_failed", error=repr(exc))
        (output / "EXCEPTION.txt").write_text(traceback.format_exc())
        if child is not None and child.poll() is None:
            child.kill()
            child.wait()
            receipt["child_reaped"] = True
    receipt["wrapper_wall_ns"] = time.monotonic_ns() - start
    (output / "WRAPPER_STATUS.json").write_text(json.dumps(receipt, indent=2) + "\n")
    rows = []
    for path in sorted(output.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            rows.append({"path": path.relative_to(output).as_posix(),
                         "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    (output / "OUTPUT_MANIFEST.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return code

if __name__ == "__main__":
    raise SystemExit(main())
