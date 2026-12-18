import json
import os
import sys
from pathlib import Path

request_id = "ndu-generator-step-projection-20261216-attempt2"
job_root = Path("/home/qian-qi/.local/state/hepta-compute/jobs/5b425d9f20ec0bd2f159f70d0159a5b0345504eab502e65cb5d3860d88f5e34c")
cli = "/home/qian-qi/.local/bin/hepta-compute"
max_bytes = 536870912
if not job_root.is_dir() or not (job_root / "source.py").is_file():
    raise SystemExit("Original job directory/source is unavailable; collect not started")
space = os.statvfs(job_root)
available = space.f_bavail * space.f_frsize
required = 2 * max_bytes
if available < required:
    raise SystemExit("Insufficient available space for original collection; collect not started")
print(json.dumps({"preflight": "original_collection_space",
                  "request_id": request_id, "available_bytes": available,
                  "required_free_bytes": required, "max_bytes": max_bytes,
                  "temporary_directory": str(job_root),
                  "cloud_scientific_execution_requested": False}),
      file=sys.stderr, flush=True)
environment = dict(os.environ)
environment["TMPDIR"] = str(job_root)
os.execve(cli, [cli, "collect", "--request-id", request_id,
               "--max-bytes", str(max_bytes)], environment)
