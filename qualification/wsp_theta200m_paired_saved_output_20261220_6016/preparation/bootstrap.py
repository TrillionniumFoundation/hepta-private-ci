"""Budget bootstrap: no preexec_fn and no model imports."""
import os
from pathlib import Path
import resource
import runpy
import sys

worker, protocol, protocol_sha, output, affinity_cpu = sys.argv[1:]
cpu = int(affinity_cpu)
if cpu not in os.sched_getaffinity(0):
    raise RuntimeError("frozen CPU is unavailable")
os.sched_setaffinity(0, {cpu})
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
sys.argv = [worker, "--protocol", protocol, "--protocol-sha256", protocol_sha,
            "--output", output]
runpy.run_path(str(Path(worker)), run_name="__main__")

