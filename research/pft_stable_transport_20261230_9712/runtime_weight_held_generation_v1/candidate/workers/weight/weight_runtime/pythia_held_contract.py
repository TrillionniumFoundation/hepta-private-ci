"""Local held-generation contract; no external promotion or distributed lease."""
import hashlib
import os
from pathlib import Path
import platform
import stat
import sys

from .errors import canonical, digest, loads, need
from .pythia_indexed12_contract import PROFILE_PIN, load_profile, package_snapshot
from .pythia_field_contract import blob_identity, bump, read_exact
from .hia_index_wire import ELF_PIN, ENTRY, ABI

PROFILE = "pythia14m_indexed12_held_v1"
SCHEMA = "hepta.weight.indexed12-held-session.v1"
BUDGET_SCHEMA = "hepta.weight.pythia-indexed12-held-budget.v1"
HELD_PROFILE_PIN = {"bytes":1852,"sha256":"72f2e6f3262505e8eabbb5ab798e265a9cf58c026e40b47051b2b189c4f421ef"}
BODY_PIN = {"bytes": 6272, "sha256": "ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac"}
CLOSURE_PIN = {"bytes": 76439, "sha256": "50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7"}
SIGNATURES = {ENTRY: {"abi": ABI, "max_buffer_bytes": 33312,
    "params": ["readbuf", "readbuf", "u32", "u32"], "returns": ["u32"]}}
LIMITS = {"max_queries": 88, "session_seconds": 600, "bootstrap_seconds": 5,
    "query_seconds": 1, "finish_seconds": 5, "cleanup_seconds": 5,
    "helper_as": 256 << 20, "helper_cpu": 25, "helper_file_bytes": 8 << 20,
    "stdin_bytes": 1 << 20, "stdout_bytes": 2 << 20, "stderr_bytes": 65536,
    "raw_retention_bytes": 16 << 20, "metadata_bytes": 1 << 20,
    "max_operations": 160, "request_bytes": 8192, "pending_bytes": 12288,
    "response_bytes": 49152, "done_bytes": 65536}


def exact(value, low, high, code):
    need(type(value) is int and low <= value <= high, code, "Exact integer outside contract")
    return value


def owned_directory(path):
    path = Path(path)
    st = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and
         stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
         not st.st_mode & 0o022, "HELD_DIRECTORY", "Expected owned canonical directory")
    return path


def source_identity(io):
    value = package_snapshot(io)
    raw = canonical(value)
    return value, blob_identity(raw)


def runtime_identity(io, helper=False):
    """Same admitted model interpreter. Root must separately admit its binary."""
    need(sys.platform == "linux" and platform.machine() == "x86_64" and
         sys.implementation.name == "cpython" and platform.python_version() == "3.13.18" and
         sys.byteorder == "little" and sys.flags.dont_write_bytecode and
         not [k for k in os.environ if k.startswith("HEPTA_HIA_")],
         "HELD_RUNTIME", "Fixed CPU interpreter/selector context differs")
    if helper:
        need(sys.flags.isolated and sys.flags.no_site and
             len(os.sched_getaffinity(0)) == 1,
             "HELD_HELPER_FLAGS", "Helper must be isolated, no-site and single CPU")
    path = Path(sys.executable).resolve(strict=True)
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_uid in (0, os.geteuid()) and
         not before.st_mode & 0o022 and 0 < before.st_size <= 64 << 20,
         "HELD_EXECUTABLE", "Expected fixed regular system or task-owned interpreter")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        initial = os.fstat(fd)
        h, size = hashlib.sha256(), 0
        while True:
            raw = os.read(fd, 65536)
            bump(io, "executable_bytes_read", len(raw))
            if not raw:
                break
            size += len(raw)
            need(size <= 64 << 20, "HELD_EXECUTABLE", "Executable grew")
            h.update(raw)
        final = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(fields(before) == fields(initial) == fields(final) and size == before.st_size,
             "HELD_EXECUTABLE_CHANGED", "Interpreter changed while hashing")
    finally:
        os.close(fd)
    return {"python": platform.python_version(), "machine": platform.machine(),
            "executable": str(path), "identity": {"bytes": size, "sha256": h.hexdigest()}}


def check_source(expected, source_pin, io):
    observed, pin = source_identity(io)
    need(observed == expected and pin == source_pin, "HELD_SOURCE_CHANGED",
         "Worker source changed during the held generation")
    load_profile(io)
    load_held_profile(io)
    return observed


def load_held_profile(io):
    path = Path(__file__).with_name("PYTHIA_INDEXED12_HELD_PROFILE_V1.json").resolve()
    value = loads(read_exact(path, HELD_PROFILE_PIN, io))
    need(value["schema"] == "hepta.weight.indexed12-held-profile.v1" and
         value["profile"] == PROFILE and value["generation"] == "2" and
         value["base_profile"] == PROFILE_PIN and value["limits"] == LIMITS,
         "HELD_PROFILE", "Separate held-generation profile differs")
    return value


def error_record(error, phase):
    return {"phase": phase, "type": type(error).__name__[:128],
            "code": getattr(error, "code", None), "message": str(error)[:4096],
            "message_truncated": len(str(error)) > 4096}
