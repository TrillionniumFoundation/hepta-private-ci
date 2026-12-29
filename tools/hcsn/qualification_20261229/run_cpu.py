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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {"schema": "hepta.hcsn.cpu-qualification.20261229.v3",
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
        "analytic_target_20261229/RESULTS.portable_v2.json",
        "renewal_risk_20261229/model.py", "renewal_risk_20261229/qualify.py",
        "renewal_risk_20261229/PROTOCOL.json", "renewal_risk_20261229/ORACLE_REVISION_V2.json",
        "positive_weight_q48_20261229/compiler.py", "positive_weight_q48_20261229/qualify.py",
        "positive_weight_q48_20261229/PROTOCOL.json",
        "theta_edit_selection_20261229/RESULTS.local.json",
        "theta_edit_selection_20261229/SELECTION.lock.json",
    ]
    # These are read by the renewal qualification, including baseline
    # material outside the Python package. Require the frozen input set.
    history = ROOT / "research/hcsn_rollover_theta_20261229"
    archived = [ROOT / "tools/hcsn/stochastic_renewal_20261229",
                history / "torch_qualification", history / "cloud_three_qualification",
                history / "cloud_analytic_portable"]
    frozen = [p for folder in archived for p in folder.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    frozen.append(history / "STOCHASTIC_RENEWAL_LIFT_ZH.md")
    expected = json.loads((Path(__file__).with_name("renewal_inputs.json")).read_bytes())

    def baseline():
        return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(frozen)}

    if baseline() != expected:
        raise ValueError("renewal qualification needs the pinned history")
    inputs = [ROOT / "tools/hcsn" / name for name in paths]
    inputs += [ROOT / "tools/parameter_field/observable_readout.py",
               Path(__file__).resolve().with_name("renewal_inputs.json")]
    report["source_sha256"] = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in inputs
    }
    report["source_sha256"].update(expected)
    try:
        import numpy
        import scipy
        import torch
        import mpmath
        torch.set_num_threads(1)
        report["environment"] = {"numpy": numpy.__version__, "scipy": scipy.__version__,
                                 "torch": torch.__version__, "mpmath": mpmath.__version__,
                                 "cuda_available": torch.cuda.is_available()}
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
        ("renewal_risk", "renewal_risk_20261229/qualify.py"),
        ("positive_weight_q48", "positive_weight_q48_20261229/qualify.py"),
    ]:
        destination = output / (name + ".json")
        process = subprocess.run([sys.executable, str(ROOT / "tools/hcsn" / relative),
                                  "--output", str(destination)],
                                 cwd=ROOT, capture_output=True, text=True, timeout=180)
        (output / (name + ".stdout")).write_text(process.stdout)
        (output / (name + ".stderr")).write_text(process.stderr)
        payload = json.loads(destination.read_text()) if destination.exists() else None
        passed = process.returncode == 0 and payload is not None
        if name in {"hx_renewal", "hx_opposed", "analytic_target", "renewal_risk", "positive_weight_q48"}:
            passed = passed and payload.get("all_checks_passed") is True
        if name == "theta_memory":
            passed = passed and payload.get("checked") == payload.get("passed") == 42
        if name == "analytic_target":
            passed = passed and payload.get("checked") == payload.get("passed") == 41
        if name == "renewal_risk":
            passed = passed and payload.get("checked") == payload.get("passed") == 1550
            passed = (passed and payload.get("frozen_before_sha256") == expected
                      and payload.get("frozen_after_sha256") == expected and baseline() == expected)
        if name == "positive_weight_q48":
            passed = passed and payload.get("checked") == payload.get("passed") == 195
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
