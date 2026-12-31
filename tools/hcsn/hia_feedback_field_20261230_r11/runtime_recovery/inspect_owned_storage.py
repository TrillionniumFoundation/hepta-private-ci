"""Read capacity and only this task's known source caches; no changes or execution."""
import json
import os
from pathlib import Path
import stat
import time

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
NAMES = ("repo", "raw2_snapshot", "raw3_snapshot", "raw4_snapshot", "raw5_snapshot", "raw6_snapshot")
began = time.monotonic()
limit = began + 20
v = os.statvfs(BASE)
result = {"schema":"hepta.hcsn.observer.owned-storage-observation.v1",
          "capacity":{"available_bytes":v.f_bavail*v.f_frsize,"free_bytes":v.f_bfree*v.f_frsize,
                      "free_inodes":v.f_favail,"filesystem_bytes":v.f_blocks*v.f_frsize},
          "allowed_affinity":sorted(os.sched_getaffinity(0)), "caches":[],
          "mutations":0,"compile_calls":0,"test_calls":0,"live_job_reads":0,"science_replays":0}
count = 0
for name in NAMES:
    top = BASE / name
    row = {"name":name,"regular_files":0,"logical_bytes":0,"allocated_bytes":0,
           "skipped_symlinks":0,"skipped_runtime_sidecars":0,"errors":[],"largest":[]}
    result["caches"].append(row)
    if not top.exists():
        row["missing"] = True
        continue
    if top.is_symlink() or not top.is_dir():
        row["errors"].append("Cache root is not a real directory")
        continue
    stack = [top]
    while stack:
        if time.monotonic() >= limit or count >= 50000:
            row["bounded_stop"] = True
            stack.clear()
            break
        directory = stack.pop()
        try:
            with os.scandir(directory) as scan:
                for entry in scan:
                    count += 1
                    if entry.name.startswith(".hepta-"):
                        row["skipped_runtime_sidecars"] += 1
                        continue
                    s = entry.stat(follow_symlinks=False)
                    p = Path(entry.path)
                    if stat.S_ISLNK(s.st_mode):
                        row["skipped_symlinks"] += 1
                    elif stat.S_ISDIR(s.st_mode):
                        stack.append(p)
                    elif stat.S_ISREG(s.st_mode):
                        row["regular_files"] += 1
                        row["logical_bytes"] += s.st_size
                        row["allocated_bytes"] += getattr(s,"st_blocks",0)*512
                        row["largest"].append({"path":p.relative_to(top).as_posix(),"bytes":s.st_size})
                        row["largest"].sort(key=lambda x:x["bytes"],reverse=True)
                        del row["largest"][10:]
                    if time.monotonic() >= limit or count >= 50000:
                        break
        except OSError as exc:
            row["errors"].append({"type":type(exc).__name__,"message":str(exc).replace(str(BASE),"<OWN_BASE>")})
result["visited_entries"] = count
result["elapsed_seconds"] = time.monotonic() - began
print(json.dumps(result), flush=True)
