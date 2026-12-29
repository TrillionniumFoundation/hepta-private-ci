"""CPU qualification of the exact checked-out HCSN numerical sources."""
import argparse
import hashlib
import importlib
import io
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def theta_memory_qualification_passes(payload, expected_source_sha256):
    """Require this revision's complete controls from the checked-out sources."""
    if not isinstance(payload, dict):
        return False
    if (payload.get("schema") != "hepta.theta-positive-memory.qualification.v1"
            or payload.get("qualification_revision") != 6
            or payload.get("checked") != 48 or payload.get("passed") != 48
            or payload.get("source_sha256") != expected_source_sha256):
        return False
    checks = payload.get("checks")
    if not isinstance(checks, list) or len(checks) != 48:
        return False
    if any(not isinstance(row, dict) or row.get("passed") is not True
           or not isinstance(row.get("name"), str) for row in checks):
        return False
    names = {row["name"] for row in checks}
    required = {f"materialized_retention_dyadic_p{exponent}"
                for exponent in (43, 46, 49)}
    required.update(f"portable_materialized_retention_{kind}_pow2_{exponent}"
                    for kind in ("violation", "positive") for exponent in (40, 48, 50))
    return len(names) == 48 and required <= names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {"schema": "hepta.hcsn.cpu-qualification.20261229.v2",
              "execution": "CPU", "github_sha": os.environ.get("GITHUB_SHA"),
              "python": platform.python_version(), "sections": {}}
    paths = [
        "direct_stem_20261227/upstream/model.py",
        "direct_stem_20261227/upstream/config.py",
        "direct_stem_20261227/test_long_duration.py",
        "calibrated_operator_r11_20261031/numerics/kernel.py",
        "rollover_oracle_20261228/oracle.py",
        "hx_renewal_20261229/model.py", "hx_renewal_20261229/qualify.py",
        "theta_memory_20261229/memory.py", "theta_memory_20261229/qualify.py",
        "hx_readout_20261229/qualify.py", "qualification_20261229/run_cpu.py",
        "hx_opposed_20261229/model.py", "hx_opposed_20261229/qualify.py",
        "analytic_target_20261229/compiler.py", "analytic_target_20261229/qualify.py",
        "analytic_target_20261229/FROZEN_BANK.json",
        "theta_edit_selection_20261229/RESULTS.local.json",
    ]
    report["source_sha256"] = {
        "tools/hcsn/" + p: hashlib.sha256((ROOT / "tools/hcsn" / p).read_bytes()).hexdigest()
        for p in paths
    }
    api = ROOT / "tools/parameter_field/observable_readout.py"
    report["source_sha256"]["tools/parameter_field/observable_readout.py"] = hashlib.sha256(api.read_bytes()).hexdigest()
    try:
        import numpy
        import scipy
        import torch
        torch.set_num_threads(1)
        report["environment"] = {"numpy": numpy.__version__, "scipy": scipy.__version__,
                                 "torch": torch.__version__, "cuda_available": torch.cuda.is_available()}
        module = importlib.import_module("tools.hcsn.direct_stem_20261227.test_long_duration")
        log = io.StringIO()
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromModule(module))
        (output / "torch.log").write_text(log.getvalue())
        report["sections"]["torch_long_duration"] = {
            "passed": result.wasSuccessful() and result.testsRun == 4,
            "tests": result.testsRun, "failures": len(result.failures), "errors": len(result.errors)}
    except Exception:
        report["sections"]["torch_long_duration"] = {"passed": False, "error": traceback.format_exc()}
    for name, relative in [
        ("hx_renewal", "hx_renewal_20261229/qualify.py"),
        ("theta_memory", "theta_memory_20261229/qualify.py"),
        ("hx_readout", "hx_readout_20261229/qualify.py"),
        ("hx_opposed", "hx_opposed_20261229/qualify.py"),
        ("analytic_target", "analytic_target_20261229/qualify.py"),
    ]:
        destination = output / (name + ".json")
        process = subprocess.run([sys.executable, str(ROOT / "tools/hcsn" / relative),
                                  "--output", str(destination)],
                                 cwd=ROOT, capture_output=True, text=True, timeout=180)
        (output / (name + ".stdout")).write_text(process.stdout)
        (output / (name + ".stderr")).write_text(process.stderr)
        payload = json.loads(destination.read_text()) if destination.exists() else None
        passed = process.returncode == 0 and payload is not None
        if name in {"hx_renewal", "hx_opposed", "analytic_target"}:
            passed = passed and payload.get("all_checks_passed") is True
        if name == "theta_memory":
            expected_sources = {
                filename: report["source_sha256"]["tools/hcsn/theta_memory_20261229/" + filename]
                for filename in ("qualify.py", "memory.py")
            }
            passed = passed and theta_memory_qualification_passes(payload, expected_sources)
        if name == "analytic_target":
            passed = passed and payload.get("checked") == payload.get("passed") == 41
        report["sections"][name] = {"passed": bool(passed), "returncode": process.returncode,
                                    "result": payload}
    report["elapsed_seconds"] = time.perf_counter() - started
    report["all_sections_passed"] = all(s["passed"] for s in report["sections"].values())
    report["scope"] = "CPU source-level numerical and derivative qualification; no GPU, HIA, semantic quality, or training-speed claim."
    (output / "SUMMARY.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ["schema", "github_sha", "environment", "elapsed_seconds", "all_sections_passed"] if k in report}, indent=2))
    print(json.dumps({"sections": {k: {kk: vv for kk, vv in v.items() if kk != "result"} for k, v in report["sections"].items()}}, indent=2))
    if not report["all_sections_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
