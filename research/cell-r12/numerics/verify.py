"""Retain source-bound baseline failures and the original 25 plus three regressions."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

import numpy as np

from patch_model import original_source
from prepare import ROOTS


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    root = Path(__file__).resolve().parent
    upstream = json.loads((root / "UPSTREAM.json").read_text())
    sources = {}
    for record in upstream["files"]:
        path = root / "src" / record["destination"]
        actual = sha(path.read_bytes())
        if record["module"] != "hepta_pred1.models" and actual != record["sha256"]:
            raise ValueError("an imported upstream dependency changed unexpectedly")
        sources["src/"+record["destination"]] = actual
    original = original_source(root)
    scratch = root / "tmp"
    scratch.mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1", PYTHONPATH=str(root / "src"), TMPDIR=str(scratch))

    def run(label, modules, baseline):
        command = [sys.executable, "-B", "-m", "unittest", *modules, "-v"]
        started = time.perf_counter()
        proc = subprocess.run(command, cwd=root, env=dict(env, HEPTA_NORM_BASELINE=str(int(baseline))),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        elapsed = time.perf_counter()-started
        logfile = root / (label+".log")
        logfile.write_bytes(proc.stdout)
        text = proc.stdout.decode()
        match = re.search(r"Ran (\d+) tests?", text)
        return dict(command=command, exit_code=proc.returncode,
            tests=int(match.group(1)) if match else None,
            failures=(int(m.group(1)) if (m := re.search(r"FAILED \(failures=(\d+)\)", text)) else 0),
            log=logfile.name, log_sha256=sha(proc.stdout), wall_seconds=elapsed)

    baseline = run("upstream_boundary", ["test_gradient_norm"], True)
    corrected = run("corrected_regressions", [*ROOTS, "test_gradient_norm"], False)
    after = {name: sha((root/name).read_bytes()) for name in sources}
    result = dict(schema="hepta.r12.research-numerics.v1", source_commit=upstream["source_commit"],
        original_model_sha256=sha(original), python=platform.python_version(), numpy=np.__version__,
        imported_python_files=len(sources), original_test_methods=25, new_test_methods=3,
        baseline=baseline, corrected=corrected, source_before=sources, source_after=after,
        source_unchanged=sources == after, production_rust_changed=False,
        new_task_performance_measured=False,
        passed=(baseline["exit_code"] == 1 and baseline["tests"] == 3 and baseline["failures"] == 10
                and corrected["exit_code"] == 0 and corrected["tests"] == 28 and sources == after))
    (root / "RESULTS.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "imported_python_files", "baseline", "corrected")},
                     sort_keys=True))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
