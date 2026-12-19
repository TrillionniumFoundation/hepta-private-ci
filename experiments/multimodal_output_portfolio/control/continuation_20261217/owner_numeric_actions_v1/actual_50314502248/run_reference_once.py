"""One bounded invocation of the frozen numeric receiver on actual CI originals."""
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

ROOT = Path(__file__).resolve().parent
ORIGIN = Path("/workspace/hepta-ndu-research/publication_queue/control_theory/owner_numeric_binding_v1")
FILES = {
    "verify_owner_numeric.py": "5db4c835f5af7b468adeacc77b41ed11bef151270afeec69542d3e749bfeecd8",
    "owner_numeric_frames.py": "b34e7e12e4d4e11b6de4784e7697407ff40c7d8d597fa3ae350a9274156f9d45",
    "empirical_entropic_interval.py": "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a",
}
stage = ROOT / "reference_sources"
stage.mkdir()
for name, expected in FILES.items():
    raw = (ORIGIN / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    with (stage / name).open("xb") as f:
        f.write(raw)
artifact = ROOT / "complete_originals/gate"
receipt_sha = "7f222f07182426ff0bc753b16c5411e5b40cab063bd6054249a96352ea86fef1"
assert hashlib.sha256((artifact / "execution_receipt.json").read_bytes()).hexdigest() == receipt_sha
cpu = min(os.sched_getaffinity(0))
argv = [sys.executable, "-I", "-B", str(stage / "verify_owner_numeric.py"),
        "--artifact-root", str(artifact), "--receipt-sha256", receipt_sha,
        "--output", str(ROOT / "reference_actual_v1")]
def limits():
    os.setsid()
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
    os.umask(0o077)
started = time.monotonic()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out = False
with (ROOT / "reference.stdout.original.txt").open("xb") as out, (ROOT / "reference.stderr.original.txt").open("xb") as err:
    process = subprocess.Popen(argv, cwd=ROOT, stdout=out, stderr=err, preexec_fn=limits)
    try:
        exit_code = process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            exit_code = process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait(timeout=1)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
try:
    os.killpg(process.pid, 0)
    absent = False
except ProcessLookupError:
    absent = True
def info(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
result = {"schema": "hepta.owner-numeric.reference.execution.v1",
          "argv": argv, "source_sha256": FILES, "actual_receipt_sha256": receipt_sha,
          "python": platform.python_version(), "cpu_affinity": [cpu],
          "limits": {"cpu_soft_seconds": 5, "cpu_hard_seconds": 6, "wall_timeout_seconds": 10,
                     "address_space_bytes": 134217728, "file_size_bytes": 262144},
          "exit_code": exit_code, "timed_out": timed_out, "group_absent": absent,
          "elapsed_seconds": time.monotonic() - started,
          "child_user_cpu_seconds": after.ru_utime - before.ru_utime,
          "child_system_cpu_seconds": after.ru_stime - before.ru_stime,
          "child_reported_maxrss_bytes": after.ru_maxrss * 1024,
          "stdout": info(ROOT / "reference.stdout.original.txt"),
          "stderr": info(ROOT / "reference.stderr.original.txt"),
          "rust_or_test_reexecuted": False, "old_interval_verifier_reexecuted": False,
          "candidate_accepted": False}
report = ROOT / "reference_actual_v1/verification.json"
if report.is_file():
    result["verification"] = info(report)
    result["verification_passed"] = json.loads(report.read_bytes()).get("passed")
else:
    result["verification"] = None
with (ROOT / "REFERENCE_EXECUTION.json").open("x") as f:
    json.dump(result, f, sort_keys=True, indent=2)
    f.write("\n")
print(json.dumps(result, sort_keys=True))
raise SystemExit(0 if exit_code == 0 and absent and not timed_out and result.get("verification_passed") else 1)
