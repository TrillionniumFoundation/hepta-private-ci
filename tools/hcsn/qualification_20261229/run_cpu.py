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

from tools.hcsn.qualification_20261229.renewal_inputs import preflight, receipt_matches


ANALYTIC_INPUTS = (
    "theta_edit_selection_20261229/HOLDOUT_EVALUATION.started.json",
    "theta_edit_selection_20261229/PREREGISTRATION.json",
    "theta_edit_selection_20261229/PROTOCOL.json",
    "theta_edit_selection_20261229/README.md",
    "theta_edit_selection_20261229/RESULTS.local.json",
    "theta_edit_selection_20261229/SELECTION.lock.json",
    "theta_edit_selection_20261229/SELECTION.seal.json",
    "theta_edit_selection_20261229/qualify.py",
    "theta_memory_20261229/README.md",
    "theta_memory_20261229/RESULTS.local.json",
    "theta_memory_20261229/RESULTS.portable_v5.json",
    "theta_memory_20261229/memory.py",
    "theta_memory_20261229/qualify.py",
)


def bind_analytic_inputs(root, report):
    """Capture this checkout's required inputs even if the directory is sparse."""
    observed, missing = {}, []
    for name in ANALYTIC_INPUTS:
        try:
            data = (root / "tools/hcsn" / name).read_bytes()
        except OSError:
            missing.append(name)
        else:
            observed[name] = hashlib.sha256(data).hexdigest()
    report["analytic_preflight"] = {"observed_sha256": observed,
                                    "missing": missing, "passed": not missing}
    return not missing


def analytic_receipt_matches(preflight, result):
    if not preflight["passed"] or not isinstance(result, dict):
        return False
    return all(isinstance(result.get(key), dict) and
               all(result[key].get(name) == value
                   for name, value in preflight["observed_sha256"].items())
               for key in ("old_files_before_sha256", "old_files_after_sha256"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--renewal-risk-only", action="store_true",
                        help="Run only renewal-risk qualification; not full CPU qualification.")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {"schema": "hepta.hcsn.cpu-qualification.20261229.v4",
              "execution": "CPU", "github_sha": os.environ.get("GITHUB_SHA"),
              "python": platform.python_version(), "sections": {},
              "selection": "renewal_risk_only" if args.renewal_risk_only else "all"}
    report["input_preflight"] = preflight(ROOT)
    (output / "INPUT_PREFLIGHT.json").write_text(
        json.dumps(report["input_preflight"], indent=2) + "\n")
    if not report["input_preflight"]["passed"]:
        report["all_sections_passed"] = False
        report["elapsed_seconds"] = time.perf_counter() - started
        report["scope"] = "Input completeness rejected before numerical execution."
        (output / "SUMMARY.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        raise SystemExit(1)
    if not args.renewal_risk_only and not bind_analytic_inputs(ROOT, report):
        report["all_sections_passed"] = False
        report["elapsed_seconds"] = time.perf_counter() - started
        report["scope"] = "Missing analytic history before numerical execution."
        (output / "SUMMARY.json").write_text(json.dumps(report, indent=2) + "\n")
        raise SystemExit(1)
    paths = [
        "direct_stem_20261227/upstream/model.py",
        "direct_stem_20261227/upstream/config.py",
        "direct_stem_20261227/test_long_duration.py",
        "calibrated_operator_r11_20261031/numerics/kernel.py",
        "rollover_oracle_20261228/oracle.py",
        "hx_renewal_20261229/model.py", "hx_renewal_20261229/qualify.py",
        "theta_memory_20261229/memory.py", "theta_memory_20261229/qualify.py",
        "hx_readout_20261229/qualify.py", "qualification_20261229/run_cpu.py",
        "qualification_20261229/renewal_inputs.py",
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
    report["source_sha256"] = {
        "tools/hcsn/" + p: hashlib.sha256((ROOT / "tools/hcsn" / p).read_bytes()).hexdigest()
        for p in paths
    }
    api = ROOT / "tools/parameter_field/observable_readout.py"
    report["source_sha256"]["tools/parameter_field/observable_readout.py"] = hashlib.sha256(api.read_bytes()).hexdigest()
    if not args.renewal_risk_only:
        report["source_sha256"].update({
            "tools/hcsn/" + name: digest
            for name, digest in report["analytic_preflight"]["observed_sha256"].items()
        })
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
        if args.renewal_risk_only and name != "renewal_risk":
            continue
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
            passed = passed and payload.get("checked") == payload.get("passed") == 45
        if name == "analytic_target":
            passed = passed and payload.get("checked") == payload.get("passed") == 41
            analytic_bound = analytic_receipt_matches(report["analytic_preflight"], payload)
            passed = passed and analytic_bound
        if name == "renewal_risk":
            passed = passed and payload.get("checked") == payload.get("passed") == 1550
            input_binding_passed = payload is not None and receipt_matches(report["input_preflight"], payload)
            passed = passed and input_binding_passed
        if name == "positive_weight_q48":
            passed = passed and payload.get("checked") == payload.get("passed") == 195
        report["sections"][name] = {"passed": bool(passed), "returncode": process.returncode,
                                    "result": payload}
        if name == "analytic_target":
            report["sections"][name]["required_input_binding_passed"] = analytic_bound
        if name == "renewal_risk":
            report["sections"][name]["required_input_binding_passed"] = input_binding_passed
    report["elapsed_seconds"] = time.perf_counter() - started
    report["all_sections_passed"] = all(s["passed"] for s in report["sections"].values())
    report["scope"] = ("Renewal-risk-only numerical qualification; not full CPU qualification."
                       if args.renewal_risk_only else
                       "CPU source-level numerical and derivative qualification; no GPU, HIA, semantic quality, or training-speed claim.")
    (output / "SUMMARY.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ["schema", "github_sha", "environment", "elapsed_seconds", "all_sections_passed"] if k in report}, indent=2))
    print(json.dumps({"sections": {k: {kk: vv for kk, vv in v.items() if kk != "result"} for k, v in report["sections"].items()}}, indent=2))
    if not report["all_sections_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
