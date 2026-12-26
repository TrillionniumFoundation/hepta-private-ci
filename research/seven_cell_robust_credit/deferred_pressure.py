"""Instrument a complete diagnostic run. Intervals overlap; they are not additive causes."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

from cache_tasks import require
from deferred_timing import observer,profile,stamp

ROOT = Path("/sys/fs/cgroup")/Path("/proc/self/cgroup").read_text().strip().split("::")[-1].lstrip("/")
COLUMNS = ["wall_ns","usage_us","throttled_us","periods","throttles",
           "cpu_some_us","io_some_us","memory_some_us","io_full_us","memory_full_us"]


def snapshot():
    wall,cpu = stamp()
    stats = dict(kv.split() for kv in (ROOT/"cpu.stat").read_text().splitlines())
    record = [wall,cpu,*[int(stats[k]) for k in ("throttled_usec","nr_periods","nr_throttled")]]
    for name in COLUMNS[5:]:
        resource,scope,_ = name.split("_")
        path = ROOT/(resource+".pressure")
        items = {r.split()[0]:int(r.split("total=")[-1]) for r in path.read_text().splitlines()}
        record.append(items[scope])
    return record


def trial(binary,archive,native,mode):
    outcome = profile(binary,archive,native,mode,snapshot,__file__)
    rows = outcome.pop("wall_ns_and_scope_us")
    require(all(len(v)==20 and all(len(k)==len(COLUMNS) for k in v) for v in rows),"matrix")
    spans = [list(map(sum,zip(*row,strict=True))) for row in rows]
    fs = subprocess.check_output(["stat","-f","-c","%T",tempfile.gettempdir()],text=True).strip()
    return dict(**outcome,filesystem=fs,columns=COLUMNS,intervals=rows,spans=spans)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="observer":
        observer(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],sys.argv[5],snapshot)
    else:
        print(json.dumps(trial(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,separators=(",",":")))
