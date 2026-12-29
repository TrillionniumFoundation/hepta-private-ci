"""Bounded adapted Torch-only CPU qualification; no SciPy import or install."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parent
STARTED = time.perf_counter()
sys.dont_write_bytecode = True
report = {
    "schema": "hepta.hcsn.adapted-torch-cpu.20261229.v1",
    "started_at_utc": datetime.now(timezone.utc).isoformat(),
    "execution": "ROG pre-existing Python 3.12; CPU only",
    "scope": "Adapted source-bound verification, not unchanged execution of the original four unittest methods. No HX/theta/readout qualifier, GPU, HIA, semantic, or training-speed claim.",
    "checks": [],
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(name, operation):
    try:
        details = operation()
        report["checks"].append({"name": name, "passed": True, "detail": details})
    except Exception:
        report["checks"].append({"name": name, "passed": False,
                                 "error": traceback.format_exc()})


try:
    manifest = json.loads((ROOT / "MANIFEST.json").read_text())
    reference = json.loads((ROOT / "REFERENCE.json").read_text())
    assert digest(ROOT / "runner.py") == manifest["runner_sha256"]
    assert digest(ROOT / "REFERENCE.json") == manifest["reference_sha256"]
    assert manifest["source_commit"] == "1466940fc26191200410096cf40a2a9f9c02e963"
    assert reference["source_commit"] == manifest["source_commit"]
    assert reference["source_sha256"] == manifest["source_sha256"]
    actual_source_sha = {path: digest(ROOT / path)
                         for path in manifest["source_sha256"]}
    assert actual_source_sha == manifest["source_sha256"]
    assert sys.version_info[:2] == (3, 12)
    report.update(source_commit=manifest["source_commit"],
                  source_sha256=actual_source_sha,
                  reference_sha256=manifest["reference_sha256"],
                  runner_sha256=manifest["runner_sha256"],
                  manifest_sha256=digest(ROOT / "MANIFEST.json"))

    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(20261229)
    report["environment"] = {
        "python": platform.python_version(), "python_executable": sys.executable,
        "numpy": np.__version__, "torch": torch.__version__,
        "device_used": "cpu", "num_threads": torch.get_num_threads(),
        "scipy_imported": "scipy" in sys.modules,
    }
    model_file = ROOT / "tools/hcsn/direct_stem_20261227/upstream/model.py"
    sys.path.insert(0, str(model_file.parent))
    spec = importlib.util.spec_from_file_location("frozen_hcsn_model", model_file)
    model = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = model
    spec.loader.exec_module(model)
    assert model.CHANNEL_BIAS == .825 and model.BOUNDARY_RATE == .75

    def coefficients(point, lo, hi):
        values = model.affine_coefficients(point[0], point[1], lo, hi)
        return torch.stack([values[key] for key in reference["coefficient_order"]])

    def matrix_coefficients(point, lo, hi):
        drive, time_input = point
        duration = lo + (hi - lo) * torch.sigmoid(time_input)
        call, put, hit = model.channels(model.CHANNEL_BIAS - drive)
        zero, one = torch.zeros_like(drive), torch.ones_like(drive)
        generator = torch.stack((
            torch.stack((-model.BOUNDARY_RATE * one,
                         model.BOUNDARY_RATE * .25 * hit,
                         model.BOUNDARY_RATE * (3 * call + 9 * put) / 16)),
            torch.stack((zero, -(.5 + hit), .5 * one)),
            torch.stack((zero, zero, zero)),
        ))
        flow = torch.matrix_exp(generator * duration)
        return torch.stack((flow[0, 0], flow[0, 1], flow[0, 2],
                            flow[1, 1], flow[1, 2]))

    for dtype in (torch.float32, torch.float64):
        precision = "f32" if dtype == torch.float32 else "f64"
        tolerance = reference[precision + "_tolerance"]
        for row in reference["rows"]:
            def coefficient_case(row=row, dtype=dtype, tolerance=tolerance):
                point = torch.tensor([row["drive"], .2], dtype=dtype, device="cpu")
                actual = coefficients(point, row["duration"], row["duration"])
                golden = torch.tensor(row["coefficients_f64"], dtype=torch.float64)
                expected = golden.to(dtype)
                assert bool(torch.isfinite(actual).all())
                torch.testing.assert_close(actual, expected, **tolerance)
                torch.testing.assert_close(actual.double(), golden, **tolerance)
                db, g, rb, da, ra = actual
                for b0 in (0., 1.):
                    for a0 in (0., 1.):
                        state = torch.stack((db * b0 + g * a0 + rb,
                                             da * a0 + ra))
                        assert bool((state >= -tolerance["atol"]).all())
                        assert bool((state <= 1 + tolerance["atol"]).all())
                return {"drive": row["drive"], "duration": row["duration"],
                        "dtype": str(dtype), "tolerance": tolerance,
                        "maximum_absolute_error_to_f64": float((actual.double() - golden).abs().max()),
                        "maximum_reference_cast_error": float((expected.double() - golden).abs().max()),
                        "coefficients": actual.tolist(), "invariant_box_vertices_checked": 4}
            verify(f"coefficient_{precision}_dt_{row['duration']}_drive_{row['drive']}", coefficient_case)

    weights = torch.tensor([.3, -.7, 1.1, 2.3, -1.9], dtype=torch.float64)
    for case in reference["derivative_cases"]:
        for name, operation in (("jacobian", torch.autograd.functional.jacobian),
                                ("hessian", torch.autograd.functional.hessian)):
            def derivative_case(case=case, name=name, operation=operation):
                point = torch.tensor([case["drive"], .2], dtype=torch.float64,
                                     requires_grad=True)
                actual = lambda x: (coefficients(x, case["lo"], case["hi"]) * weights).sum()
                expected = lambda x: (matrix_coefficients(x, case["lo"], case["hi"]) * weights).sum()
                got, wanted = operation(actual, point), operation(expected, point)
                assert bool(torch.isfinite(got).all()) and bool(torch.isfinite(wanted).all())
                torch.testing.assert_close(got, wanted, **reference["jacobian_hessian_tolerance"])
                return {**case, "actual": got.tolist(), "reference": wanted.tolist(),
                        "maximum_absolute_error": float((got - wanted).abs().max()),
                        "tolerance": reference["jacobian_hessian_tolerance"],
                        "scope": "Declared weighted scalar of five coefficients; inputs are drive_pre,time_pre; full 2-vector Jacobian or 2x2 Hessian. Shared actual channel function; independent matrix exponential integration."}
            verify(f"{name}_drive_{case['drive']}_lo_{case['lo']}_hi_{case['hi']}", derivative_case)

    for name, operation in (("gradcheck", torch.autograd.gradcheck),
                            ("gradgradcheck", torch.autograd.gradgradcheck)):
        def finite_difference_case(operation=operation):
            point = torch.tensor([-4., .2], dtype=torch.float64, requires_grad=True)
            passed = operation(lambda x: coefficients(x, 800., 1200.), (point,),
                               **reference["gradcheck_tolerance"])
            assert passed
            return {"passed": bool(passed), "coefficient_count": 5,
                    "lo": 800., "hi": 1200., "tolerance": reference["gradcheck_tolerance"]}
        verify(name, finite_difference_case)

    for dtype in (torch.float32, torch.float64):
        def extreme_case(dtype=dtype):
            point = torch.tensor([-4., .2], dtype=dtype, requires_grad=True)
            value = lambda x: coefficients(x, 1e18, 1e20).sum()
            output = value(point)
            jacobian = torch.autograd.functional.jacobian(value, point)
            hessian = torch.autograd.functional.hessian(value, point)
            assert bool(torch.isfinite(output))
            assert bool(torch.isfinite(jacobian).all())
            assert bool(torch.isfinite(hessian).all())
            return {"dtype": str(dtype), "lo": 1e18, "hi": 1e20,
                    "value": float(output.detach()), "jacobian": jacobian.tolist(),
                    "hessian": hessian.tolist(), "criterion": "All entries finite; this is not an extreme-time matrix-exponential accuracy comparison."}
        verify("extreme_representable_duration_" + str(dtype), extreme_case)

    def comparator_negative_control():
        golden = torch.tensor(reference["rows"][0]["coefficients_f64"], dtype=torch.float64)
        changed = golden.clone()
        changed[0] += .01
        rejected = False
        try:
            torch.testing.assert_close(changed, golden, **reference["f64_tolerance"])
        except AssertionError:
            rejected = True
        assert rejected
        return {"injected_coefficient_error": .01, "comparison_rejected": rejected,
                "tolerance": reference["f64_tolerance"]}
    verify("comparison_rejects_deliberate_error", comparator_negative_control)
    assert "scipy" not in sys.modules
    assert {path: digest(ROOT / path) for path in actual_source_sha} == actual_source_sha
    assert digest(ROOT / "runner.py") == manifest["runner_sha256"]
    assert digest(ROOT / "REFERENCE.json") == manifest["reference_sha256"]
    report["source_files_unchanged_after_execution"] = True
except Exception:
    report["setup_or_finalization_error"] = traceback.format_exc()

report["checked"] = len(report["checks"])
report["passed"] = sum(row["passed"] for row in report["checks"])
report["failed"] = report["checked"] - report["passed"]
report["expected_checks"] = 49
report["all_checks_passed"] = ("setup_or_finalization_error" not in report
                               and report["checked"] == report["passed"] == 49)
report["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
report["elapsed_seconds"] = time.perf_counter() - STARTED
payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
with (ROOT / "RESULTS.json").open("x") as handle:
    handle.write(payload)
print(payload, end="", flush=True)
raise SystemExit(0 if report["all_checks_passed"] else 1)
