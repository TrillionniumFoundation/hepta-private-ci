"""Unexecuted same-PID affinity/exec adapter; ROOT supplies each ordinary H budget."""
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import stat
import sys

BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11")
SOURCE = BASE / "source"
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
SELF = "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-bank-affinity-exec-20261218-v11.py"
CLOSURE = "5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5"
METADATA_INPUT_BUDGET = {"previous_cap_bytes":4194304,"cap_bytes":8388608,"pre_execution_distinct_path_lower_bound":305,"pre_execution_unique_bytes_lower_bound":4265845,"pre_execution_additional_required_bytes_unknown":True,"output_cap_bytes_unchanged":4194304,"output_file_count_bound_unchanged":152}
STAGES = {
    "P": ("prepare_epic16.py", "e7127660ebcacf0269cb15bfc654613e4bfc4dab8bcf4348613bb1373bb036e3",
          ("original-root", "assembly-receipt-sha256", "assembly-status", "assembly-status-sha256",
           "assembly-job-id", "candidate-manifest", "runtime-lock", "output-dir", "source-manifest-sha256")),
    "E": ("encode_epic64.py", "02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79",
          ("media-root", "media-manifest-sha256", "media-result-sha256", "model-dir", "model-api",
           "runtime-lock", "output-dir", "source-manifest-sha256")),
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pairs(items):
    out = {}
    for key, value in items:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def read(path, cap):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical input path")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(len(raw) <= cap and key(before) == key(after), "input changed during read")
    if str(p).startswith("/proc/") or str(p).startswith("/sys/"):
        return raw
    need(len(raw) == before.st_size, "complete source input")
    return raw


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def emit(value, cap):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    need(len(raw) <= cap, "bounded shim log")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def main():
    need(len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", v) for v in sys.argv[1:]),
         "source and binding SHA arguments")
    need(str(Path(__file__)) == SELF and digest(read(SELF, 65536)) == sys.argv[1], "shim source")
    raw = sys.stdin.buffer.read(65537)
    need(len(raw) <= 65536 and digest(raw) == sys.argv[2], "binding SHA and size")
    def reject_constant(_):
        raise ValueError("nonfinite JSON")
    b = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
    need(set(b) == {"schema", "stage", "memory_max_bytes", "arguments", "metadata_input_budget"} and
         b["schema"] == "epic16-normal-affinity-exec-binding-v2" and b["stage"] in STAGES, "binding schema")
    need(type(b["memory_max_bytes"]) is int and 0 < b["memory_max_bytes"] < 2**63, "explicit new memory budget")
    budget = b["metadata_input_budget"]
    need((budget is None) if b["stage"] == "E" else
         (type(budget) is dict and set(budget) == set(METADATA_INPUT_BUDGET) and
          all(type(budget[k]) is type(v) and budget[k] == v for k, v in METADATA_INPUT_BUDGET.items())),
         "explicit approved P metadata input budget; E unchanged")
    name, worker_sha, keys = STAGES[b["stage"]]
    a = b["arguments"]
    need(type(a) is dict and set(a) == set(keys) and
         all(type(v) is str and 0 < len(v) <= 4096 and "\0" not in v for v in a.values()), "exact worker arguments")
    need(a["source-manifest-sha256"] == CLOSURE and
         digest(read(SOURCE/"SOURCE_MANIFEST.json", 65536)) == CLOSURE and
         digest(read(SOURCE/name, 65536)) == worker_sha, "frozen original worker and closure")
    need(platform.system() == "Linux" and platform.python_version() == "3.12.3" and
         sys.executable == PYTHON, "observed V6 interpreter")
    for key in keys:
        if key.endswith("-sha256"):
            need(re.fullmatch("[0-9a-f]{64}", a[key]), "real metadata SHA")
    fixed = {"runtime-lock": str(SOURCE/"runtime_lock.original.json"),
             "output-dir": str(BASE/("media_01" if b["stage"] == "P" else "bank_01"))}
    if b["stage"] == "P":
        fixed.update({"original-root": "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/assembly_epic16_10",
                      "candidate-manifest": str(SOURCE/"EPIC_CANDIDATE16_MANIFEST.json"),
                      "assembly-status": str(SOURCE/"assembly_status.original.json")})
    else:
        fixed.update({"media-root": str(BASE/"media_01"),
                      "model-dir": "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/assembly_model_02/model",
                      "model-api": str(SOURCE/"model_api.original.json")})
    need(all(a[k] == v for k, v in fixed.items()), "fixed independent task input/output roots")
    membership = read("/proc/%d/cgroup" % os.getpid(), 16384).decode("ascii")
    lines = [v[3:] for v in membership.splitlines() if v.startswith("0::")]
    need(len(lines) == 1 and lines[0].startswith("/") and ".." not in Path(lines[0]).parts, "visible unified cgroup")
    group = Path("/sys/fs/cgroup")/lines[0].lstrip("/")
    mem = read(group/"memory.max", 128).decode("ascii").strip()
    cpu = read(group/"cpu.max", 128).decode("ascii").strip()
    q = cpu.split()
    need(mem == str(b["memory_max_bytes"]) and len(q) == 2 and all(v.isdecimal() for v in q)
         and 0 < int(q[0]) <= int(q[1]), "actual leaf memory and at most one CPU quota")
    before = sorted(os.sched_getaffinity(0))
    need(bool(before), "nonempty allowed CPU set")
    os.sched_setaffinity(0, {before[0]})
    after = sorted(os.sched_getaffinity(0))
    need(after == [before[0]], "only narrow actual CPU affinity")
    env = dict(os.environ)
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        env[key] = "1"
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", TOKENIZERS_PARALLELISM="false")
    use = resource.getrusage(resource.RUSAGE_SELF)
    emit({"schema": "epic16-affinity-exec-observation-v1", "event": "exec_intent", "pid": os.getpid(),
          "stage": b["stage"], "shim_sha256": sys.argv[1], "binding_sha256": sys.argv[2],
          "worker_metadata_input_budget": budget,
          "worker_sha256": worker_sha, "source_manifest_sha256": CLOSURE,
          "affinity_before": before, "affinity_after": after, "cgroup_membership": membership,
          "leaf_memory_max": mem, "leaf_cpu_max": cpu, "ancestor_limits_not_recomputed": True,
          "rlimits_unchanged": {str(k): resource.getrlimit(k) for k in (resource.RLIMIT_CPU, resource.RLIMIT_AS, resource.RLIMIT_FSIZE)},
          "shim_elapsed_before_log_seconds": time.monotonic()-START,
          "self_cpu_before_log_seconds": use.ru_utime+use.ru_stime,
          "ordinary_H_outer_seconds_required": 600, "remaining_window_from_shim_start_seconds": 576,
          "same_pid_exec_intended": True, "group_absent_verified": False, "accepted": False}, 4096)
    argv = [PYTHON, "-I", "-B", "-u", str(SOURCE/name)]
    for key in keys:
        argv.extend(["--"+key, a[key]])
    remaining = 576-(time.monotonic()-START)
    need(0 < remaining <= 576, "shim consumed phase duration")
    argv.extend(["--remaining-seconds", repr(remaining)])
    os.execve(PYTHON, argv, env)


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        emit({"schema": "epic16-affinity-exec-observation-v1", "event": "shim_failed", "pid": os.getpid(),
              "elapsed_seconds": time.monotonic()-START, "error_type": type(exc).__name__,
              "error": str(exc)[:1024], "accepted": False, "group_absent_verified": False}, 2048)
        raise SystemExit(1)
