"""Bounded file and lifecycle bookkeeping for one fixed handle-ledger instance."""
from pathlib import Path
import hashlib
import json
import os
import re
import time

FILE_CAP = 8388608
RECORD_CAP = 128


class BindingError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise BindingError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def strict_json(raw):
    require(type(raw) is bytes, "JSON input must be exact bytes")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(BindingError("nonfinite JSON")))


def check_record(row):
    require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "file record fields")
    require(type(row["path"]) is str and Path(row["path"]).is_absolute(), "absolute bound path")
    require(Path(row["path"]).suffix.lower() != ".npz", "NPZ paths forbidden")
    require(type(row["bytes"]) is int and 0 <= row["bytes"] <= FILE_CAP, "bound file size")
    require(type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"]), "SHA shape")


def check_records(records):
    require(type(records) is dict and 1 <= len(records) <= RECORD_CAP, "file-record roster cap")
    for key, row in records.items():
        require(type(key) is str and 1 <= len(key) <= 256, "binding key")
        check_record(row)


def read_bytes(path, cap, result, label):
    require(type(cap) is int and 0 <= cap <= FILE_CAP, "read cap")
    path = Path(path)
    row = {"label": label, "path": str(path), "attempted": True, "completed": False,
           "bytes_returned": 0}
    result.setdefault("file_events", []).append(row)
    result["file_reads_attempted"] = result.get("file_reads_attempted", 0) + 1
    started, cpu = time.monotonic(), time.process_time()
    try:
        require(path.is_absolute() and path.suffix.lower() != ".npz", "unsafe read path")
        require(not path.is_symlink() and path.is_file(), "regular non-symlink file required")
        with path.open("rb") as stream:
            raw = stream.read(cap + 1)
        row["bytes_returned"] = len(raw)
        result["instrumented_file_bytes_returned"] = result.get("instrumented_file_bytes_returned", 0) + len(raw)
        require(len(raw) <= cap, "file byte cap exceeded")
        row["completed"] = True
        result["file_reads_completed"] = result.get("file_reads_completed", 0) + 1
        return raw
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)


def read_record(row, result, label):
    check_record(row)
    raw = read_bytes(row["path"], row["bytes"], result, label)
    require(identity(raw) == {k: row[k] for k in ("bytes", "sha256")}, "file identity mismatch: " + label)
    return raw


def scan(records, result, stage, cache_keys=()):
    check_records(records)
    scan_row = {"label": stage, "attempted": True, "completed": False, "bound_keys": len(records)}
    result.setdefault("binding_scans", []).append(scan_row)
    started, cpu = time.monotonic(), time.process_time()
    found, cached, errors = {}, {}, {}
    wanted_cache = set(cache_keys)
    for key, record in sorted(records.items()):
        try:
            raw = read_record(record, result, stage + ":" + key)
            found[key] = identity(raw)
            if key in wanted_cache:
                cached[key] = raw
        except BaseException as error:
            errors[key] = {"error_type": type(error).__name__, "error": str(error)}
    scan_row.update(completed=True, matches=len(found), errors=len(errors),
                    wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)
    return found, cached, errors


def measure(result, section, label, function):
    row = {"label": label, "attempted": True, "completed": False}
    result.setdefault(section, []).append(row)
    start, cpu = time.monotonic(), time.process_time()
    try:
        answer = function()
        row["completed"] = True
        return answer
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic() - start, cpu_seconds=time.process_time() - cpu)


def parse_document(raw, result, label, category):
    counters = result.setdefault("JSON_parses", {}).setdefault(category, {"attempted": 0, "completed": 0})
    counters["attempted"] += 1
    value = measure(result, "phases", "parse:" + label, lambda: strict_json(raw))
    counters["completed"] += 1
    return value


def call_api(result, family, label, function):
    counters = result.setdefault("api_counts", {}).setdefault(family, {"attempted": 0, "completed": 0})
    counters["attempted"] += 1
    trace = {}
    row = {"family": family, "label": label, "attempted": True, "completed": False, "trace": trace}
    result.setdefault("api_calls", []).append(row)
    start, cpu = time.monotonic(), time.process_time()
    try:
        value = function(trace)
        row["completed"] = True
        counters["completed"] += 1
        return value, row
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic() - start, cpu_seconds=time.process_time() - cpu)


def compare(result, label, method, function):
    row = {"label": label, "method": method, "attempted": True, "completed": False, "equal": False}
    result.setdefault("comparisons", []).append(row)
    start, cpu = time.monotonic(), time.process_time()
    try:
        equal = function()
        require(type(equal) is bool, "comparison must return bool")
        row.update(equal=equal, completed=True)
        require(equal, "exact comparison failed: " + label)
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic() - start, cpu_seconds=time.process_time() - cpu)


def write_artifact(directory, name, raw, result):
    require(type(raw) is bytes and len(raw) <= FILE_CAP, "artifact byte cap")
    require(type(name) is str and Path(name).name == name, "artifact basename")
    row = {"name": name, "attempted": True, "completed": False}
    result.setdefault("artifacts", []).append(row)
    started, cpu = time.monotonic(), time.process_time()
    try:
        fd = os.open(Path(directory) / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            written = stream.write(raw)
            require(written == len(raw), "short artifact write")
            stream.flush()
            os.fsync(stream.fileno())
        row.update(completed=True, **identity(raw))
        return row
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)
