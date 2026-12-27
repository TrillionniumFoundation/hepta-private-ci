import os, stat, json, time, hashlib, fcntl
START = time.monotonic()
ROOT = "/home/qian-qi/.local/state/hepta-colab/bootstrap"
CAP = 8192
fds = []
result = {"schema": "hepta.colab.provision-metadata-census.v1", "complete": False,
          "root": ROOT, "entry_cap_per_pass": CAP, "passes": [], "file_body_bytes_read": 0,
          "file_mutations": 0, "cloud_calls": 0, "first_error": None}
def deadline():
    if time.monotonic() - START > 15:
        raise RuntimeError("metadata census deadline")
def meta(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]
def opened(name, parent=None, directory=False):
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    if directory:
        flags |= os.O_DIRECTORY
    fd = os.open(name, flags, dir_fd=parent)
    fds.append(fd)
    s = os.fstat(fd)
    if directory:
        if not stat.S_ISDIR(s.st_mode):
            raise RuntimeError("directory required")
    elif not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise RuntimeError("regular single-link lock required")
    return fd
try:
    fd = opened("/", directory=True)
    for part in ROOT.strip("/").split("/"):
        deadline()
        fd = opened(part, fd, True)
    rootfd = fd
    lockfd = opened("bootstrap.lock", rootfd)
    lockstat = os.fstat(lockfd)
    if lockstat.st_uid != os.geteuid() or lockstat.st_mode & 0o077:
        raise RuntimeError("original lock privacy")
    fcntl.flock(lockfd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    result["existing_lock"] = meta(lockstat)
    pfd = opened("provisioning", rootfd, True)
    before = os.fstat(pfd)
    if before.st_uid != os.geteuid() or before.st_mode & 0o077:
        raise RuntimeError("original directory privacy")
    result["directory_before"] = meta(before)
    inventories = []
    for pass_index in range(2):
        rows = []
        prefix = {"pass": pass_index, "entries": 0, "json_records": 0,
                  "json_bytes": 0, "largest_json_bytes": 0, "other_entries": 0}
        result["passes"].append(prefix)
        with os.scandir(pfd) as entries:
            for entry in entries:
                deadline()
                if prefix["entries"] >= CAP:
                    raise RuntimeError("metadata census entry cap")
                prefix["entries"] += 1
                s = entry.stat(follow_symlinks=False)
                if len(entry.name) > 255:
                    raise RuntimeError("entry name bound")
                rows.append([entry.name, meta(s)])
                if entry.name.endswith(".json"):
                    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.geteuid() or s.st_mode & 0o077:
                        raise RuntimeError("provisioning file metadata invalid")
                    prefix["json_records"] += 1
                    prefix["json_bytes"] += s.st_size
                    prefix["largest_json_bytes"] = max(prefix["largest_json_bytes"], s.st_size)
                else:
                    prefix["other_entries"] += 1
        rows.sort(key=lambda r: r[0])
        encoded = json.dumps(rows, separators=(",", ":"), ensure_ascii=True).encode()
        if len(encoded) > 4 * 1024 * 1024:
            raise RuntimeError("metadata representation cap")
        prefix["metadata_bytes"] = len(encoded)
        prefix["metadata_sha256"] = hashlib.sha256(encoded).hexdigest()
        inventories.append(rows)
    result["directory_after"] = meta(os.fstat(pfd))
    if inventories[0] != inventories[1] or result["directory_before"] != result["directory_after"]:
        raise RuntimeError("metadata changed during census")
    result["counts_stable_during_read"] = True
    result["json_records"] = result["passes"][0]["json_records"]
    result["json_total_bytes"] = result["passes"][0]["json_bytes"]
    result["largest_json_bytes"] = result["passes"][0]["largest_json_bytes"]
    result["body_validity_not_inferred"] = True
    result["global_writer_lock_coverage_not_proven"] = True
    result["complete"] = True
except BaseException as exc:
    result["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:240]}
finally:
    for fd in reversed(fds):
        os.close(fd)
result["elapsed_seconds"] = time.monotonic() - START
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
raise SystemExit(0 if result["complete"] else 1)
