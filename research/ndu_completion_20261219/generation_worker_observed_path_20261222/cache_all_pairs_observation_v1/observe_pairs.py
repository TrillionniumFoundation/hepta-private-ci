import json, os, stat, sys, time
from pathlib import Path
start = time.monotonic()
plan = json.loads(sys.argv[1])
assert plan["schema"] == "ndu.fixed.cache30-pair.metadata-observation.v1"
assert len(plan["roots"]) == 3 and len(plan["pairs"]) == 10
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
rows = []
names = set()
for role, root in plan["roots"].items():
    for pair_index, pair in enumerate(plan["pairs"]):
        for field in ("primary", "alias"):
            relative = pair[field]
            assert not relative.startswith("/") and ".." not in Path(relative).parts
            path = str(Path(root) / relative)
            assert path not in names
            names.add(path)
            assert time.monotonic() - start < 30
            row = {"role":role,"pair":pair_index,"field":field,"path":path,"first":None,"last":None,"error":None}
            try:
                assert str(Path(path).resolve(strict=True)) == path
                row["first"] = stamp(os.lstat(path))
            except Exception as exc:
                row["error"] = {"type":type(exc).__name__,"message":str(exc)}
            rows.append(row)
assert len(rows) == len(names) == 60
for row in rows:
    assert time.monotonic() - start < 30
    try:
        row["last"] = stamp(os.lstat(row["path"]))
    except Exception as exc:
        row["error"] = {"type":type(exc).__name__,"message":str(exc)}
checks = []
for i in range(0, len(rows), 2):
    a,b = rows[i],rows[i+1]
    x,y = a["first"],b["first"]
    valid = x is not None and y is not None and a["error"] is None and b["error"] is None
    passed = bool(valid and x == y and x[5] == 2 and stat.S_ISREG(x[2]) and stat.S_IMODE(x[2]) == 0o600 and x[3] == x[4] == 1000 and a["last"] == x and b["last"] == y)
    checks.append({"role":a["role"],"pair":a["pair"],"fixed_pair_metadata_gate":passed})
print(json.dumps({"schema":"ndu.fixed.cache30-pair.actual-metadata.v1","complete":True,"names":60,"pairs":30,"checks":checks,"observations":rows,"cache_payload_bytes_read":0,"explicit_lstat_calls":120,"resolve_calls":60,"cache_writes":0,"unknown_aliases_followed":False,"global_writer_exclusion":None,"elapsed_seconds":time.monotonic()-start},sort_keys=True),flush=True)
