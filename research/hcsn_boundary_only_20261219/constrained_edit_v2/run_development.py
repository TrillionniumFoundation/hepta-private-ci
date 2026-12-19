"""Freeze sources before one fixed development test run; refuse output reuse."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy
import scipy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = here.parents[1]
    sources = [here / name for name in ("row_projection.py", "constrained_edit.py", "test_constrained_edit.py", "run_development.py")]
    sources += [here.parent / name for name in ("qvi_boundary_layer.py", "qvi_boundary_edit.py", "test_qvi_boundary_edit.py")]
    sources += [root / "hcsn_audit_20261219" / "stationary_reset_qvi" / "two_regime_v1" / name
                for name in ("two_regime.py", "stationary_reset_qvi.py")]
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    snapshots = out / "sources"
    snapshots.mkdir()
    manifest = []
    for index, source in enumerate(sources):
        data = source.read_bytes()
        name = str(index).zfill(2) + "_" + source.name
        (snapshots / name).write_bytes(data)
        manifest.append({"source": str(source.relative_to(root.parent)), "snapshot": "sources/" + name,
                         "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    record = {"schema": "hcsn.qvi-constrained-edit.development-execution.v2", "protocol": "Six fixed development tests; no qualification seeds, training or BP comparison",
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "sources": manifest, "python": sys.version, "numpy": numpy.__version__, "scipy": scipy.__version__,
              "platform": platform.platform(), "threads": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
    (out / "SOURCE_FREEZE.json").write_text(json.dumps(record, indent=2) + "\n")
    env = dict(os.environ)
    env["HCSN_CONSTRAINED_EDIT_EVIDENCE"] = str(out / "RAW_CASES.json")
    command = [sys.executable, str(here / "test_constrained_edit.py")]
    before = time.perf_counter()
    with (out / "stdout.txt").open("xb") as stdout, (out / "stderr.txt").open("xb") as stderr:
        result = subprocess.run(command, cwd=here, env=env, stdout=stdout, stderr=stderr, check=False)
    record.update({"finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "returncode": result.returncode, "process_wall_seconds": time.perf_counter() - before,
                   "command": [Path(command[0]).name, "test_constrained_edit.py"],
                   "source_files_unchanged_during_run": all(hashlib.sha256(p.read_bytes()).hexdigest() == m["sha256"] for p, m in zip(sources, manifest))})
    (out / "EXECUTION.json").write_text(json.dumps(record, indent=2) + "\n")
    files = [{"path": str(path.relative_to(out)), "bytes": path.stat().st_size,
              "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
             for path in sorted(out.rglob("*")) if path.is_file()]
    (out / "FILES.json").write_text(json.dumps(files, indent=2) + "\n")
    print(json.dumps({"output": str(out), "returncode": result.returncode,
                      "process_wall_seconds": record["process_wall_seconds"],
                      "sources_unchanged": record["source_files_unchanged_during_run"]}))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
