"""Create-only bounded originals and first-error retention, adapted from audited Dyadic."""
import hashlib
import json
import os
import stat
from pathlib import Path
from .q_contract import ALLOWED_NAMES, FILE_LIMIT, MAX_FILES, TOTAL_LIMIT, record_limit


def require(condition, code):
    if condition is not True:
        raise ValueError(code)


def encoded(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    require(len(raw) <= FILE_LIMIT, "CONTROL_RECORD_BYTES")
    return raw


def diagnostic(exc):
    """Never invoke an arbitrary exception's str/repr or format its argument values."""
    row = {"module": type(exc).__module__[:80], "type": type(exc).__name__[:80],
           "message_policy": "untrusted_message_not_evaluated", "frames": [],
           "traceback_truncated": False}
    try:
        args = BaseException.args.__get__(exc)
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
            row["literal_string_argument"] = args[0][:128]
            row["literal_argument_truncated"] = len(args[0]) > 128
    except BaseException:
        row["literal_argument_unavailable"] = True
    try:
        tb = exc.__traceback__
        while tb is not None and len(row["frames"]) < 16:
            code = tb.tb_frame.f_code
            row["frames"].append({"file": code.co_filename[-80:],
                                  "function": code.co_name[:40], "line": tb.tb_lineno})
            tb = tb.tb_next
        row["traceback_truncated"] = tb is not None
    except BaseException:
        row["traceback_capture_incomplete"] = True
    return row


class Failure:
    def __init__(self):
        self.error = None
        self.traceback = None
        self.phase = None
        self.secondary = []
        self.secondary_dropped = 0

    def remember(self, exc, phase):
        if self.error is None:
            self.error, self.traceback, self.phase = exc, exc.__traceback__, phase
        else:
            try:
                if len(self.secondary) < 8:
                    self.secondary.append({"phase": phase[:128], "error": diagnostic(exc)})
                else:
                    self.secondary_dropped += 1
            except BaseException:
                pass

    def attempt(self, phase, action):
        try:
            return action()
        except BaseException as exc:
            self.remember(exc, phase)
            return None

    def reraise(self):
        if self.error is not None:
            raise self.error.with_traceback(self.traceback)

    def report(self):
        return {"primary_phase": self.phase,
                "primary": None if self.error is None else diagnostic(self.error),
                "secondary": list(self.secondary), "secondary_dropped": self.secondary_dropped}


def binary_io(path, mode, data=None):
    failure, stream, result = Failure(), None, None
    try:
        stream = path.open(mode)
        if data is None:
            result = stream.read(FILE_LIMIT + 1)
        else:
            require(stream.write(data) == len(data), "SHORT_WRITE")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException as exc:
        failure.remember(exc, "file_io")
    if stream is not None:
        failure.attempt("file_close", stream.close)
    failure.reraise()
    return result


def read_bytes(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= FILE_LIMIT, "BOUNDED_REGULAR_READ")
    data = binary_io(path, "rb")
    require(len(data) == info.st_size and len(data) <= FILE_LIMIT, "READ_SIZE_CHANGED")
    return data


def json_read(path):
    return json.loads(read_bytes(path))


def pin_bytes(data):
    require(type(data) is bytes and len(data) <= FILE_LIMIT, "BYTES_PIN_DOMAIN")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def identity(path):
    return pin_bytes(read_bytes(path))


class Writer:
    def __init__(self, root, checkpoint):
        self.root, self.checkpoint = root, checkpoint
        self.count, self.total = 0, 0
        root.mkdir(mode=0o700, parents=False, exist_ok=False)

    def write(self, name, value, emergency=False):
        return self.raw(name, encoded(value), emergency)

    def raw(self, name, data, emergency=False):
        if not emergency:
            self.checkpoint()
        require(type(data) is bytes and len(data) <= record_limit(name), "ARTIFACT_RECORD_CAP")
        require(self.total + len(data) <= TOTAL_LIMIT, "ARTIFACT_TOTAL_CAP")
        require(self.count + 1 <= MAX_FILES, "ARTIFACT_COUNT_CAP")
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.total += len(data)
        self.count += 1
        binary_io(path, "xb", data)
        require(read_bytes(path) == data, "ARTIFACT_EXACT_READBACK")
        if not emergency:
            self.checkpoint()
        return {"path": name, **pin_bytes(data)}

    def inventory(self, emergency=False):
        rows, count = [], 0
        for path in sorted(self.root.rglob("*")):
            count += 1
            require(count <= MAX_FILES + 40, "ARTIFACT_TREE_BOUND")
            if not emergency:
                self.checkpoint()
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            name = path.relative_to(self.root).as_posix()
            require(name in ALLOWED_NAMES and stat.S_ISREG(mode), "ARTIFACT_EXACT_NAME_TYPE")
            pin = identity(path)
            require(pin["bytes"] <= record_limit(name), "ARTIFACT_FILE_CAP")
            rows.append({"path": name, **pin})
        require(len(rows) <= MAX_FILES and sum(r["bytes"] for r in rows) <= TOTAL_LIMIT,
                "ARTIFACT_INCLUSIVE_CAP")
        return rows

    def manifest(self, status, emergency=False):
        name = "FAILURE_MANIFEST.json" if emergency else "SCIENCE_MANIFEST.json"
        rows = self.inventory(emergency)
        require(all(r["path"] != name for r in rows), "MANIFEST_CREATE_ONLY")
        base = sum(r["bytes"] for r in rows)
        value = {"schema": "hepta.f64-residual-qualification.manifest.v1",
                 "status_before_final_flush": status,
                 "members": rows, "self_bytes": 0, "inclusive_bytes": base,
                 "inclusive_files": len(rows) + 1, "self_sha256": None,
                 "self_digest_authority": "external collector after ECHILD",
                 "final_acceptance_requires_exit_zero": True}
        for _ in range(16):
            size = len(encoded(value))
            if size == value["self_bytes"]:
                break
            value["self_bytes"], value["inclusive_bytes"] = size, base + size
        require(len(encoded(value)) == value["self_bytes"], "MANIFEST_SIZE_FIXED_POINT")
        pin = self.write(name, value, emergency)
        require(sum(r["bytes"] for r in self.inventory(emergency)) == value["inclusive_bytes"],
                "MANIFEST_FINAL_INCLUSIVE_BYTES")
        return pin
