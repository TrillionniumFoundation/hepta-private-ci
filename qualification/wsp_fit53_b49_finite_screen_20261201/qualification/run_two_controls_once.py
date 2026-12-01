"""One standard-library launcher for the two frozen public toy controls."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

NAMES = [
    "test_screen.FixedWitnessControls.test_known_support1_and_support2_certificates",
    "test_screen.FixedWitnessControls.test_support3_counterexample_and_closed_ball_equality",
]

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))

def main(source, plan_sha, output):
    source, output = Path(source), Path(output)
    raw = (source / "CONTROL_PLAN.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != plan_sha:
        raise ValueError("frozen control plan changed")
    plan = json.loads(raw)
    if plan["status"] != "FROZEN_FOR_TWO_PUBLIC_TOY_CONTROLS":
        raise ValueError("control definitions are not frozen")
    expected = ["python", "-B", "-m", "unittest", "-v", *NAMES]
    if plan["command"] != expected or plan["expected_test_count"] != 2:
        raise ValueError("exact two names only")
    for name, wanted in plan["source_files"].items():
        if pin((source / name).read_bytes()) != wanted:
            raise ValueError("control source differs")
    python_pin = pin(Path(sys.executable).resolve().read_bytes())
    if python_pin != plan["python_executable_pin"]:
        raise ValueError("frozen Python executable differs")
    output.mkdir(mode=0o700, exist_ok=False)
    argv = [sys.executable, *expected[1:]]
    write(output / "COMMAND.json", {"argv": argv, "plan_sha256": plan_sha,
        "source_files": plan["source_files"], "python": python_pin, "one_child": True,
        "no_automatic_retry": True, "private_arrays": 0, "models": 0, "DP": 0})
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONSTARTUP"):
        env.pop(key, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[key] = "1"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    timed_out = False
    with (output / "STDOUT.log").open("xb") as stdout, (output / "STDERR.log").open("xb") as stderr:
        process = subprocess.Popen(argv, cwd=source, stdin=subprocess.DEVNULL, stdout=stdout,
                                   stderr=stderr, env=env, preexec_fn=limits)
        try:
            returncode = process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            returncode = process.wait()
        stdout.flush(); os.fsync(stdout.fileno())
        stderr.flush(); os.fsync(stderr.fileno())
    elapsed = time.monotonic() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    stdout = (output / "STDOUT.log").read_bytes()
    stderr = (output / "STDERR.log").read_bytes()
    user, system = after.ru_utime - before.ru_utime, after.ru_stime - before.ru_stime
    tests = [name for name in NAMES if (name.rsplit(".", 1)[-1] + " (") in stderr.decode()]
    count = re.search(rb"Ran ([0-9]+) tests? in ", stderr)
    count = int(count.group(1)) if count else None
    passed = (returncode == 0 and not timed_out and count == 2 and len(tests) == 2
              and user + system <= 10 and elapsed <= 15)
    result = {"schema": "hepta-b49-two-public-toy-control-result-v1",
        "passed": passed, "returncode": returncode, "timed_out": timed_out,
        "child_pid": process.pid, "direct_child_reaped": True,
        "tests": NAMES, "observed_test_count": count, "toy_screen_calls_from_fixed_tests": 4 if passed else None,
        "stdout": pin(stdout), "stderr": pin(stderr), "waited_child_user_cpu": user,
        "waited_child_system_cpu": system, "waited_child_cpu_seconds": user + system,
        "waited_child_wall_seconds": elapsed, "controller_process_cpu_prefix_seconds": time.process_time(),
        "cost_scope": "One direct unittest child; measured RUSAGE_CHILDREN delta and waited wall. Controller prefix separate; final receipt/exit tail excluded.",
        "source_files": plan["source_files"], "plan_sha256": plan_sha,
        "private_arrays": 0, "models": 0, "DP": 0, "original_screens": 0, "prior_controls_rerun": 0}
    write(output / "CONTROL_RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if passed else 1

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("source_root frozen_control_plan_sha256 create_only_output")
    raise SystemExit(main(*sys.argv[1:]))

