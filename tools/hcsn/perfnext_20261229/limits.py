"""Read this process's own Linux service limits without exposing the service path."""
import json
import os
from pathlib import Path

WANT = {"cpu.max": "25000 100000", "memory.max": "2147483648",
        "memory.swap.max": "0", "pids.max": "256"}


def check():
    [line] = Path("/proc/self/cgroup").read_text().splitlines()
    if not line.startswith("0::/"):
        raise ValueError("cgroup v2 needed")
    cgroup = Path("/sys/fs/cgroup") / line[4:]
    limits = {k: (cgroup / k).read_text().strip() for k in WANT}
    cpu = sorted(os.sched_getaffinity(0))
    if cpu != [1] or limits != WANT:
        raise ValueError("cap mismatch")
    return {"limits": limits, "affinity": cpu, "memfd": hasattr(os, "memfd_create")}


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True))
