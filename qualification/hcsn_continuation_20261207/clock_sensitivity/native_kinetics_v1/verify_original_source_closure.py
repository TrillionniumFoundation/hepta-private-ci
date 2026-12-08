"""Compare original cold source pins with Git blobs; never import the sources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    began, cpu = time.perf_counter(), time.process_time()
    folder = Path(__file__).resolve().parent / "cold_inspection_v1"
    contract = json.loads((folder / "restored/original-json/capsule/CONTRACT.json").read_bytes())
    records = []
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    for path, expected in sorted(contract["source_sha256"].items()):
        result = subprocess.run(["git", "show", "edcc499b0408c690723ea22764d45ad739c1b6dd:" + path],
            env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        actual = hashlib.sha256(result.stdout).hexdigest() if result.returncode == 0 else None
        records.append({"path": path, "expected_sha256": expected, "actual_sha256": actual,
            "bytes_read": len(result.stdout), "git_returncode": result.returncode,
            "git_stderr": result.stderr.decode("utf-8", errors="strict"),
            "exact": result.returncode == 0 and actual == expected})
    record = {"schema": "hepta.original-cold-source-closure-read-audit.v1",
        "source_commit": "edcc499b0408c690723ea22764d45ad739c1b6dd",
        "records": records, "sources": len(records), "all_exact": all(r["exact"] for r in records),
        "source_bytes_read": sum(r["bytes_read"] for r in records),
        "model_array_decodes": 0, "kernel_calls": 0, "head_fits": 0,
        "wall_seconds": time.perf_counter() - began, "parent_cpu_seconds": time.process_time() - cpu,
        "git_child_cpu": "NOT_SEPARATELY_INSTRUMENTED; included in wall"}
    with (folder / "ORIGINAL_SOURCE_AUDIT.json").open("x") as output:
        json.dump(record, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({key: record[key] for key in ("sources", "all_exact", "source_bytes_read", "wall_seconds")}))


if __name__ == "__main__":
    main()
