"""Generic frozen private-input launcher; no embedded research source."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

EXPECTED_BYTES = 246577
EXPECTED_SHA256 = '74f90cbad580ee9c566503908171e1ffff34cc25580894a27033eab9cc9c2108'
EXPECTED_NAMES = ['INPUT_ARCHIVE_INDEX.expected.json', 'PROTOCOL.json', 'R350_RESULT_INDEX.expected.json', 'SOURCE_FREEZE.json', 'source/archive.py', 'source/archive_validation.py', 'source/budget.py', 'source/comparisons.py', 'source/driver.py', 'source/enclosure/__init__.py', 'source/enclosure/arithmetic.py', 'source/enclosure/interval_model.py', 'source/enclosure/model.py', 'source/enclosure/transcendental.py', 'source/evidence.py', 'source/initial_input.py', 'source/initial_network.py', 'source/initial_saved.py', 'source/inputs.py', 'source/menu.py', 'source/owner.py', 'source/prior_results.py', 'source/protocol.py', 'source/radial_binding.py', 'source/radial_exact.py', 'source/radial_input.py', 'source/radial_network.py', 'source/radial_saved.py']
INPUT_BASENAME = 'r353-source.json'
WORK_BASENAME = 'r353_initial_baseline_282018_v1'
ARTIFACT_BASENAME = 'R353_EVIDENCE.tar.gz'
STARTED = time.monotonic()
PRIMARY = None
PRIMARY_RECORD = None
LATE = []
ERROR_RECORDING_INCOMPLETE = False
DEPLOYED = []
OWNER_INVOKED = False


def record(error, where):
    global PRIMARY, PRIMARY_RECORD, ERROR_RECORDING_INCOMPLETE
    first = PRIMARY is None
    if first:
        PRIMARY = error
    try:
        row = {"where": where, "type": type(error).__name__, "message": str(error),
               "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
        if first:
            PRIMARY_RECORD = row
        elif error is not PRIMARY:
            LATE.append(row)
    except BaseException as recording_error:
        ERROR_RECORDING_INCOMPLETE = True
        try:
            row = {"where": where, "type": type(error).__name__,
                   "message": "exception rendering/storage failed",
                   "recording_error_type": type(recording_error).__name__}
            if first:
                PRIMARY_RECORD = row
            else:
                LATE.append(row)
        except BaseException:
            pass


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def metadata(value):
    return {key: str(getattr(value, "st_" + key)) for key in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}


def unique(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate JSON key")
        output[key] = value
    return output


def read(path, limit):
    fd, primary, data = None, None, None
    before = after = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
            raise ValueError("input type or byte limit")
        chunks, remaining = [], before.st_size
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                raise EOFError("input short read")
            chunks.append(block)
            remaining -= len(block)
        data = b"".join(chunks)
        after = os.fstat(fd)
        if metadata(before) != metadata(after):
            raise ValueError("input changed during read")
    except BaseException as error:
        record(error, "read:" + str(path))
        primary = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                record(error, "close-read:" + str(path))
                if primary is None:
                    primary = error, error.__traceback__
    if primary is not None:
        error, tb = primary
        raise error.with_traceback(tb)
    return data, {"before": metadata(before), "after": metadata(after)}


def write(path, data):
    if len(data) >= 4 * 1024 * 1024:
        raise ValueError("private profile single-file cap")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(data):
            count = os.write(fd, data[offset:])
            if not 0 < count <= len(data) - offset:
                raise OSError("bootstrap write stalled")
            offset += count
        os.fchmod(fd, 0o400)
        os.fsync(fd)
    except BaseException as error:
        record(error, "write:" + str(path))
        primary = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                record(error, "close-write:" + str(path))
                if primary is None:
                    primary = error, error.__traceback__
    if primary is not None:
        error, tb = primary
        raise error.with_traceback(tb)
    result, identity = read(path, 4 * 1024 * 1024 - 1)
    if result != data:
        raise ValueError("bootstrap full readback")
    return {"name": str(path), **pin(result), "metadata": identity, "complete": True}


def cap(kind, requested):
    before = resource.getrlimit(kind)
    after = tuple(min(old, new) if old != resource.RLIM_INFINITY else new
                  for old, new in zip(before, requested))
    after = min(after[0], after[1]), after[1]
    resource.setrlimit(kind, after)
    return {"before": list(before), "after": list(resource.getrlimit(kind))}


def alarm(_signum, _frame):
    raise TimeoutError("launcher wall deadline")


def main():
    global OWNER_INVOKED
    if sys.implementation.name != "cpython" or sys.version_info < (3, 10):
        raise ValueError("CPython 3.10+ required")
    if sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
        raise ValueError("binary64 runtime required")
    sys.dont_write_bytecode = True
    limits = {"address_space": cap(resource.RLIMIT_AS, (1 << 30, 1 << 30)),
              "file_size": cap(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
              "cpu": cap(resource.RLIMIT_CPU, (550, 560))}
    signal.signal(signal.SIGALRM, alarm)
    remaining_alarm = STARTED + 590 - time.monotonic()
    if remaining_alarm <= 0:
        raise TimeoutError("bootstrap alarm deadline")
    signal.setitimer(signal.ITIMER_REAL, remaining_alarm)
    raw_root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
    if not raw_root:
        raise ValueError("canonical private-input root is absent")
    private_root = Path(raw_root)
    if not private_root.is_absolute() or private_root.resolve(strict=True) != private_root:
        raise ValueError("canonical absolute private-input root required")
    input_path = private_root / INPUT_BASENAME
    raw, input_identity = read(input_path, 4 * 1024 * 1024 - 1)
    if pin(raw) != {"bytes": EXPECTED_BYTES, "sha256": EXPECTED_SHA256}:
        raise ValueError("frozen private source input mismatch")
    package = json.loads(raw, object_pairs_hook=unique)
    if (set(package) != {"schema", "status_at_freeze", "entry_module", "files"} or
            package["schema"] != "hepta.initial-baseline.private-source.r353.v1" or
            package["entry_module"] != "owner" or
            package["status_at_freeze"] != "SOURCE_ONLY_UNEXECUTED"):
        raise ValueError("private source package schema")
    rows = package["files"]
    if [row["name"] for row in rows] != EXPECTED_NAMES or len(set(EXPECTED_NAMES)) != len(rows):
        raise ValueError("exact private source inventory")
    work_root = Path.cwd() / WORK_BASENAME
    work_root.mkdir(mode=0o700, exist_ok=False)
    managed = []
    total = 0
    for row in rows:
        if set(row) != {"name", "bytes", "sha256", "content"}:
            raise ValueError("source record schema")
        name = row["name"]
        if (name.startswith("/") or "\\" in name or
                any(p in ("", ".", "..") for p in name.split("/"))):
            raise ValueError("source relative path")
        data = row["content"].encode("utf-8")
        total += len(data)
        if total > 1536 * 1024 or len(data) > 2 * 1024 * 1024:
            raise ValueError("bounded source deployment")
        if pin(data) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("per-source hash mismatch")
        actual = write(work_root / name, data)
        actual["name"] = name
        managed.append(actual)
        DEPLOYED.append(actual)
    original = write(work_root / "PRIVATE_SOURCE_INPUT.original.json", raw)
    original["name"] = "PRIVATE_SOURCE_INPUT.original.json"
    managed.append(original)
    launcher, launcher_identity = read(Path(__file__).resolve(strict=True), 1 << 20)
    saved = write(work_root / "LAUNCHER.original.py", launcher)
    saved["name"] = "LAUNCHER.original.py"
    managed.append(saved)
    bootstrap = {"schema": "hepta.r353.bootstrap.v1", "complete": True,
                 "private_input": {"path": str(input_path), "pin": pin(raw), "metadata": input_identity},
                 "source_manifest": [row for row in managed if row["name"].startswith("source/")],
                 "managed_files": list(managed), "launcher_identity": launcher_identity,
                 "persisted_managed_list_excludes_bootstrap_itself": True,
                 "runtime": {"version": sys.version, "executable": sys.executable,
                             "implementation": sys.implementation.name,
                             "float_mantissa": sys.float_info.mant_dig,
                             "math_origin": getattr(math, "__file__", "built-in"),
                             "flags": str(sys.flags), "limits": limits,
                             "full_transitive_file_closure": False},
                 "no_private_input_mutation": True}
    boot = write(work_root / "BOOTSTRAP.json", canonical(bootstrap))
    boot["name"] = "BOOTSTRAP.json"
    bootstrap["managed_files"].append(boot)
    names = {Path(row["name"]).stem for row in rows if row["name"].startswith("source/")}
    names.discard("__init__")
    names.add("enclosure")
    if any(name in sys.modules for name in names):
        raise ValueError("private module name already imported")
    sys.path.insert(0, str(work_root / "source"))
    import owner
    OWNER_INVOKED = True
    return owner.run(work_root, bootstrap, STARTED, Path.cwd() / ARTIFACT_BASENAME,
                     first_error_callback=record)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        record(error, "launcher")
        try:
            sys.stdout.buffer.write(canonical({
                "complete": False, "owner_invoked": OWNER_INVOKED,
                "first_error": PRIMARY_RECORD, "late_errors": LATE,
                "error_recording_incomplete": ERROR_RECORDING_INCOMPLETE,
                "deployed_prefix": DEPLOYED, "elapsed_seconds": time.monotonic() - STARTED,
                "filesystem_failure_does_not_guarantee_a_persistent_receipt": True}))
            sys.stdout.buffer.flush()
        except BaseException as later:
            record(later, "launcher-summary-publication")
            if PRIMARY is not None:
                raise PRIMARY.with_traceback(PRIMARY.__traceback__)
            raise
        code = 1
    raise SystemExit(code)
