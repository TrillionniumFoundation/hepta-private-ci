"""CPU qualification of the exact checked-out HCSN numerical sources."""
import argparse
import hashlib
import importlib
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


def qualify(output, report, renewal_risk_only):
    report["stage"] = "input_preflight"
    report["input_preflight"] = preflight(ROOT)
    (output / "INPUT_PREFLIGHT.json").write_text(
        json.dumps(report["input_preflight"], indent=2) + "\n")
    if not report["input_preflight"]["passed"]:
        report["scope"] = "Input completeness rejected before numerical execution."
        return
    report["stage"] = "source_sha256"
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
    ]
    report["source_sha256"] = {}
    for relative in ["tools/hcsn/" + p for p in paths] + [
        "tools/parameter_field/observable_readout.py"
    ]:
        report["active_source"] = relative
        report["source_sha256"][relative] = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
    report.pop("active_source", None)
    if not renewal_risk_only:
        report["stage"] = "torch_long_duration"
        try:
            with (output / "torch.log").open("w", encoding="utf-8") as log:
                import numpy
                import scipy
                import torch
                import mpmath
                torch.set_num_threads(1)
                report["environment"] = {"numpy": numpy.__version__, "scipy": scipy.__version__,
                                         "torch": torch.__version__, "mpmath": mpmath.__version__,
                                         "cuda_available": torch.cuda.is_available()}
                module = importlib.import_module("tools.hcsn.direct_stem_20261227.test_long_duration")
                result = unittest.TextTestRunner(stream=log, verbosity=2).run(
                    unittest.defaultTestLoader.loadTestsFromModule(module))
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
        if renewal_risk_only and name != "renewal_risk":
            continue
        report["stage"] = name
        destination = output / (name + ".json")
        section = {"passed": False, "returncode": None, "result": None}
        report["sections"][name] = section
        try:
            with (output / (name + ".stdout")).open("wb") as stdout, (
                output / (name + ".stderr")
            ).open("wb") as stderr:
                process = subprocess.run([sys.executable, str(ROOT / "tools/hcsn" / relative),
                                          "--output", str(destination)],
                                         cwd=ROOT, stdout=stdout, stderr=stderr, timeout=180)
            section["returncode"] = process.returncode
            payload = json.loads(destination.read_text()) if destination.exists() else None
            if payload is not None:
                if not isinstance(payload, dict):
                    raise ValueError("Qualification result must be a JSON object")
                json.dumps(payload, allow_nan=False)
            section["result"] = payload
            passed = process.returncode == 0 and payload is not None
            if name in {"hx_renewal", "hx_opposed", "analytic_target", "renewal_risk", "positive_weight_q48"}:
                passed = passed and payload.get("all_checks_passed") is True
            if name == "theta_memory":
                expected_sources = {
                    filename: report["source_sha256"]["tools/hcsn/theta_memory_20261229/" + filename]
                    for filename in ("qualify.py", "memory.py")
                }
                passed = passed and theta_memory_qualification_passes(payload, expected_sources)
            if name == "analytic_target":
                passed = passed and payload.get("checked") == payload.get("passed") == 41
            if name == "renewal_risk":
                passed = passed and payload.get("checked") == payload.get("passed") == 1550
                input_binding_passed = payload is not None and receipt_matches(report["input_preflight"], payload)
                passed = passed and input_binding_passed
            if name == "positive_weight_q48":
                passed = passed and payload.get("checked") == payload.get("passed") == 195
            section["passed"] = bool(passed)
            if name == "renewal_risk":
                section["required_input_binding_passed"] = input_binding_passed
        except subprocess.TimeoutExpired:
            section.update(timed_out=True, error=traceback.format_exc())
        except Exception:
            section["error"] = traceback.format_exc()
    report["stage"] = "complete"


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
              "selection": "renewal_risk_only" if args.renewal_risk_only else "all",
              "scope": ("Renewal-risk-only numerical qualification; not full CPU qualification."
                        if args.renewal_risk_only else
                        "CPU source-level numerical and derivative qualification; no GPU, HIA, semantic quality, or training-speed claim.")}
    try:
        qualify(output, report, args.renewal_risk_only)
    except BaseException:
        report["orchestration_error"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter() - started
        report["all_sections_passed"] = (
            "orchestration_error" not in report
            and report.get("input_preflight", {}).get("passed") is True
            and bool(report["sections"])
            and all(s["passed"] for s in report["sections"].values())
        )
        try:
            summary = json.dumps(report, indent=2, allow_nan=False) + "\n"
            temporary = output / "SUMMARY.json.tmp"
            with temporary.open("w", encoding="utf-8") as stream:
                stream.write(summary)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(output / "SUMMARY.json")
        except Exception:
            if "orchestration_error" not in report:
                raise
            print("Failed to save SUMMARY.json; retaining original exception:", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
    print(json.dumps({k: report[k] for k in ["schema", "github_sha", "environment", "elapsed_seconds", "all_sections_passed"] if k in report}, indent=2))
    print(json.dumps({"sections": {k: {kk: vv for kk, vv in v.items() if kk != "result"} for k, v in report["sections"].items()}}, indent=2))
    if not report["all_sections_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
