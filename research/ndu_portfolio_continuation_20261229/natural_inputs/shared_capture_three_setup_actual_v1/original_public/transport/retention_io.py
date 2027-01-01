"""Bounded, create-only ROG retention; no model or scientific imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
from public_paths import permitted

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def decoded(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def relative(value):
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or str(path) != value or not path.parts:
        raise ValueError("canonical relative path required")
    return path

def regular(path):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("regular unlinked file required: " + str(path))
    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError("symbolic parent forbidden")
    return info

def identity(path, maximum=None):
    path = Path(path)
    before = regular(path)
    if maximum is not None and before.st_size > maximum:
        raise ValueError("bounded file exceeds permitted read: " + str(path))
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            size += len(block)
            digest.update(block)
    after = regular(path)
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    if size != before.st_size or any(getattr(before, k) != getattr(after, k) for k in keys):
        raise ValueError("file changed while reading")
    return {"bytes": size, "sha256": digest.hexdigest()}

def require(path, pin):
    actual = identity(path, pin["bytes"])
    if actual != pin:
        raise ValueError("exact identity differs: " + str(path))
    return actual

def write(path, value, raw=False, mode=0o600):
    path = Path(path)
    data = value if raw else encoded(value)
    if type(data) is not bytes:
        raise TypeError("exact bytes required")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    pin = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    require(path, pin)
    return pin

def copy_exact(source, destination, pin, mode=0o600):
    require(source, pin)
    destination = Path(destination)
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with Path(source).open("rb") as src:
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as dst:
            for block in iter(lambda: src.read(65536), b""):
                dst.write(block)
            dst.flush()
            os.fsync(dst.fileno())
    require(destination, pin)
    require(source, pin)
    return pin

def resources(require_contract=True):
    groups = [line.split("::", 1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
              if line.startswith("0::")]
    if len(groups) != 1:
        raise ValueError("one actual cgroup-v2 membership required")
    root = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
    row = {"pid": os.getpid(), "cgroup_path": groups[0],
           "memory_max": (root / "memory.max").read_text().strip(),
           "cpu_max": (root / "cpu.max").read_text().strip(),
           "own_pid_present": str(os.getpid()) in (root / "cgroup.procs").read_text().split(),
           "affinity": sorted(os.sched_getaffinity(0)),
           "per_process_as": list(resource.getrlimit(resource.RLIMIT_AS)),
           "per_file_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    quota = row["cpu_max"].split()
    row["cpu_quota_exact_one_cpu"] = (len(quota) == 2 and all(v.isdecimal() for v in quota)
        and int(quota[0]) > 0 and int(quota[0]) == int(quota[1]))
    if require_contract and (not row["cpu_quota_exact_one_cpu"] or row["memory_max"] != "2147483648" or not row["own_pid_present"]
            or len(row["affinity"]) != 1 or row["per_process_as"] != [17179869184] * 2
            or row["per_file_fsize"] != [33554432] * 2):
        raise ValueError("observed three-member resource contract mismatch")
    return row

def files(root):
    root = Path(root)
    result = []
    for current, directories, names in os.walk(root, followlinks=False):
        for name in directories:
            if (Path(current) / name).is_symlink():
                raise ValueError("symbolic artifact directory forbidden")
        for name in names:
            path = Path(current) / name
            info = regular(path)
            result.append((str(path.relative_to(root)), path, info.st_size))
    return sorted(result)

def collect(actual, bundle, allowed, caps):
    """Call only after ECHILD, or after a proven pre-launch failure."""
    actual, bundle = Path(actual), Path(bundle)
    if (actual / "public_review").exists():
        raise ValueError("new public review directory only")
    for name in allowed["exact"]:
        relative(name)
    rows, copied = [], []
    for name, path, size in files(actual):
        pin = identity(path)
        public = permitted(name, allowed)
        rows.append({"relative_path": name, **pin,
                     "classification": "public" if public else "private",
                     "normal_file_cap_satisfied": size <= caps["per_file_bytes"]})
        if public:
            copy_exact(path, actual / "public_review" / name, pin)
            copied.append(name)
    manifest = {"schema": "hepta.copy-three-retention.v1", "complete_tree_quiescent": True,
                "source_rows": rows, "public_copies": copied,
                "unknown_paths_remain_private": True, "deleted_originals": [],
                "archive_format": "retained regular files; no ZIP or volume synthesis",
                "capacity_finalization": "INCLUSIVE_CAPACITY.json includes this manifest, receipt and itself",
                "separately_retained_bundle": str(bundle)}
    return manifest, write(actual / "RETENTION_MANIFEST.json", manifest)

def inclusive_capacity(actual, bundle, caps):
    """Count every actual/bundle file and the final capacity record's own bytes."""
    actual, bundle = Path(actual), Path(bundle)
    rows = []
    for label, root in (("actual", actual), ("bundle", bundle)):
        for name, path, size in files(root):
            rows.append({"root": label, "relative_path": name, "bytes": size})
    base_bytes, own_bytes = sum(row["bytes"] for row in rows), 0
    result = {"schema": "hepta.copy-three-inclusive-capacity.v1",
              "accounted_roots": {"actual": str(actual), "bundle": str(bundle)},
              "files_excluding_this_record": rows,
              "own_relative_path": "INCLUSIVE_CAPACITY.json", "caps": caps,
              "total_storage_is_postrun_verified_not_a_filesystem_quota": True,
              "platform_reserved_artifacts": 0,
              "route": "ROG regular-file retention; not the Colab CPU600 contract",
              "future_external_H_receipt_is_not_present_in_this_finished_snapshot": True}
    for _ in range(32):
        result.update(own_bytes=own_bytes, files_including_this_record=len(rows) + 1,
                      bytes_including_this_record=base_bytes + own_bytes,
                      maximum_file_bytes=max([own_bytes] + [row["bytes"] for row in rows]))
        result["passed"] = (len(rows) + 1 <= caps["files"]
            and base_bytes + own_bytes <= caps["total_bytes"]
            and result["maximum_file_bytes"] <= caps["per_file_bytes"])
        size = len(encoded(result))
        if size == own_bytes:
            break
        own_bytes = size
    else:
        raise RuntimeError("capacity record size did not stabilize")
    pin = write(actual / "INCLUSIVE_CAPACITY.json", result)
    final = files(actual) + files(bundle)
    if (pin["bytes"] != own_bytes or len(final) != result["files_including_this_record"]
            or sum(size for _, _, size in final) != result["bytes_including_this_record"]):
        raise ValueError("final inclusive physical size readback differs")
    return result, pin
