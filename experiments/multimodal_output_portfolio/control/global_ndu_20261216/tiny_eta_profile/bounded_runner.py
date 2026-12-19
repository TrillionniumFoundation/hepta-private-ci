"""One bounded execution of the separately reviewed stdlib tiny-eta gate."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "tiny_eta_budget.py": "be3b93ef238afcb1c0884ff87d176125ea1b4579",
    "fixtures.json": "6b4297e24d476b23f64409e8e7df46ea516fed95",
    "verify_tiny_eta_budget.py": "744d41df933496533d8f2e5e55e99410c746a171",
}


def identity(path):
    raw = path.read_bytes()
    return {"name": path.name, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def main():
    paths = [ROOT / name for name in EXPECTED] + [Path(__file__).resolve()]
    before = [identity(path) for path in paths]
    if any(item["git_blob"] != EXPECTED[item["name"]]
           for item in before if item["name"] in EXPECTED):
        raise RuntimeError("predeclared input identity mismatch")
    output_names = ("verification.json", "execution_receipt.json", "stdout.log", "stderr.log")
    if any((ROOT / name).exists() for name in output_names):
        raise FileExistsError("preserve the earlier execution and use no blind rerun")
    cpu = min(os.sched_getaffinity(0))
    def limits():
        os.sched_setaffinity(0, {cpu})
        os.nice(10)
        resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    command = [sys.executable, str(ROOT / "verify_tiny_eta_budget.py"),
               "--planner", str(ROOT / "tiny_eta_budget.py"),
               "--fixtures", str(ROOT / "fixtures.json"),
               "--output", str(ROOT / "verification.json")]
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = datetime.now(timezone.utc).isoformat()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    clock = time.monotonic()
    timed_out, exit_code = False, None
    with (ROOT / "stdout.log").open("xb") as out, (ROOT / "stderr.log").open("xb") as err:
        try:
            run = subprocess.run(command, stdout=out, stderr=err, env=env,
                                 preexec_fn=limits, timeout=20, check=False)
            exit_code = run.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    wall = time.monotonic() - clock
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = [identity(path) for path in paths]
    receipt = {
        "schema": "hepta-tiny-eta-bounded-execution-v1",
        "scope": "one stdlib engineering gate; no reward/model/training evaluation",
        "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "executable": sys.executable, "command": command,
        "source_before": before, "source_after": after, "source_unchanged": before == after,
        "limits": {"cpu_affinity": [cpu], "nice_increment": 10,
                   "cpu_seconds_soft": 8, "cpu_seconds_hard": 9,
                   "address_space_bytes": 256 * 1024**2, "wall_seconds": 20},
        "exit_code": exit_code, "timed_out": timed_out, "wall_seconds": wall,
        "child_user_seconds": usage_after.ru_utime - usage_before.ru_utime,
        "child_system_seconds": usage_after.ru_stime - usage_before.ru_stime,
        "child_max_rss_bytes": usage_after.ru_maxrss * 1024,
        "outputs": [identity(ROOT / name) for name in
                    ("verification.json", "stdout.log", "stderr.log") if (ROOT / name).exists()],
        "actual_just_fmt_executed_by_this_runner": False,
        "scientific_trial": False, "training_updates": 0, "random_draws": 0,
    }
    (ROOT / "execution_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    return 0 if exit_code == 0 and not timed_out and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
