"""Append-only controller receipts and exact-byte PTY frame collection."""
import json
import os
import re
import time
from pathlib import Path

from math_core import MAX_LINE, decode, digest


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def load(path):
    return json.loads(Path(path).read_bytes())


def once(path, value):
    path = Path(path)
    raw = value if isinstance(value, bytes) else canonical(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("IMMUTABLE_RECORD_CONFLICT:" + path.name)
        return
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def replace(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".new")
    with temporary.open("xb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def public_receipt(value):
    """Keep protocol evidence, omit deployment routes/home archive paths."""
    if isinstance(value, list):
        return [public_receipt(v) for v in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, child in value.items():
        if key in ("archive_path", "ssh_target", "command", "cwd"):
            continue
        if key == "boot":
            result["boot_sha256"] = digest((child.rstrip("\n") + "\n").encode())
        else:
            result[key] = public_receipt(child)
    return result


def context(model, owner):
    return {"owner": owner, "model_id": model["model_id"], "session": model["session"]}


def record(out, model, owner, phase, operation, receipt):
    if owner not in (0, 1, "central") or phase not in ("start", "read", "write", "close", "stage"):
        raise ValueError("RECEIPT_SCOPE")
    if not operation or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in operation):
        raise ValueError("OPERATION_NAME")
    for key in ("started_unix_ms", "finished_unix_ms", "elapsed_ms"):
        if not isinstance(receipt.get(key), (int, float)) or receipt[key] < 0:
            raise ValueError("MISSING_TOOL_CLOCK")
    if receipt["finished_unix_ms"] < receipt["started_unix_ms"]:
        raise ValueError("REVERSED_TOOL_CLOCK")
    cleaned = public_receipt(receipt)
    folder = out / ("owner_" + str(owner))
    folder.mkdir(exist_ok=True)
    once(folder / "tools" / (operation + ".json"), {"phase": phase, **cleaned})
    result = receipt.get("result")
    if not isinstance(result, dict) or receipt.get("error"):
        return {"recorded": True, "uncertain_tool_result": True}
    if phase == "stage":
        return {"recorded": True}
    expected_host = model["hosts"][str(owner)]
    if result.get("host") != expected_host:
        raise ValueError("TOOL_HOST_MISMATCH")
    if phase == "start":
        if not result.get("session_id") or not result.get("persistent_across_runtime_restart"):
            raise ValueError("NONPERSISTENT_OR_MISSING_PTY")
        status = cleaned["result"]["status"]
        binding = {"host": expected_host, "session_id": result["session_id"],
                   "pid": status["pid"], "owner_pid": status["owner_pid"],
                   "boot_sha256": status["boot_sha256"], "created_unix_ms": status["created_unix_ms"]}
        once(folder / "BINDING.json", binding)
        return binding
    binding = load(folder / "BINDING.json")
    if result.get("session_id") != binding["session_id"]:
        raise ValueError("TOOL_SESSION_MISMATCH")
    if phase == "write":
        name = receipt.get("request_name", "")
        if not re.fullmatch(r"(?:round_[0-9]{3}|stop|abort)_owner_[01]\.line", name):
            raise ValueError("REQUEST_RECEIPT_NAME")
        raw = (out / "requests" / name).read_bytes()
        request = decode(raw.decode("ascii"))
        if any(request.get(k) != v for k, v in context(model, owner).items()):
            raise ValueError("WRITE_REQUEST_CONTEXT")
        if not result.get("complete") or result.get("bytes_written") != len(raw):
            raise ValueError("INCOMPLETE_PTY_WRITE")
    if phase != "read":
        return {"recorded": True}
    if result.get("truncated_before_offset") or result.get("text_is_lossy") or result["status"].get("capture_error"):
        raise ValueError("INCOMPLETE_PTY_ARCHIVE")
    raw = bytes.fromhex(result["bytes_hex"])
    if digest(raw) != result["chunk_sha256"] or result["next_offset"] != result["offset"] + len(raw):
        raise ValueError("READ_BYTES_IDENTITY")
    cursor_path = folder / "CURSOR.json"
    cursor = load(cursor_path) if cursor_path.exists() else {"offset": 0, "buffer_hex": "", "sequences": []}
    # Replayed exact pages are harmless; current status remains a new observation.
    page_path = folder / "pages" / (str(result["offset"]) + "_" + str(result["next_offset"]) + ".bin")
    if result["offset"] < cursor["offset"]:
        if not page_path.exists() or page_path.read_bytes() != raw:
            raise ValueError("OVERLAPPING_OR_CHANGED_PAGE")
    else:
        if result["offset"] != cursor["offset"]:
            raise ValueError("PAGE_CURSOR_GAP")
        once(page_path, raw)
        pending = bytes.fromhex(cursor["buffer_hex"]) + raw
        while b"\n" in pending:
            line, _, pending = pending.partition(b"\n")
            line += b"\n"
            message = decode(line.decode("ascii"))
            if any(message.get(k) != v for k, v in context(model, owner).items()):
                raise ValueError("FRAME_CONTEXT_MISMATCH")
            seq = message.get("sequence")
            if type(seq) is not int or seq < 0 or seq > len(cursor["sequences"]):
                raise ValueError("FRAME_SEQUENCE_GAP")
            frame_sha = digest(line)
            if seq < len(cursor["sequences"]):
                if cursor["sequences"][seq] != frame_sha:
                    raise ValueError("CONFLICTING_REPLAYED_FRAME")
            else:
                if seq == 0:
                    expected_kind = "reference" if owner == "central" else "ready"
                    if message.get("kind") != expected_kind or message.get("pid") != binding["pid"] or message.get("boot_sha256") != binding["boot_sha256"]:
                        raise ValueError("OWNER_PROCESS_BINDING")
                    expected_names = ("math_core.py", "reference.py") if owner == "central" else ("math_core.py", "tty_owner.py")
                    if message.get("source") != {n: model["sources"][n] for n in expected_names}:
                        raise ValueError("OWNER_SOURCE_BINDING")
                    expected_data = model["full_json_sha256"] if owner == "central" else model["shards"][str(owner)]
                    if message.get("shard_sha256") != expected_data:
                        raise ValueError("OWNER_DATA_BINDING")
                once(folder / "frames" / (str(seq).zfill(3) + ".line"), line)
                cursor["sequences"].append(frame_sha)
        if len(pending) > MAX_LINE:
            raise ValueError("PARTIAL_FRAME_BOUND")
        cursor.update(offset=result["next_offset"], buffer_hex=pending.hex())
        replace(cursor_path, cursor)
    status = cleaned["result"]["status"]
    if status.get("pid") != binding["pid"] or status.get("boot_sha256") != binding["boot_sha256"]:
        raise ValueError("PTY_PROCESS_CHANGED")
    replace(folder / "STATUS.json", {"observed_unix_ms": receipt["finished_unix_ms"],
                                    "output_complete": result["output_complete"], "status": status})
    return {"offset": cursor["offset"], "frames": len(cursor["sequences"]), "state": status["state"]}


def frames(out, owner):
    return [decode(p.read_text()) for p in sorted((out / ("owner_" + str(owner)) / "frames").glob("*.line"))]


def clock():
    return {"monotonic_ns": time.monotonic_ns(), "unix_ns": time.time_ns()}
