"""Pinned, bounded entry for the twelve new host-only integration cases."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import runpy
import stat
import sys


def main():
    if len(sys.argv) != 3:
        raise SystemExit("SPEC_PATH SPEC_SHA256 required")
    path, wanted = Path(sys.argv[1]), sys.argv[2]
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != wanted:
        raise SystemExit("qualification spec identity differs")
    spec = json.loads(raw)
    if spec["schema"] != "hepta.wsp.whole-container-host-test-request.v1":
        raise SystemExit("qualification spec schema differs")
    exe = Path(sys.executable).resolve(strict=True)
    if str(exe) != spec["python"]["path"] or sha256(exe.read_bytes()).hexdigest() != spec["python"]["sha256"]:
        raise SystemExit("qualification interpreter differs")
    for item in spec["files"]:
        source = Path(item["path"])
        metadata = source.lstat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise SystemExit("qualification source must be one regular file")
        data = source.read_bytes()
        if len(data) != item["bytes"] or sha256(data).hexdigest() != item["sha256"]:
            raise SystemExit("qualification source identity differs: " + source.name)
    if spec["exact_tests"] != 12 or spec["real_native_calls"] != 0 or spec["model_calls"] != 0:
        raise SystemExit("qualification scope differs")
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    sys.dont_write_bytecode = True
    sys.argv = [spec["test_source"], spec["new_output"]]
    runpy.run_path(spec["test_source"], run_name="__main__")


if __name__ == "__main__":
    main()
