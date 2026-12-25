"""Byte closure and authoritative saved H observations; no numerical imports."""
import hashlib
import json
import os
from pathlib import Path
import stat


def need(condition, message):
    if not bool(condition):
        raise ValueError(message)


def identity(path):
    path = Path(path)
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "ordinary_single_link:"+str(path))
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    b = path.lstat()
    keys = ("st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(a, k) == getattr(b, k) for k in keys), "changed_during_read:"+str(path))
    return dict(bytes=b.st_size, sha256=h.hexdigest())


def read_pinned(row):
    path = Path(row["path"])
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_pinned_path")
    expected = {k: row[k] for k in ("bytes", "sha256")}
    need(identity(path) == expected, "pinned_file:"+str(path))
    raw = path.read_bytes()
    need(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == expected, "pinned_read")
    return json.loads(raw)


def inventory(root):
    root = Path(root)
    need(root.resolve(strict=True) == root, "canonical_tree")
    result = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink() and (p.is_dir() or p.is_file()), "ordinary_tree")
        if p.is_file():
            result[str(p.relative_to(root))] = identity(p)
    return result


def closed_tree(root, expected_manifest):
    mid = identity(root / "MANIFEST.json")
    need(mid == expected_manifest, "manifest_pin")
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    need(manifest["complete"] is True and isinstance(manifest["members"], dict), "complete_manifest")
    rows = manifest["members"]
    need(all(n and not Path(n).is_absolute() and ".." not in Path(n).parts
             and n != "MANIFEST.json" for n in rows), "relative_manifest_members")
    actual = inventory(root)
    need(actual == rows | {"MANIFEST.json": mid}, "complete_manifest_closure")
    return actual


def unwrap(raw):
    if raw.get("structuredContent") is not None:
        return raw["structuredContent"]
    parts = [x["text"] for x in raw["content"] if x.get("type") == "text"]
    need(len(parts) == 1, "one_H_text_payload")
    return json.loads(parts[0])


def actual_job(spec):
    request = read_pinned(spec["request"])
    start = unwrap(read_pinned(spec["start"]))
    terminal = unwrap(read_pinned(spec["terminal"]))
    job = start["job"]
    need(job["id"] == terminal["job_id"] == spec["job_id"], "same_actual_job")
    need(all(job[k] == request[k] for k in ("executable", "args", "cwd", "host", "idempotency_key")),
         "actual_request_launch_binding")
    need(job["launch_state"] == "launched" and job["launch_error"] is None, "actual_launched")
    need(terminal["state"] == "succeeded" and terminal["exit_code"] == 0
         and terminal["timed_out"] is False and terminal["cancelled"] is False
         and all(terminal[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
         "authoritative_actual_exit_zero")
    need(bool(spec["reads"]), "complete_H_reads_required")
    offsets, final = dict(stdout=0, stderr=0), {}
    for pin in spec["reads"]:
        page = unwrap(read_pinned(pin))
        need(page["job_id"] == spec["job_id"], "read_job")
        for name in offsets:
            part = page[name]
            raw = bytes.fromhex(part["bytes_hex"])
            need(part["offset"] == offsets[name] and part["next_offset"] == offsets[name]+len(raw)
                 and part["text"].encode("utf-8") == raw, "lossless_stream_page")
            offsets[name] = part["next_offset"]
            final[name] = part
    for name in offsets:
        need(final[name]["eof"] is True and final[name]["size"] == offsets[name]
             and terminal["log_bytes"][name] == dict(seen=offsets[name], stored=offsets[name])
             and terminal["log_truncated"][name] is False and terminal["log_synced"][name] is True
             and terminal["log_errors"][name] is None, "actual_stream_complete:"+name)
    return dict(job_id=spec["job_id"], exit_code=0, complete=True, bytes=offsets,
                files={k: spec[k] for k in ("request", "start", "terminal", "reads")})


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def save_arrays(path, values):
    import numpy as np
    need(not any(x.dtype.hasobject for x in values.values()), "no_object_arrays")
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush(); os.fsync(stream.fileno())
    return identity(path)
