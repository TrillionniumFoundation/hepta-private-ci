"""Exact-unit samples plus explicitly incomplete cwd diagnostics; fixed-source and protected-evidence gates remain mandatory."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
import byte_inputs as bio
from byte_inputs import require, check_time, read_block, close_one, IO
OLD_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1")

UNITS = ("hepta-runtime-job-1a2abe23064-d253-23c4a.service",
         "hepta-runtime-job-1a2ac34f445-d253-24746.service",
         "hepta-runtime-job-1a2ac571375-d253-24c04.service",
         "hepta-runtime-job-1a2ac7d69b3-d253-25131.service",
         "hepta-runtime-job-1a2ac9afafe-d253-255a5.service",
         "hepta-runtime-job-1a2acd38444-d253-25d05.service",
         "hepta-runtime-job-1a2ad0c387d-d253-262d4.service",
         "hepta-runtime-job-1a2ad3eda56-d253-266e8.service",
         "hepta-runtime-job-1a2ad708b9a-d253-26c75.service",
         "hepta-runtime-job-1a2adadcc24-d253-27436.service",
         "hepta-runtime-job-1a2add19e00-d253-27838.service",
         "hepta-runtime-job-1a2adec04af-d253-27b47.service",
         "hepta-runtime-job-1a2ae1653c2-d253-28017.service",
         "hepta-runtime-job-1a2ae4441ed-d253-28524.service",
         "hepta-runtime-job-1a2ae7d222e-d253-28ba2.service",
         "hepta-runtime-job-1a2aeb55947-d253-29212.service",
         "hepta-runtime-job-1a2aed8650a-d253-29549.service",
         "hepta-runtime-job-1a2af053c97-d253-29971.service",
         "hepta-runtime-job-1a2af20dcea-d253-29bed.service",
         "hepta-runtime-job-1a2af254e3e-d253-29c3a.service")
ROOTS = (OLD_ROOT, Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v9"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v10"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15"),
         Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16"),
         Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1"),
         Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1"))
UID = 1000
PID_CAP, ENTRY_CAP = 4096, 8192
CGROUP_CAP, CWD_CAP = 16384, 8192
OBSERVATIONS = []


def cgroup_bytes(path, deadline):
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    try:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "proc_cgroup_regular")
        data = bytearray()
        while True:
            part = read_block(stream, min(4096, CGROUP_CAP + 1 - len(data)), deadline)
            data.extend(part)
            require(len(data) <= CGROUP_CAP, "proc_cgroup_returned_cap")
            if not part:
                return bytes(data)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)


def cgroup_scope(raw, pid, row):
    lines = [line.split(":", 2) for line in raw.decode("utf-8", "strict").splitlines()]
    require(lines and all(len(x) == 3 and x[0].isdecimal() and x[2].startswith("/")
                          for x in lines), "proc_cgroup_exact_format")
    hits = [unit for unit in UNITS if any(unit in x[2].split("/") for x in lines)]
    for unit in hits:
        require(len(row["matches"]) < 64, "proc_match_record_cap")
        row["matches"].append({"pid": pid, "kind": "exact_unit_cgroup", "unit": unit})
    require(not hits, "no_current_exact_bound_unit")
    return lines

