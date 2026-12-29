"""Create-only bounded evidence with primary and cleanup errors kept separately."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat


def clean(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"nonfinite": repr(value)}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    raise TypeError("unexpected evidence type: "+type(value).__name__)


def pinned_read(path, byte_limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary, chunks, total = None, [], 0
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > byte_limit:
            raise ValueError("single-link bounded regular source required")
        while True:
            block = os.read(fd, min(65536, byte_limit+1-total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            if total > byte_limit:
                raise ValueError("source read limit")
        after = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
                              s.st_mode, s.st_uid, s.st_gid, s.st_nlink)
        if identity(before) != identity(after) or total != before.st_size:
            raise ValueError("source changed during read")
        raw = b"".join(chunks)
        return raw, {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                     "metadata_decimal": [str(v) for v in identity(after)]}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.cleanup_error = {"type": type(cleanup).__name__, "message": str(cleanup)}


def verify_sources(freeze_path, expected_sha, source_root):
    raw, freeze_observation = pinned_read(freeze_path, 32768)
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("source freeze identity mismatch")
    freeze = json.loads(raw)
    if freeze["schema"] != "ndu.multitarget-initial-source-freeze.v1" or len(freeze["files"]) != 11:
        raise ValueError("frozen source schema or fixed file count mismatch")
    observations, names = [], set()
    for row in freeze["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in names:
            raise ValueError("invalid or duplicate frozen source path")
        names.add(str(relative))
        content, observation = pinned_read(source_root / relative, 65536)
        if len(content) != row["bytes"] or observation["sha256"] != row["sha256"]:
            raise ValueError("frozen source bytes mismatch: "+str(relative))
        observations.append(observation)
    return {"freeze": freeze_observation, "files": observations}


class Evidence:
    def __init__(self, output, plan):
        self.root = Path(output)
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.plan = plan
        self.bytes_requested = 0
        self.bytes_written = 0
        self.files = []
        self.state = {"schema": "ndu.multitarget-initial-qualification.v1", "complete": False,
                      "passed": False, "first_error": None, "cleanup_errors": [],
                      "cases": [], "current_case": None, "execution_kind": "bounded F64 qualification",
                      "neural_forward_backward": 0, "physical_generation": 0,
                      "formal_interval_certificate": False}

    def error(self, error, phase, cleanup=False):
        record = {"phase": phase, "type": type(error).__name__, "message": str(error),
                  "diagnostics": None}
        if cleanup:
            self.state["cleanup_errors"].append(record)
        elif self.state["first_error"] is None:
            self.state["first_error"] = record
        else:
            self.state.setdefault("later_errors", []).append(record)
        try:
            record["diagnostics"] = clean(getattr(error, "diagnostics", None))
        except BaseException as secondary:
            self.state["cleanup_errors"].append({"phase": phase+":diagnostics",
                "type": type(secondary).__name__, "message": str(secondary), "diagnostics": None})
        try:
            extra = getattr(error, "cleanup_error", None)
            if extra is not None:
                self.state["cleanup_errors"].append({"phase": phase, **clean(extra)})
        except BaseException as secondary:
            self.state["cleanup_errors"].append({"phase": phase+":cleanup_metadata",
                "type": type(secondary).__name__, "message": str(secondary), "diagnostics": None})

    def check(self, case, name, passed, observed=None):
        row = {"name": name, "pass": bool(passed), "observed": clean(observed)}
        case["checks"].append(row)
        if not passed:
            self.error(AssertionError(case["name"]+":"+name), "comparison")

    def write(self, name, value, final=False):
        if re.fullmatch(r"[A-Za-z0-9_.-]+\.json", name) is None:
            raise ValueError("output filename outside fixed JSON namespace")
        raw = (json.dumps(clean(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                          allow_nan=False)+"\n").encode("utf-8")
        reserve = 0 if final else 1024*1024
        intent = {"filename": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "requested_bytes": len(raw), "actual_written_bytes": 0, "complete": False,
                  "open_succeeded": False, "fsync_succeeded": False, "close_succeeded": False}
        self.files.append(intent)
        self.bytes_requested += len(raw)
        if (len(raw) > self.plan["file_bytes"]
                or self.bytes_written+len(raw)+reserve > self.plan["total_output_bytes"]):
            raise RuntimeError("bounded evidence byte cap")
        fd, primary = None, None
        try:
            fd = os.open(self.root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            intent["open_succeeded"] = True
            view = memoryview(raw)
            while intent["actual_written_bytes"] < len(raw):
                count = os.write(fd, view[intent["actual_written_bytes"]:])
                if count <= 0:
                    raise OSError("nonpositive evidence short write")
                intent["actual_written_bytes"] += count
                self.bytes_written += count
            os.fsync(fd)
            intent["fsync_succeeded"] = True
        except BaseException as error:
            primary = error
            raise
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    intent["close_succeeded"] = True
                except BaseException as cleanup:
                    intent["cleanup_error"] = {"type": type(cleanup).__name__, "message": str(cleanup)}
                    if primary is None:
                        raise
                    self.error(cleanup, "close:"+name, cleanup=True)
        intent["complete"] = True
        return dict(intent)
