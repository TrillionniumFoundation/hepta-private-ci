"""Finite create-only ordinary evidence; no numeric or owner actions."""
import hashlib
import json
import os
from pathlib import Path
import struct
import traceback
import types

MAX_FILE = 32 << 20


def output_directory(name):
    root = os.environ.get("GAMMA_HISTORY_ORDINARY_OUT")
    if not root or os.path.realpath(root) != root or not os.path.isdir(root):
        raise RuntimeError("Runtime must bind an existing canonical ordinary output directory")
    path = Path(root) / name
    path.mkdir(mode=0o700)
    return path


def write_new(path, raw):
    if type(raw) is not bytes or len(raw) > MAX_FILE:
        raise ValueError("ordinary evidence byte bound")
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        cursor = 0
        while cursor < len(raw):
            written = os.write(fd, raw[cursor:cursor + 65536])
            if written <= 0:
                raise OSError("short create-only evidence write")
            cursor += written
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as close_error:
                if primary is None:
                    raise
                try:
                    primary.add_note("secondary evidence close: " + type(close_error).__name__)
                except BaseException:
                    pass
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(raw) > MAX_FILE:
        raise ValueError("ordinary JSON capacity")
    return raw


def trace_bytes(trace):
    from gamma_phase_model_v1.model import Model, State
    from categorical256_ndu_interval_v1.interval_fixed import Interval
    from gamma_history_control_v1.profile import HistoryControlResult
    from gamma_history_control_v1.words import state_record
    seen, kept, count = {}, [], [0]
    def project(value, path, depth=0):
        count[0] += 1
        if count[0] > 100000 or depth > 32:
            raise ValueError("finite typed trace structure")
        if value is None or type(value) is bool or type(value) is int:
            if type(value) is int and value.bit_length() > 4096:
                raise ValueError("trace integer capacity")
            return value
        if type(value) is str:
            if len(value) > 8388608:
                raise ValueError("trace string capacity")
            return value
        if type(value) is float:
            return {"original_f64_le": struct.pack("<d", value).hex()}
        if id(value) in seen:
            return {"alias_of": seen[id(value)]}
        seen[id(value)] = path
        kept.append(value)
        if type(value) is bytes:
            return {"original_bytes_hex": value.hex(), "sha256": hashlib.sha256(value).hexdigest()}
        if type(value) is dict:
            if len(value) > 1024 or any(type(k) not in (str, int) for k in value):
                raise ValueError("finite trace dictionary")
            return {str(k): project(v, path + "/" + str(k), depth + 1) for k, v in value.items()}
        if type(value) in (tuple, list):
            if len(value) > 4096:
                raise ValueError("finite trace sequence")
            return [project(v, path + "/" + str(i), depth + 1) for i, v in enumerate(value)]
        if type(value) is State:
            return state_record(value, "local-return", (), None)
        if type(value) is Model:
            return {"type": "original_Model", "model_id": value.model_id,
                    "cap": value.cap, "sensors": value.sensors,
                    "emission_f64_le": value.emission.astype("<f8", copy=False).tobytes().hex()}
        if type(value) is Interval:
            return {"type": "original_P256_Interval", "lo": value.lo, "hi": value.hi}
        if type(value) is HistoryControlResult:
            return {"type": "HistoryControlResult", "problem_id": value.problem_id,
                    "document": project(value.document, path + "/document", depth + 1),
                    "selected": value.selected, "root_bounds": value.root_bounds,
                    "root_gap_units": value.root_gap_units,
                    "retained_state_count": value.retained_state_count,
                    "action_count": value.action_count}
        if isinstance(value, BaseException):
            message = str(value)
            return {"type": type(value).__name__, "message": message[:4096],
                    "message_truncated": len(message) > 4096}
        if type(value) is types.TracebackType:
            text = "".join(traceback.format_tb(value))
            if len(text) > 262144:
                raise ValueError("complete traceback exceeds retention capacity")
            return {"traceback_text": text}
        raise TypeError("unsupported required trace type: " + type(value).__name__)
    return encode(project(trace, "trace"))


def failure_trace(path, trace, primary):
    try:
        write_new(path, trace_bytes({"original_trace": trace, "ordinary_primary": primary,
                                    "ordinary_traceback": primary.__traceback__}))
    except BaseException as secondary:
        try:
            primary.add_note("retention failure: " + type(secondary).__name__ + ": " + str(secondary)[:512])
        except BaseException:
            pass
