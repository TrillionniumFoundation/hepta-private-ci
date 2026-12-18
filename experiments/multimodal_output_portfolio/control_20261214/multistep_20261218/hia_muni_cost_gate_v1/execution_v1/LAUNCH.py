"""Bound one published native gate validation and retain exact process evidence."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path("/workspace/scratch/81f07e346b54")
NAMESPACE = ROOT / "hia_native_19b08df_81f0_v1"
SOURCE = ROOT / "hia_gate_draft_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/hia_muni_cost_gate_v1"
PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3"
COMMIT = "19b08df6d48487ed2329d9c6eab7b0596932af30"
PREFIX = "experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/hia_muni_cost_gate_v1"
PROBE = """import json,os,pathlib,resource,sys
path=pathlib.Path(sys.argv[1])
report={'pid':os.getpid(),'rlimit_as_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),'rlimit_cpu_seconds':list(resource.getrlimit(resource.RLIMIT_CPU)),'memory_scope':'Per-process virtual address-space limit, inherited by descendants; no aggregate cgroup interface exists in this executor.'}
assert report['rlimit_as_bytes']==[1073741824,1073741824]
assert report['rlimit_cpu_seconds']==[600,600]
with path.open('x') as stream: json.dump(report,stream,indent=2);stream.write('\\n')
os.execv(sys.executable,[sys.executable,*sys.argv[2:]])
"""


def main():
    NAMESPACE.mkdir()
    command = [
        "/usr/bin/timeout", "--signal=TERM", "--kill-after=10s", "600s",
        "/usr/bin/prlimit", "--as=1073741824:1073741824", "--cpu=600:600", "--",
        PYTHON, "-c", PROBE, str(NAMESPACE / "LIMITS_ACTUAL.json"),
        str(SOURCE / "run_native_gate.py"),
        "--source-root", str(ROOT / "hia_source_recovery_git"),
        "--published-repo", str(ROOT / "actor_recovery"),
        "--published-commit", COMMIT, "--published-prefix", PREFIX,
        "--output", str(NAMESPACE / "results"),
    ]
    request = {
        "schema": "hepta.ndu.muni-native-validation.local-request.v1",
        "source_commit": COMMIT, "command": command, "cwd": str(ROOT),
        "environment_overrides": {"PYTHONDONTWRITEBYTECODE": "1"},
        "wall_timeout_seconds": 600, "termination_grace_seconds": 10,
        "memory_limit_bytes": 1073741824, "memory_limit_mechanism": "RLIMIT_AS",
        "memory_limit_scope": "Each validation process and descendant, not an aggregate cgroup.",
        "cpu_limit_seconds_per_process": 600, "attempt": 1,
        "launcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    with (NAMESPACE / "REQUEST.json").open("x") as stream:
        json.dump(request, stream, indent=2); stream.write("\n")
    started, began = datetime.now(timezone.utc).isoformat(), time.monotonic()
    supervisor_timeout = False
    with (NAMESPACE / "STDOUT.raw.txt").open("xb") as stdout, (NAMESPACE / "STDERR.raw.txt").open("xb") as stderr:
        process = subprocess.Popen(command, cwd=ROOT,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            code = process.wait(timeout=630)
        except subprocess.TimeoutExpired:
            supervisor_timeout = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait(timeout=10)
    end = {
        "schema": "hepta.ndu.muni-native-validation.local-exit.v1",
        "source_commit": COMMIT, "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "process_returncode": code, "supervisor_timeout": supervisor_timeout,
        "wall_seconds_including_limit_probe_and_process_startup": time.monotonic() - began,
        "stdout_sha256": hashlib.sha256((NAMESPACE / "STDOUT.raw.txt").read_bytes()).hexdigest(),
        "stderr_sha256": hashlib.sha256((NAMESPACE / "STDERR.raw.txt").read_bytes()).hexdigest(),
        "stdout_bytes": (NAMESPACE / "STDOUT.raw.txt").stat().st_size,
        "stderr_bytes": (NAMESPACE / "STDERR.raw.txt").stat().st_size,
        "limits_observed": json.loads((NAMESPACE / "LIMITS_ACTUAL.json").read_text())
                            if (NAMESPACE / "LIMITS_ACTUAL.json").exists() else None,
    }
    with (NAMESPACE / "END.json").open("x") as stream:
        json.dump(end, stream, indent=2); stream.write("\n")
    print(json.dumps(end, indent=2), flush=True)
    raise SystemExit(code if code >= 0 else 128 - code)


if __name__ == "__main__":
    main()

