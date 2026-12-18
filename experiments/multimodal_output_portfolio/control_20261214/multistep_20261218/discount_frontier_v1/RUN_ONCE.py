"""Run the finite, frozen standard-library diagnosis once."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parent


def identity(raw):
    return {"bytes": len(raw), "git_blob": hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest(),
            "sha256": hashlib.sha256(raw).hexdigest()}


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


parser = argparse.ArgumentParser()
parser.add_argument("--source-commit", required=True)
parser.add_argument("--input-dir", type=Path, required=True)
args = parser.parse_args()
if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
    raise ValueError("Full frozen source commit required")
protocol = json.loads((SOURCE / "PROTOCOL.json").read_bytes())
if platform.python_version() != protocol["runtime"]["python"]:
    raise ValueError("Frozen Python version differs")
binding = {}
for name, expected in protocol["source_files"].items():
    current = identity((SOURCE / name).read_bytes())
    if current != {k: expected[k] for k in current}:
        raise ValueError("Frozen source differs: " + name)
    binding[name] = current
for name in ("PROTOCOL.json", "RUN_ONCE.py"):
    binding[name] = identity((SOURCE / name).read_bytes())
for name, expected in protocol["input_files"].items():
    if identity((args.input_dir / name).read_bytes()) != expected["compressed"]:
        raise ValueError("Original compressed input differs: " + name)
execution = SOURCE / "execution_v3"
execution.mkdir(exist_ok=False)
output = SOURCE / "results_v3"
if output.exists():
    raise ValueError("Existing diagnostic output may not be replaced")
write_new(execution / "CLAIM.json", {"source_commit": args.source_commit, "created_utc": datetime.now(timezone.utc).isoformat(),
          "attempt": 3, "source_before": binding, "input_dir": str(args.input_dir.resolve()),
          "runtime": protocol["runtime"], "post_observation": True})
argv = [sys.executable, "-B", str(SOURCE / "diagnose.py"), "--input-dir", str(args.input_dir.resolve()),
        "--output", str(output)]


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["runtime"]["cpu_seconds"], protocol["runtime"]["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["runtime"]["memory_bytes"], protocol["runtime"]["memory_bytes"]))


started, usage_before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out = False
with (execution / "STDOUT.raw.txt").open("xb") as stdout, (execution / "STDERR.raw.txt").open("xb") as stderr:
    process = subprocess.Popen(argv, cwd=SOURCE, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                               start_new_session=True, preexec_fn=limits)
    write_new(execution / "DISPATCH.json", {"pid": process.pid, "argv": argv, "created_utc": datetime.now(timezone.utc).isoformat()})
    try:
        exit_code = process.wait(timeout=protocol["runtime"]["wall_seconds"])
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        exit_code = process.wait(timeout=5)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
after = {name: identity((SOURCE / name).read_bytes()) for name in binding}
input_after = {name: identity((args.input_dir / name).read_bytes()) for name in protocol["input_files"]}
unchanged = after == binding and all(input_after[n] == e["compressed"] for n, e in protocol["input_files"].items())
result = json.loads((output / "RESULT.json").read_bytes()) if (output / "RESULT.json").exists() else {}
complete = exit_code == 0 and not timed_out and unchanged and result.get("complete") is True
end = {"complete": complete, "source_commit": args.source_commit, "finished_utc": datetime.now(timezone.utc).isoformat(),
       "wall_seconds": time.monotonic() - started, "exit_code": exit_code, "timed_out": timed_out,
       "cpu_seconds": usage.ru_utime + usage.ru_stime - usage_before.ru_utime - usage_before.ru_stime,
       "max_rss_kib": usage.ru_maxrss, "sources_after": after, "inputs_after": input_after,
       "sources_and_inputs_unchanged": unchanged, "new_model_calls": 0, "fit_calls": 0}
write_new(execution / "END.json", end)
print(json.dumps(end, allow_nan=False), flush=True)
raise SystemExit(0 if complete else 1)
