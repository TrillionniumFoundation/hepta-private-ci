"""Run one frozen, bounded local arithmetic-control batch; no remote/model work."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        raise ValueError("full source commit required")
    root = Path(__file__).resolve().parent
    freeze_path = root / "SOURCE_FREEZE.json"
    if digest(freeze_path) != args.freeze_sha256:
        raise ValueError("freeze identity differs")
    freeze = json.loads(freeze_path.read_bytes())
    names = [r["path"] for r in freeze["files"]]
    if len(names) != len(set(names)) or any(Path(n).is_absolute() or ".." in Path(n).parts for n in names):
        raise ValueError("bounded source paths required")
    before = {n: digest(root / n) for n in names}
    if any(before[r["path"]] != r["sha256"] for r in freeze["files"]):
        raise ValueError("frozen source differs")
    runtime = freeze["runtime"]
    exe = Path(sys.executable).resolve()
    if (str(exe) != runtime["executable"] or digest(exe) != runtime["sha256"]
            or platform.python_version() != runtime["python"]):
        raise ValueError("new runtime identity differs")
    args.output.mkdir(parents=True, exist_ok=False)
    command = [str(exe), "-E", "-s", "-B", "-m", "unittest", "-v", "test_backend_perturbation"]
    started = time.monotonic()
    started_utc = datetime.now(timezone.utc).isoformat()

    def limits():
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024, 256 * 1024))

    child = subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             start_new_session=True, preexec_fn=limits)
    timed_out = False
    try:
        out, err = child.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(child.pid, signal.SIGKILL)
        out, err = child.communicate()
    (args.output / "stdout.log").write_bytes(out)
    (args.output / "stderr.log").write_bytes(err)
    after = {n: digest(root / n) for n in names}
    parsed, parse_error = None, None
    try:
        if child.returncode == 0 and not timed_out:
            parsed = json.loads(out)
    except (ValueError, UnicodeError) as error:
        parse_error = type(error).__name__
    log = err.decode("utf-8", "replace")
    expected = freeze["test_functions"]
    passed = [n for n in expected if re.search(
        r"^" + re.escape(n) + r" \(test_backend_perturbation\.BoundsControls\."
        + re.escape(n) + r"\) \.\.\. ok$", log, re.MULTILINE)]
    result = {
        "source_commit": args.source_commit, "freeze_sha256": args.freeze_sha256,
        "command": command, "started_at_utc": started_utc,
        "ended_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": time.monotonic() - started, "runtime": runtime,
        "source_before": before, "source_after": after,
        "freeze_after_sha256": digest(freeze_path), "runtime_after_sha256": digest(exe),
        "returncode": child.returncode, "timed_out": timed_out,
        "test_functions": expected, "exact_passed_functions": passed,
        "stdout_sha256": hashlib.sha256(out).hexdigest(),
        "stderr_sha256": hashlib.sha256(err).hexdigest(),
        "output_bytes": len(out) + len(err), "output_limit_checked_after_execution": True,
        "parse_error": parse_error, "control_output": parsed,
        "new_model_forwards": 0, "new_scientific_fits": 0,
        "format_status": "NOT_RUN", "tests_after_format": False,
    }
    result["accepted"] = (
        child.returncode == 0 and not timed_out and before == after
        and digest(freeze_path) == args.freeze_sha256 and digest(exe) == runtime["sha256"]
        and len(out) + len(err) <= 128 * 1024 and passed == expected
        and isinstance(parsed, dict) and parsed.get("fixed_2x2_closed_form_evaluations") == 12
        and parsed.get("new_model_forwards") == parsed.get("scientific_fits") == 0)
    (args.output / "EXECUTION.json").write_text(json.dumps(result, indent=2) + "\n")
    if isinstance(parsed, dict) and "observed_hidden_bound" in parsed:
        (args.output / "OBSERVED_HIDDEN_BOUND.json").write_text(
            json.dumps(parsed["observed_hidden_bound"], indent=2) + "\n")
    print(json.dumps({"accepted": result["accepted"], "returncode": child.returncode,
                      "elapsed_seconds": result["elapsed_seconds"], "passed": len(passed),
                      "output": str(args.output)}))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
