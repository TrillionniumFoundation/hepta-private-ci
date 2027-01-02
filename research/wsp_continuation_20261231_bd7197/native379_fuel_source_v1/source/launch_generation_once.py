"""Root-owned generation-only launcher; same PID exec, no child or science."""
import os
import sys
import stat
import time
import json
import hashlib
import resource
from pathlib import Path

START = time.monotonic_ns()
START_USAGE = resource.getrusage(resource.RUSAGE_SELF)
ROOT = "/home/qian-qi/HeptaRuntimeTasks/wsp-original379-fuel-bd719729-v1"
KEY = "wsp-bd719729-original379-fuel-generate-v1"
PYTHON = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
PYTHON_BYTES = 8020928
PYTHON_SHA = "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"
NODE = "/usr/bin/node"
NODE_BYTES = 124827920
NODE_SHA = "fde6a4bf8d0562f7751d1a2d6cb9b417c4cfe107bbcb0aa3e9a24e125e348f48"
GENERATOR = ROOT + "/source/generate_core_once.mjs"
GENERATOR_BYTES = 18274
GENERATOR_SHA = "6330abb49a3e738122a211408cbba820cf9ade7c679ba0a40007a81796a32cd1"
TRACE_COUNT = 0
TRACE_BYTES = 0

def require(ok, code):
    if not ok:
        raise ValueError(code)

def allwrite(fd, data):
    offset = 0
    while offset < len(data):
        n = os.write(fd, data[offset:])
        require(n > 0, "WRITE_ZERO")
        offset += n

def trace(event, phase):
    global TRACE_COUNT, TRACE_BYTES
    use = resource.getrusage(resource.RUSAGE_SELF)
    row = {"schema": "hepta.original379.fuel-generation-launch-phase.v1",
           "sequence": TRACE_COUNT, "event": event, "phase": phase,
           "elapsed_ns": time.monotonic_ns() - START,
           "user_cpu_us": int((use.ru_utime - START_USAGE.ru_utime) * 1000000),
           "system_cpu_us": int((use.ru_stime - START_USAGE.ru_stime) * 1000000)}
    data = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(data) <= 1024 and TRACE_COUNT < 24 and TRACE_BYTES + len(data) <= 8192,
            "LAUNCH_TRACE_LIMIT")
    TRACE_COUNT += 1
    TRACE_BYTES += len(data)
    allwrite(1, data)

def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def bound(name, size, digest, label, collect=False):
    trace("begin", label)
    require(isinstance(name, str) and os.path.isabs(name) and os.path.normpath(name) == name
            and os.path.realpath(name) == name, "CANONICAL_INPUT")
    require(type(size) is int and 0 <= size <= 134217728, "INPUT_SIZE_BOUND")
    require(type(digest) is str and len(digest) == 64 and
            all(c in "0123456789abcdef" for c in digest), "INPUT_SHA_FORMAT")
    require(not collect or size <= 65536, "COLLECT_CAP")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first, named = os.fstat(fd), os.lstat(name)
        require(stat.S_ISREG(first.st_mode) and stat.S_ISREG(named.st_mode)
                and first.st_size == size and identity(first) == identity(named), "INPUT_IDENTITY")
        h = hashlib.sha256()
        total = 0
        pieces = []
        while total < size:
            data = os.read(fd, min(65536, size - total))
            require(bool(data), "EARLY_EOF")
            h.update(data)
            total += len(data)
            if collect:
                pieces.append(data)
        require(os.read(fd, 1) == b"", "TRAILING_BYTES")
        last, named_last = os.fstat(fd), os.lstat(name)
        require(stat.S_ISREG(last.st_mode) and stat.S_ISREG(named_last.st_mode)
                and identity(first) == identity(last) == identity(named_last)
                and os.path.realpath(name) == name and total == size
                and h.hexdigest() == digest, "INPUT_STABLE_FULL_HASH")
    finally:
        os.close(fd)
    trace("returned", label)
    return b"".join(pieces) if collect else None

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    trace("begin", "launcher")
    require(len(sys.argv) == 4, "ARGV_ADMISSION_BYTES_SHA")
    name, amount_text, digest = sys.argv[1:]
    require(name == ROOT + "/GENERATION_ADMISSION.json", "EXACT_ADMISSION_PATH")
    require(amount_text.isascii() and amount_text.isdecimal(), "ADMISSION_BYTES_TEXT")
    amount = int(amount_text)
    require(sys.executable == PYTHON, "EXACT_PYTHON_EXECUTABLE")
    require(not os.environ.get("NODE_OPTIONS") and not os.environ.get("NODE_PATH"),
            "NO_NODE_INJECTION_OPTIONS")
    bound(PYTHON, PYTHON_BYTES, PYTHON_SHA, "python_full_hash")
    bound(NODE, NODE_BYTES, NODE_SHA, "node_full_hash_preexec")
    bound(GENERATOR, GENERATOR_BYTES, GENERATOR_SHA, "generator_full_hash")
    admission_raw = bound(name, amount, digest, "admission_full_hash", collect=True)
    admission = json.loads(admission_raw)
    require(admission.get("schema") == "hepta.original379.fuel-generation-admission.v1"
            and type(admission.get("revision")) is int and admission["revision"] == 1
            and admission.get("execution_identity") == KEY and admission.get("source_root") == ROOT
            and admission.get("generation_admitted") is True
            and admission.get("scientific_execution_admitted") is False
            and admission.get("automatic_retry") is False, "ROOT_GENERATION_ONLY_ADMISSION")
    require(admission.get("node") == {"path": NODE, "bytes": NODE_BYTES, "sha256": NODE_SHA,
                                    "version": "v22.23.3"}, "EXACT_NODE_ADMISSION")
    argv = [NODE, "--max-old-space-size=128", GENERATOR, name, amount_text, digest]
    intent = {"schema": "hepta.original379.fuel-generation-launch-intent.v1",
              "execution_identity": KEY, "node_argv": argv,
              "RLIMIT_CPU": [15, 16], "RLIMIT_FSIZE": 2097152,
              "generation_only": True, "scientific_execution_admitted": False,
              "automatic_retry": False, "external_timeout_seconds": 20,
              "preexec_node_hash": {"bytes": NODE_BYTES, "sha256": NODE_SHA, "buffer_bytes": 65536},
              "clock_scope": "Python-prefix timing; Node resets its own monotonic origin",
              "external_terminal_required": True}
    data = (json.dumps(intent, sort_keys=True, indent=2) + "\n").encode()
    require(len(data) <= 8192, "INTENT_CAP")
    trace("begin", "launch_intent_write_fsync")
    fd = os.open(ROOT + "/ROOT_GENERATION_LAUNCH_INTENT.json",
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        allwrite(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    dfd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    trace("returned", "launch_intent_write_fsync")
    trace("exec", "node_same_pid")
    os.execve(NODE, argv, dict(os.environ))

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        data = (json.dumps({"schema": "hepta.original379.fuel-generation-launch-failure.v1",
                           "type": type(exc).__name__, "message": str(exc)[:256],
                           "source_generation_completed": False,
                           "external_terminal_required": True}, sort_keys=True) + "\n").encode()
        try:
            allwrite(2, data[:2048])
        finally:
            raise SystemExit(1)
