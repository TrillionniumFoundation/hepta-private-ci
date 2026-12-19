"""One bounded recheck of existing original artifacts with Python assertions enabled."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time

ORIGINAL = Path("/tmp/hepta-native-1d09-recovery-20261217")
ROOT = Path("/tmp/hepta-native-assertion-recheck-20261217-v1")
SOURCE = "verify_recovered_archives.py"
PINS = {
    SOURCE: "628587463c3bc367298a455c794f41eaaf2e69a44491d8777e6f701fcffce8de",
    "native_1d09_shard_0.zip": "8bd21a7eac6f691242799f9a04359b67d018c69796c8ffa955761b76d0746256",
    "native_1d09_shard_1.zip": "160e32562fe37e5077c29d282c0f9dd3edb73d6c148bbae4545572a6990200f4",
    "native_1d09_shard_2.zip": "fe05730fecba79abd6a342d243095e65b8e2e040cfda961f799f826ff3346d7a",
    "native_1d09_shard_3.zip": "193c5eb96f51167058f7dd8e4de555f7c64c45fd1fe13cb0f57d0b68bf25383a",
}
OUTPUTS = {
    "native_verification.json": "34c476a856035a4bf99cd43904258a42aa91bd7d03f34de5a13495c634c59e52",
    "passed_test_identities.json.gz": "1143f7c0c663df84ce133d2c22b6177de7afe5928450839f278cec586b9796a3",
}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))

def main():
    for name, expected in PINS.items():
        if not (ORIGINAL / name).is_file() or sha(ORIGINAL / name) != expected:
            raise RuntimeError("missing or changed local original: " + name)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    stage = ROOT / "payload"
    stage.mkdir(mode=0o700)
    for name in PINS:
        shutil.copyfile(ORIGINAL / name, stage / name)
        if sha(stage / name) != PINS[name]:
            raise RuntimeError("copy identity mismatch")
    code = (
        "import json,os,resource,runpy,sys\n"
        "if sys.flags.optimize != 0: raise RuntimeError('assertions disabled')\n"
        "if not sys.flags.isolated or not sys.flags.ignore_environment: raise RuntimeError('not isolated')\n"
        "if len(os.sched_getaffinity(0)) != 1: raise RuntimeError('affinity mismatch')\n"
        "if resource.getrlimit(resource.RLIMIT_AS) != (268435456,268435456): raise RuntimeError('AS mismatch')\n"
        "if resource.getrlimit(resource.RLIMIT_CPU) != (5,6): raise RuntimeError('CPU mismatch')\n"
        "print(json.dumps({'optimize':sys.flags.optimize,'isolated':sys.flags.isolated,"
        "'ignore_environment':sys.flags.ignore_environment,'dont_write_bytecode':sys.flags.dont_write_bytecode,"
        "'python':sys.version,'executable':sys.executable,'cpu_affinity':sorted(os.sched_getaffinity(0)),"
        "'address_space_limit':resource.getrlimit(resource.RLIMIT_AS),'cpu_limit':resource.getrlimit(resource.RLIMIT_CPU)}),flush=True)\n"
        "runpy.run_path(sys.argv[1],run_name='__main__')\n"
    )
    argv = [sys.executable, "-I", "-B", "-c", code, str(stage / SOURCE)]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    process = subprocess.Popen(argv, cwd=stage, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True, preexec_fn=limits)
    timeout = False
    try:
        stdout, stderr = process.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        timeout = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate(timeout=2)
    elapsed = time.monotonic() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    (ROOT / "stdout.txt").write_bytes(stdout)
    (ROOT / "stderr.txt").write_bytes(stderr)
    outputs = {name: {"exists": (stage / name).is_file(),
                      "sha256": sha(stage / name) if (stage / name).is_file() else None,
                      "expected_sha256": expected} for name, expected in OUTPUTS.items()}
    after_pins = {name: sha(stage / name) for name in PINS}
    ok = (not timeout and process.returncode == 0 and not stderr and after_pins == PINS
          and all(row["sha256"] == row["expected_sha256"] for row in outputs.values()))
    try:
        flags = json.loads(stdout.splitlines()[0])
    except (ValueError, IndexError):
        flags = None
        ok = False
    if not flags or flags.get("optimize") != 0 or flags.get("isolated") != 1:
        ok = False
    receipt = {
        "schema": "hepta-native-assertion-recheck-receipt-v1", "passed": ok,
        "runner_sha256": sha(Path(__file__)), "argv": argv, "exit_code": process.returncode,
        "timed_out": timeout, "elapsed_wall_seconds": elapsed,
        "cpu_user_seconds": after.ru_utime-before.ru_utime,
        "cpu_system_seconds": after.ru_stime-before.ru_stime,
        "observed_max_rss_kib": after.ru_maxrss, "flags_and_limits": flags,
        "input_pins": PINS, "input_pins_after": after_pins, "outputs": outputs,
        "stdout_bytes": len(stdout), "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
        "stderr_bytes": len(stderr), "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
        "original_inputs_modified": False, "downloads": 0, "CI_workloads_reexecuted": 0,
        "scientific_runs": 0, "retry_count": 0,
    }
    (ROOT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"passed": ok, "wall_seconds": elapsed, "optimize": None if flags is None else flags["optimize"],
                      "outputs_match_archived_bytes": all(r["sha256"] == r["expected_sha256"] for r in outputs.values()),
                      "CI_workloads_reexecuted": 0}))
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())

