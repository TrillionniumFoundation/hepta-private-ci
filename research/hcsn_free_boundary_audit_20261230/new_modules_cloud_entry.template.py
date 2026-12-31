"""Bounded independent Colab CPU qualification for the newly published modules."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import runpy
import sys
import time
import traceback

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["HCSN_EXECUTION_PROVIDER"] = "Colab CPU crosscheck"
sys.dont_write_bytecode = True
started = time.perf_counter()
artifact_root = Path.cwd()
work = artifact_root / "hcsn_newmodules_work"
work.mkdir(exist_ok=False)
os.environ["MPLCONFIGDIR"] = str(work / "mplconfig")
FILES = __FILES__
SOURCE_MANIFEST = __MANIFEST__
for record in SOURCE_MANIFEST["files"]:
    content = FILES[record["path"]].encode("utf-8")
    if hashlib.sha256(content).hexdigest() != record["sha256"]:
        raise ValueError("Embedded source differs: " + record["path"])
    path = work / record["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
outputs = work / "crosscheck_outputs"
outputs.mkdir()
sys.path.insert(0, str(work))
import numpy as np
import scipy
import mpmath
import matplotlib
environment = {"python": platform.python_version(), "numpy": np.__version__,
               "scipy": scipy.__version__, "mpmath": mpmath.__version__,
               "matplotlib": matplotlib.__version__, "provider": "Colab CPU crosscheck"}
specs = [
    {"name": "parameter_gauge", "kind": "path",
     "entry": "tools/hcsn/parameter_gauge_20261230/verify.py",
     "cwd": ".", "output": "tools/hcsn/parameter_gauge_20261230/results.json",
     "args": []},
    {"name": "feature_gauge", "kind": "path",
     "entry": "tools/hcsn/feature_gauge_20261230/verify.py", "cwd": ".",
     "output": "crosscheck_outputs/FEATURE_GAUGE_QUALIFICATION.json",
     "args": ["--output", str(outputs / "FEATURE_GAUGE_QUALIFICATION.json")]},
    {"name": "phase_feedback", "kind": "path",
     "entry": "tools/hcsn/phase_feedback_20261230/qualify.py",
     "cwd": "tools/hcsn/phase_feedback_20261230",
     "output": "tools/hcsn/phase_feedback_20261230/results.json", "args": []},
    {"name": "drift_guard", "kind": "module",
     "entry": "tools.hcsn.replayed_feature_edit_20261230.qualify_guard", "cwd": ".",
     "output": "crosscheck_outputs/GUARD_QUALIFICATION.json",
     "args": ["--output", str(outputs / "GUARD_QUALIFICATION.json")]},
    {"name": "paired_guard", "kind": "module",
     "entry": "tools.hcsn.replayed_feature_edit_20261230.qualify_paired_guard", "cwd": ".",
     "output": "crosscheck_outputs/PAIRED_GUARD_QUALIFICATION.json",
     "args": ["--output", str(outputs / "PAIRED_GUARD_QUALIFICATION.json")]},
]
runs = []
for spec in specs:
    out, err = io.StringIO(), io.StringIO()
    previous_cwd, previous_argv, previous_path = Path.cwd(), sys.argv[:], sys.path[:]
    run_started, code = time.perf_counter(), 0
    command = ["python3", "-B"]
    command_args = ["--output", spec["output"]] if spec["args"] else []
    if spec["kind"] == "module":
        command += ["-m", spec["entry"], *command_args]
    else:
        command += [os.path.relpath(spec["entry"], spec["cwd"]), *command_args]
    try:
        os.chdir(work / spec["cwd"])
        sys.argv = [spec["entry"], *spec["args"]]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if spec["kind"] == "path":
                path = work / spec["entry"]
                sys.path.insert(0, str(path.parent))
                runpy.run_path(str(path), run_name="__main__")
            else:
                runpy.run_module(spec["entry"], run_name="__main__", alter_sys=True)
    except SystemExit as error:
        code = 0 if error.code in (None, 0) else int(error.code) if isinstance(error.code, int) else 1
        if code:
            print(str(error), file=err)
    except Exception:
        code = 1
        traceback.print_exc(file=err)
    finally:
        os.chdir(previous_cwd)
        sys.argv, sys.path = previous_argv, previous_path
    target = work / spec["output"]
    data = target.read_bytes() if target.is_file() else None
    result = json.loads(data) if data is not None else None
    if spec["name"] in ("parameter_gauge", "feature_gauge"):
        qualified = result is not None and all(result["checks"].values())
    elif spec["name"] == "phase_feedback":
        qualified = result is not None and bool(result["acceptance"])
    else:
        qualified = result is not None and bool(result["passed"])
    runs.append({"name": spec["name"], "equivalent_command": command,
                 "execution_method": "in-process runpy; no child process",
                 "cwd_relative": spec["cwd"], "return_code": code,
                 "elapsed_seconds": time.perf_counter() - run_started,
                 "stdout": out.getvalue(), "stderr": err.getvalue(),
                 "result_relative_path": spec["output"],
                 "result_sha256": None if data is None else hashlib.sha256(data).hexdigest(),
                 "result_utf8": None if data is None else data.decode("utf-8"),
                 "result": result, "passed": code == 0 and qualified})
unchanged = all(hashlib.sha256((work / row["path"]).read_bytes()).hexdigest() == row["sha256"]
                for row in SOURCE_MANIFEST["files"])
report = {"schema": "hepta.hcsn.newmodules-colab-crosscheck.v1",
          "request_id": "hcsn-3c210-crosscheck-newmodules-20261230-v1",
          "scope": "Independent environment qualification of restored time/feature gauges, phase feedback, and drift/paired guards; no training-performance benchmark.",
          "source_manifest": SOURCE_MANIFEST, "environment": environment,
          "runs": runs, "frozen_source_files_unchanged": unchanged,
          "elapsed_seconds": time.perf_counter() - started,
          "passed": unchanged and all(row["passed"] for row in runs)}
artifact = artifact_root / "hcsn_newmodules_cloud_results.json"
artifact.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
print(json.dumps({"newmodules_cloud_passed": report["passed"],
                  "modules": {row["name"]: row["passed"] for row in runs},
                  "elapsed_seconds": report["elapsed_seconds"],
                  "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest()}))
if not report["passed"]:
    raise SystemExit(1)
