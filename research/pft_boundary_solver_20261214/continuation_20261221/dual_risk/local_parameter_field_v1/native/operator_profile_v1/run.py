"""One supervised old-track profiling replay; failure and partial outputs are retained."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import traceback
from worker import atomic_json, check_manifest, identity, read_json


def main():
    parser = argparse.ArgumentParser()
    for name in ("study-dir", "candidate-dir", "model-path", "corpus", "reference-dir", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--frozen-commit", required=True)
    args = parser.parse_args()
    own, out = Path(__file__).resolve().parent, args.output
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {"schema": "pft.operator-profile.supervisor.v1", "completed": False,
        "all_checks_passed": False, "child_launches": 0, "automatic_retries": 0,
        "timed_out": False, "frozen_commit": args.frozen_commit,
        "new_unseen_inputs_used": False, "model_or_source_mutations_requested": False}
    child = None
    try:
        if not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
            raise ValueError("explicit published freeze commit required")
        source_id = identity(own/"SOURCE_MANIFEST.json")
        if source_id["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("source manifest differs from explicit freeze")
        manifest, protocol = read_json(own/"SOURCE_MANIFEST.json"), read_json(own/"PROTOCOL.json")
        report["source_manifest"] = source_id
        report["source_files"] = check_manifest(own, manifest["files"])
        report["protocol"] = protocol
        report["environment_overrides"] = protocol["thread_environment"]
        environment = os.environ.copy()
        environment.update(protocol["thread_environment"])
        command = [sys.executable, "-B", str(own/"worker.py")]
        for name in ("study_dir", "candidate_dir", "model_path", "corpus", "reference_dir", "output"):
            command += ["--"+name.replace("_", "-"), str(getattr(args, name))]
        command += ["--frozen-commit", args.frozen_commit,
            "--expected-source-manifest-sha256", args.expected_source_manifest_sha256]
        with (out/"STDOUT.txt").open("xb") as stdout, (out/"STDERR.txt").open("xb") as stderr:
            child = subprocess.Popen(command, env=environment, stdout=stdout, stderr=stderr,
                                     start_new_session=True)
            report["child_launches"] = 1
            try:
                report["child_exit_code"] = child.wait(timeout=protocol["child_wall_timeout_seconds"])
            except subprocess.TimeoutExpired:
                report["timed_out"] = True
                os.killpg(child.pid, signal.SIGKILL)
                report["child_exit_code"] = child.wait()
        report["worker_result_file"] = identity(out/"WORKER_RESULTS.json") if (out/"WORKER_RESULTS.json").exists() else None
        if report["worker_result_file"] is not None:
            try:
                worker = read_json(out/"WORKER_RESULTS.json")
                report["worker_summary"] = {k: worker.get(k) for k in
                    ("completed", "all_checks_passed", "scientific_launches", "science_completed",
                     "all_scientific_checks", "wall_seconds", "cpu_seconds", "maximum_rss_kib")}
                report["completed"] = bool(worker.get("completed"))
                report["all_checks_passed"] = bool(not report["timed_out"]
                    and report["child_exit_code"] == 0 and worker.get("all_checks_passed") is True)
            except Exception as error:
                report["worker_result_parse_error"] = type(error).__name__+": "+str(error)
        else:
            report["worker_result_missing"] = True
    except BaseException as error:
        raw = traceback.format_exc()
        (out/"FAILURE.private.txt").write_text(raw)
        for name in ("study_dir", "candidate_dir", "model_path", "corpus", "reference_dir", "output"):
            raw = raw.replace(str(getattr(args, name)), "<"+name+">")
        raw = raw.replace(str(own), "<profile-source>")
        (out/"FAILURE.txt").write_text(raw)
        report["failure"] = {"type": type(error).__name__, "message": raw.splitlines()[-1]}
    finally:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            report["child_exit_code"] = child.wait()
            report["forced_finalization_stop"] = True
        report["wall_seconds"] = time.monotonic()-started
        report["retained_files"] = {p.relative_to(out).as_posix(): identity(p)
            for p in sorted(out.rglob("*")) if p.is_file()}
        atomic_json(out/"RESULTS.json", report)
    print(json.dumps({k: report.get(k) for k in
        ("completed", "all_checks_passed", "child_launches", "timed_out", "wall_seconds")}))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
