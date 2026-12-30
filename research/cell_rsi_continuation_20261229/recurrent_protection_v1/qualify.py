"""Run the frozen twelve checks once; real Torch and fresh outputs required."""
import argparse
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import platform
import time
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODULE = "research.cell_rsi_continuation_20261229.recurrent_protection_v1.test_reference"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def qualify(output):
    start = time.perf_counter()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((HERE/"SOURCE_FREEZE_V1.json").read_text())
    before = {entry["path"]: digest(ROOT/entry["path"]) for entry in manifest["files"]}
    expected = {entry["path"]: entry["sha256"] for entry in manifest["files"]}
    if before != expected:
        raise ValueError("frozen source identity mismatch")
    import numpy
    import scipy
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    module = importlib.import_module(MODULE)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    if suite.countTestCases() != 12:
        raise ValueError("the frozen protocol requires exactly twelve tests")
    stream = io.StringIO()
    test_start = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    test_seconds = time.perf_counter()-test_start
    after = {entry["path"]: digest(ROOT/entry["path"]) for entry in manifest["files"]}
    passed = result.wasSuccessful() and result.testsRun == 12 and not result.skipped and before == after
    report = dict(schema="hepta.hcsn.recurrent-protection.qualify.v1", passed=passed,
                  tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                  skipped=len(result.skipped), source_manifest_sha256=digest(HERE/"SOURCE_FREEZE_V1.json"),
                  source_before=before, source_after=after, source_unchanged=before == after,
                  environment=dict(python=platform.python_version(), numpy=numpy.__version__,
                                   scipy=scipy.__version__, torch=torch.__version__,
                                   torch_threads=torch.get_num_threads(),
                                   torch_interop_threads=torch.get_num_interop_threads(),
                                   openblas_threads=os.environ.get("OPENBLAS_NUM_THREADS"),
                                   omp_threads=os.environ.get("OMP_NUM_THREADS")),
                  observations=module.OBSERVATIONS, counted_work=module.COUNTS,
                  timing_seconds=dict(tests=test_seconds, entry_through_report=time.perf_counter()-start),
                  timing_excludes="interpreter startup, final report/log writes, transport and publication",
                  training_updates=0, optimizer_steps=0, native_hia_calls=0,
                  production_adoption_established=False, unbounded_float_protection_established=False,
                  quality_improvement_claimed=False)
    (output/"test_log.txt").write_text(stream.getvalue())
    (output/"result.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    record = qualify(args.output)
    print(json.dumps({key: record[key] for key in ("passed", "tests_run", "failures", "errors", "skipped")}))
    raise SystemExit(0 if record["passed"] else 1)
