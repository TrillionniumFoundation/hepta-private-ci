import json, os, stat, time
PATHS = ("/data", "/home/qian-qi", "/home/qian-qi/.cache", "/dev/shm")
CANDIDATE = "/data/ndu-mm384-split-282018-v2"
def meta(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
def observe(path):
    row = {"path": path, "observed_unix_ns": time.time_ns()}
    try:
        parts = []
        current = ""
        for component in path.split("/")[1:]:
            current += "/" + component
            st = os.lstat(current)
            if not stat.S_ISDIR(st.st_mode):
                raise ValueError("fixed path component is not an ordinary directory")
            parts.append([current, meta(st)])
        before = os.statvfs(path)
        after_parts = [[name, meta(os.lstat(name))] for name, _ in parts]
        row.update({"components_before": parts, "components_after": after_parts,
            "directory_identity_stable": all(a[0] == b[0] and a[1][:6] == b[1][:6]
                for a, b in zip(parts, after_parts)),
            "filesystem_id": before.f_fsid, "flags": before.f_flag,
            "total_bytes": before.f_blocks * before.f_frsize,
            "available_bytes": before.f_bavail * before.f_frsize,
            "free_bytes": before.f_bfree * before.f_frsize,
            "available_inodes": before.f_favail,
            "writable_and_searchable": os.access(path, os.W_OK | os.X_OK, effective_ids=True),
            "required_build_free_bytes": 12 << 30,
            "build_free_space_satisfied": before.f_bavail * before.f_frsize >= 12 << 30,
            "resource_reservation": False})
    except Exception as exc:
        row["error"] = {"type": type(exc).__name__, "message": str(exc)}
    return row
result = {"schema": "hepta.fixed-path-capacity-observation.v1",
    "started_unix_ns": time.time_ns(), "uid": os.geteuid(), "gid": os.getegid(),
    "paths": [observe(path) for path in PATHS],
    "file_writes": 0, "directory_enumerations": 0, "network_requests": 0,
    "compiler_or_numeric_calls": 0, "resource_reservation": False}
try:
    result["candidate_root"] = {"path": CANDIDATE, "absent": False,
        "metadata": meta(os.lstat(CANDIDATE))}
except FileNotFoundError:
    result["candidate_root"] = {"path": CANDIDATE, "absent": True}
except Exception as exc:
    result["candidate_root"] = {"path": CANDIDATE,
        "error": {"type": type(exc).__name__, "message": str(exc)}}
result["finished_unix_ns"] = time.time_ns()
raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
if len(raw.encode("ascii")) > 65536:
    raise ValueError("bounded output exceeded")
print(raw, end="")
