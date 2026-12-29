"""One bounded ROOT-LAUNCHED six-case rational qualification; never a model run."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import zipfile
from fractions import Fraction

KEY = "ndu-hard-terminal-boundary-six-29c21622-v1"
MAX_BYTES = 1 << 20
MAX_FILES = 48
WORK_SECONDS = 20.0
CLOSE_SECONDS = 5.0
TOTAL_SECONDS = 25.0


def project(v):
    if type(v) is Fraction:
        return {"fraction": [v.numerator, v.denominator]}
    if type(v) is tuple:
        return {"tuple": [project(x) for x in v]}
    if type(v) is list:
        return [project(x) for x in v]
    if type(v) is dict:
        if any(type(k) is not str for k in v):
            raise TypeError("Text keys only")
        return {k: project(x) for k, x in v.items()}
    if type(v) is float:
        if not math.isfinite(v):
            raise ValueError("Finite measurement word")
        return {"f64_hex": v.hex()}
    if v is None or type(v) in (str, int, bool):
        return v
    raise TypeError("No implicit scientific-value projection")


def encoded(v):
    return (json.dumps(project(v), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def sync_dir(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class WorkExpired(RuntimeError):
    pass


class Deadline:
    def __init__(self):
        self.started = time.monotonic()
        self.final = self.started + TOTAL_SECONDS
        self.closing = None
        signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, WORK_SECONDS)

    def close(self):
        if self.closing is None:
            self.closing = min(self.final, time.monotonic() + CLOSE_SECONDS)
        self.guard()

    def guard(self):
        deadline = self.final if self.closing is None else self.closing
        left = deadline - time.monotonic()
        if left <= 0:
            os._exit(124)
        # Every later stage uses the SAME absolute closing deadline.
        signal.setitimer(signal.ITIMER_REAL, left)

    def alarm(self, signum, frame):
        if self.closing is not None:
            os._exit(124)
        # Arm an uncatchable hard close BEFORE unwinding any failed work.
        self.close()
        raise WorkExpired("Fixed mathematical wall expired; work permanently closed")


class Sink:
    def __init__(self, output):
        if output.exists() or output.is_symlink():
            raise FileExistsError("One create-only output namespace")
        if not output.parent.is_dir() or shutil.disk_usage(output.parent).free < 32 << 20:
            raise ValueError("Declared parent and at least 32 MiB free")
        output.mkdir(mode=0o700)
        sync_dir(output.parent); sync_dir(output)
        self.root = output
        self.bytes = 0
        self.pins = {}

    def raw(self, name, raw):
        if (type(raw) is not bytes or len(raw) > 131072 or "/" in name or "\\" in name
                or len(name) > 96 or name in self.pins or len(self.pins) >= MAX_FILES
                or self.bytes + len(raw) > MAX_BYTES):
            raise ValueError("Predeclared complete prefix byte/file/name bound")
        fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "wb", closefd=False) as f:
                f.write(raw); f.flush(); os.fsync(f.fileno())
        finally:
            os.close(fd)
        sync_dir(self.root)
        pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.pins[name] = pin; self.bytes += len(raw)
        return pin

    def write(self, name, value):
        return self.raw(name, encoded(value))


def source_read(root, expected):
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if len(raw) > 131072 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Exact independently bound source manifest")
    manifest = json.loads(raw)
    pins = {}
    for item in manifest["files"]:
        rel = item["path"]
        if type(rel) is not str or Path(rel).is_absolute() or any(x in ("", ".", "..") for x in Path(rel).parts):
            raise ValueError("Safe complete source paths")
        current = root
        for part in Path(rel).parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("No source symlink inside the admitted root")
        st = current.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 2 << 20:
            raise ValueError("Regular single-link bounded source member")
        body = current.read_bytes()
        pin = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        if pin != {"bytes": item["bytes"], "sha256": item["sha256"]}:
            raise ValueError("Whole source identity changed: " + rel)
        pins[rel] = pin
    return {"manifest_sha256": expected, "members": pins, "manifest_bytes": len(raw)}


def main():
    if len(sys.argv) != 4 or os.name != "posix":
        raise ValueError("SOURCE_ROOT CREATE_ONLY_OUTPUT EXPECTED_MANIFEST_SHA256; POSIX only")
    root, output = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    expected = sys.argv[3]
    if Path(__file__).resolve() != root / "source" / "run_qualification.py" or not output.is_absolute():
        raise ValueError("The running entry belongs to the admitted root; absolute new output required")
    if len(expected) != 64 or any(x not in "0123456789abcdef" for x in expected):
        raise ValueError("Exact source pin")
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 22))
    deadline = Deadline()
    sink = None; before = None; completed = []; primary = None; errors = []
    check_count = 0; requests = 0; returns = 0
    try:
        sink = Sink(output)
        sink.write("REQUEST.original.json", {"key": KEY, "source_sha256": expected,
            "groups": 6, "checks": 28, "model_calls": 0, "native_calls": 0,
            "exp_log_root_calls": 0, "automatic_retry": False})
        before = source_read(root, expected)
        sink.write("SOURCE_BEFORE.json", before)
        for name in ("run_qualification.py", "law_qualification.py", "law_algebra.py"):
            sink.raw("SOURCE_" + name, (root / "source" / name).read_bytes())
        # Explicit -I bootstrap: only the already whole-hash-admitted source dir.
        sys.path.insert(0, str(root / "source"))
        from law_qualification import CASES, evaluate, checks
        for request in CASES:
            ident = request["id"]
            sink.write(ident + ".REQUEST.json", request); requests += 1
            returned = evaluate(request)
            sink.write(ident + ".RETURN.json", returned); returns += 1
            checked = checks(request, returned)
            sink.write(ident + ".CHECKS.json", checked)
            if not checked or any(v is not True for v in checked.values()):
                raise AssertionError("Fixed group failed after full return retention: " + ident)
            check_count += len(checked); completed.append(ident)
        if (requests, returns, check_count) != (6, 6, 28):
            raise AssertionError("Exact unchanged named matrix")
    except BaseException as exc:
        primary = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        deadline.close()
    if sink is None:
        os._exit(1)
    if primary is not None:
        deadline.guard(); sink.write("PRIMARY_ERROR.json", primary); deadline.guard()
    try:
        deadline.guard()
        after = source_read(root, expected)
        sink.write("SOURCE_AFTER.json", after)
        if before != after:
            raise ValueError("Source must remain unchanged")
        deadline.guard()
    except BaseException as exc:
        errors.append({"phase": "source_after", "type": type(exc).__name__, "message": str(exc)})
    deadline.guard()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    sink.write("PROCESS.json", {"wall_seconds": time.monotonic() - deadline.started,
        "cpu_user": usage.ru_utime, "cpu_system": usage.ru_stime, "maxrss": usage.ru_maxrss,
        "absolute_closing_offset": deadline.closing - deadline.started,
        "SIGXCPU_default_may_end_without_archive": True})
    passed = primary is None and not errors and (requests, returns, check_count) == (6, 6, 28)
    sink.write("RESULT.json", {"passed": passed, "groups": tuple(completed),
        "requests": requests, "returns": returns, "checks": check_count,
        "primary_error": primary, "preservation_errors": errors,
        "scope": "six fixed rational boundary cases, no real generator or exp/log qualification"})
    deadline.guard()
    inventory = dict(sink.pins)
    sink.write("INDEX.json", inventory)
    archive = sink.root / "ORIGINALS.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as z:
        for name in sorted(sink.pins):
            deadline.guard()
            body = (sink.root / name).read_bytes()
            if hashlib.sha256(body).hexdigest() != sink.pins[name]["sha256"]:
                raise ValueError("Complete retained bytes changed")
            z.writestr(name, body)
    deadline.guard()
    with archive.open("rb") as f:
        os.fsync(f.fileno())
    sync_dir(sink.root)
    archive_bytes = archive.read_bytes()
    if len(archive_bytes) > MAX_BYTES + 32768:
        raise ValueError("Stored ZIP hard ceiling")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or set(z.namelist()) != set(sink.pins):
            raise ValueError("Complete archive EOF/CRC/member readback")
        for name, pin in sink.pins.items():
            deadline.guard()
            body = z.read(name)
            if len(body) != pin["bytes"] or hashlib.sha256(body).hexdigest() != pin["sha256"]:
                raise ValueError("Complete archive byte readback")
    deadline.guard()
    receipt = {"key": KEY, "passed": passed, "source_sha256": expected,
        "archive": {"path": "ORIGINALS.zip", "bytes": len(archive_bytes),
                    "sha256": hashlib.sha256(archive_bytes).hexdigest()},
        "elapsed_seconds": time.monotonic() - deadline.started,
        "absolute_closing_offset": deadline.closing - deadline.started,
        "receipt_is_external_to_archive_to_avoid_SHA_cycle": True}
    sink.write("RECEIPT.json", receipt)
    deadline.guard()
    print(json.dumps({"passed": passed, "requests": requests, "returns": returns,
                      "checks": check_count}, separators=(",", ":")), flush=True)
    deadline.guard()
    os._exit(0 if passed else 1)


if __name__ == "__main__":
    main()
