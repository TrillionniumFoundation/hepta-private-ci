"""Run the once-authorized six tests and five-case campaign; retain all outcomes."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_SHA = "a134ac96b1088a88d1d920533137bb3787202043ad7984be86e4ac10fec7b352"
MODEL_SHA = "d39e2b2aac855d256c2f0071932b89ce43df4b5a73054a7d9290dfb42ebb41f7"
PLAN_SHA = "1712822b0d90b9489aa4a22368dff67b81bf7cf00993fd19347d1e17eb8b2c31"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    output = ROOT / "validation" / "execution"
    output.mkdir(exist_ok=False)
    raw_manifest = (ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_bytes()
    if digest(raw_manifest) != MANIFEST_SHA:
        raise ValueError("independently pinned complete manifest differs")
    manifest = json.loads(raw_manifest)
    expected_names = {"models.py", "PLAN.json", "PLAN.sha256", "gain.py",
                      "experiment.py", "test_gain.py"}
    if set(manifest) != expected_names:
        raise ValueError("source manifest inventory differs")
    for name, identity in manifest.items():
        raw = (ROOT / name).read_bytes()
        if {"bytes": len(raw), "sha256": digest(raw)} != identity:
            raise ValueError("pre-execution source identity mismatch: " + name)
    model = (ROOT / "models.py").read_bytes()
    plan_bytes = (ROOT / "PLAN.json").read_bytes()
    plan = json.loads(plan_bytes)
    git_blob = hashlib.sha1(b"blob " + str(len(model)).encode() + b"\0" + model).hexdigest()
    if digest(model) != MODEL_SHA or digest(plan_bytes) != PLAN_SHA:
        raise ValueError("original externally reviewed source or plan differs")
    if git_blob != "896f7f7dc3965030476f00e7b6bf76655480bf00" or plan["source_git_blob"] != git_blob:
        raise ValueError("original Git model blob differs")
    if (ROOT / "PLAN.sha256").read_text().split()[0] != PLAN_SHA:
        raise ValueError("plan sidecar differs")
    verification = dict(status="PASSED", checked_before_model_construction=True,
        complete_manifest_sha256=MANIFEST_SHA, model_git_blob=git_blob,
        source_commit=plan["source_commit"], source_path=plan["source_path"],
        plan_sha256=PLAN_SHA, files=manifest, observed_at_utc=datetime.now(timezone.utc).isoformat())
    (output / "preflight.json").write_text(json.dumps(verification, indent=2) + "\n")
    with tarfile.open(output / "executed-source.tar.gz", "w:gz") as archive:
        for name in sorted(expected_names | {"PRE_EXECUTION_SOURCE_MANIFEST.json",
                                             "PRE_EXECUTION_SOURCE_MANIFEST.sha256"}):
            archive.add(ROOT / name, arcname=name)
    summary = dict(schema="hepta.actual-kernel-once-execution.v1",
        runner_sha256=digest(Path(__file__).read_bytes()), python=sys.version,
        numpy=importlib.metadata.version("numpy"), platform=platform.platform(),
        commands=[], training_steps=0, external_model_calls=0, cloud_allocations=0,
        gpu_jobs=0, billing_currency=None, billing_note="No monetary billing measurement; local CPU only.",
        task_started_at_utc=datetime.now(timezone.utc).isoformat())
    for name, args in [
        ("tests", [sys.executable, "-B", "-m", "unittest", "test_gain", "-v"]),
        ("campaign", [sys.executable, "-B", "experiment.py", "--output", str(ROOT / "results")]),
    ]:
        started, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
        command = dict(name=name, args=args, cwd=str(ROOT),
                       started_at_utc=datetime.now(timezone.utc).isoformat())
        try:
            result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=60)
            stdout, stderr = result.stdout, result.stderr
            command.update(returncode=result.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            command.update(returncode=None, timed_out=True, timeout_seconds=60)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        (output / (name + ".stdout")).write_bytes(stdout)
        (output / (name + ".stderr")).write_bytes(stderr)
        command.update(wall_seconds=time.perf_counter()-started,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            stdout_sha256=digest(stdout), stderr_sha256=digest(stderr))
        summary["commands"].append(command)
        (output / (name + ".command.json")).write_text(json.dumps(command, indent=2) + "\n")
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    test_log = (output / "tests.stderr").read_text()
    summary["tests"] = dict(executed=int(re.search(r"Ran (\d+) tests", test_log).group(1))
                           if re.search(r"Ran (\d+) tests", test_log) else None,
                           status_ok="\nOK\n" in test_log,
                           observe_calls_from_executed_test_source=3,
                           observe_state_rows_from_executed_test_source=4,
                           count_scope="call-site accounting, not an independent runtime meter")
    report_path = ROOT / "results/report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else None
    summary["campaign"] = dict(status=report.get("status") if report else "NO_REPORT",
        cases=len(report["cases"]) if report else 0,
        execution_counts=report.get("execution_counts") if report else None,
        report_sha256=digest(report_path.read_bytes()) if report else None)
    summary["executed_source_archive_sha256"] = digest((output / "executed-source.tar.gz").read_bytes())
    summary["task_finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    summary["all_expected_execution_checks"] = (
        all(c["returncode"] == 0 for c in summary["commands"])
        and summary["tests"]["executed"] == 6 and summary["tests"]["status_ok"]
        and report is not None and report["status"] == "COMPLETED"
        and len(report["cases"]) == 5)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    raise SystemExit(0 if summary["all_expected_execution_checks"] else 1)


if __name__ == "__main__":
    main()
