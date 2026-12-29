"""Create a new owner directory, then invoke one same-process workflow."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import time
import traceback

EXPECTED_PAYLOAD_BYTES = 86951
EXPECTED_PAYLOAD_SHA256 = "954293b5aabb0efe9633ef8991483d5f963cd82c18482f094f4a5b018e113b32"
ROOT = Path("/home/qian-qi/ndu-decoder-cache-q338-282018-v1")
PYTHON = "/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python"
START = time.monotonic()
REPORT = {"schema": "ndu.decoder-cache.bootstrap.v1", "complete": False,
          "first_error": None, "cleanup_errors": [], "writes": [], "created": False,
          "workflow_load_attempts": 0, "workflow_main_attempts": 0,
          "workflow_returned": False, "child_processes": 0, "automatic_retries": 0}
WRITE_BYTES = 0


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def fail(phase, error, cleanup=False):
    row = {"phase": phase, "type": type(error).__name__, "message": str(error),
           "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
    if REPORT["first_error"] is None and not cleanup:
        REPORT["first_error"] = row
    else:
        REPORT["cleanup_errors"].append(row)


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate payload key")
            out[key] = value
        return out
    def reject(value):
        raise ValueError("nonfinite payload constant:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def write_new(relative, raw):
    global WRITE_BYTES
    if len(raw) > 1024**2 or WRITE_BYTES + len(raw) > 3 * 1024**2:
        raise ValueError("bootstrap output cap")
    WRITE_BYTES += len(raw)
    row = {"name": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "written_bytes": 0, "complete": False, "closed": False, "first_error": None}
    REPORT["writes"].append(row)
    fd, primary = None, None
    try:
        fd = os.open(ROOT / relative, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["written_bytes"] < len(raw):
            at = row["written_bytes"]
            count = os.write(fd, raw[at:at + 65536])
            if count <= 0:
                raise OSError("short source write")
            row["written_bytes"] += count
        os.fsync(fd)
        st = os.fstat(fd)
        if st.st_nlink != 1 or st.st_size != len(raw):
            raise ValueError("deployed source metadata")
    except BaseException as error:
        primary = error
        row["first_error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as error:
                fail("source_close", error, cleanup=True)
                if primary is None:
                    primary = error
    if primary is not None:
        raise primary
    row["complete"] = True
    return dict(row)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            fail("directory_close", error, cleanup=True)
            if primary is None:
                raise


returncode = None
try:
    raw = sys.stdin.buffer.read(1024**2 + 1)
    if (len(raw) != EXPECTED_PAYLOAD_BYTES or len(raw) > 1024**2
            or hashlib.sha256(raw).hexdigest() != EXPECTED_PAYLOAD_SHA256):
        raise ValueError("complete stdin identity")
    payload = strict_json(raw)
    cfg = payload["configuration"]
    if (payload["schema"] != "ndu.decoder-cache.deployment.v1"
            or cfg["root"] != str(ROOT) or cfg["python"] != PYTHON or sys.executable != PYTHON):
        raise ValueError("fixed deployment profile")
    decoded, seen = [], set()
    for row in payload["files"]:
        name = row["path"]
        p = Path(name)
        if (not name or p.is_absolute() or ".." in p.parts or "\\" in name
                or name in seen or name == "."):
            raise ValueError("deployment path domain")
        seen.add(name)
        value = row["content_utf8"].encode("utf-8")
        if len(value) != row["bytes"] or hashlib.sha256(value).hexdigest() != row["sha256"]:
            raise ValueError("deployment member identity:" + name)
        decoded.append((name, value))
    if seen != set(cfg["source_paths"]) | {"SOURCE_FREEZE.json"}:
        raise ValueError("exact deployment file set")
    parent = ROOT.parent.lstat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid():
        raise ValueError("owned parent directory")
    os.umask(0o077)
    ROOT.mkdir(mode=0o700, parents=False, exist_ok=False)
    REPORT["created"] = True
    write_new("WORKFLOW_INPUT.json", raw)
    directories = set()
    for name, _ in decoded:
        for p in Path(name).parents:
            if str(p) != ".":
                directories.add(str(p))
    for name in sorted(directories, key=lambda s: (len(Path(s).parts), s)):
        (ROOT / name).mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, value in decoded:
        if time.monotonic() - START >= 30:
            raise TimeoutError("deployment absolute 30-second deadline")
        write_new(name, value)
    sync_dir(ROOT)
    sync_dir(ROOT.parent)
    if "workflow_io" in sys.modules:
        raise ValueError("preloaded workflow helper")
    sys.path.insert(0, str(ROOT))
    REPORT["workflow_load_attempts"] = 1
    namespace = runpy.run_path(str(ROOT / "workflow.py"), run_name="__frozen_cache_owner__")
    REPORT["workflow_main_attempts"] = 1
    returncode = namespace["main"](cfg)
    REPORT["workflow_returned"] = True
    REPORT["workflow_returncode"] = returncode
except BaseException as error:
    fail("bootstrap_or_workflow", error)
finally:
    REPORT["complete"] = bool(REPORT["workflow_returned"] and type(returncode) is int and returncode == 0
                              and REPORT["first_error"] is None and not REPORT["cleanup_errors"])
    REPORT["write_bytes_before_final"] = WRITE_BYTES
    REPORT["elapsed_seconds"] = time.monotonic() - START
    final = None
    if REPORT["created"]:
        try:
            final = write_new("BOOTSTRAP_RESULT.json", canonical(REPORT))
            sync_dir(ROOT)
        except BaseException as error:
            REPORT["complete"] = False
            fail("bootstrap_receipt", error)
    print(canonical({"schema": REPORT["schema"], "complete": REPORT["complete"],
        "first_error": REPORT["first_error"], "cleanup_errors": REPORT["cleanup_errors"],
        "workflow_main_attempts": REPORT["workflow_main_attempts"],
        "workflow_returncode": returncode, "bootstrap_result": final}).decode("ascii"),
        end="", flush=True)
sys.exit(0 if REPORT["complete"] else 1)
