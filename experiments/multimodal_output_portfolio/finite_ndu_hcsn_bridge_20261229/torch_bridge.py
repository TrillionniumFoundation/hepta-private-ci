"""Run pinned actual HCSN flow, then solve unknown NDU from its output table."""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback
import types

import numpy as np

from .finite_control import Profile, analytic_output_table, solve, evaluate_policy

UPSTREAM_COMMIT = "1466940fc26191200410096cf40a2a9f9c02e963"
PINS = {"model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
        "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e"}


def load_flow(directory):
    for name, digest in PINS.items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest() != digest:
            raise ValueError("upstream source pin mismatch: "+name)
    package_name = "_hepta_finite_ndu_flow_1466940"
    package = types.ModuleType(package_name); package.__path__ = [str(directory.resolve())]
    sys.modules[package_name] = package
    spec = importlib.util.spec_from_file_location(package_name+".model", directory/"model.py")
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def actual_table(model, p):
    import torch

    def execute(service, mode="sequential"):
        drive = torch.full_like(service, .825); clock = torch.zeros_like(service)
        coefficients = model.affine_coefficients(drive, clock, .05*service, .8*service)
        b0 = torch.full((len(service), 1), .25, dtype=torch.float64)
        a0 = torch.full_like(b0, 4/9)
        return model.renewal_scan(coefficients, (b0, a0), mode)

    single = p.budget*torch.arange(p.units+1, dtype=torch.float64)[:, None, None]/p.units
    boundary, ready = execute(single)
    boundary = boundary[:, 0, 0]; calibration = boundary[-1]-.25
    table = ((boundary-.25)/calibration).numpy()
    pairs = np.asarray([(i, j) for i in range(p.units+1) for j in range(p.units-i+1)])
    service = p.budget*torch.tensor(pairs, dtype=torch.float64)[:, :, None]/p.units
    staged, staged_ready = execute(service); parallel, _ = execute(service, "parallel")
    target = boundary[torch.tensor(pairs.sum(axis=1))]
    semigroup_error = float((staged[:, -1, 0]-target).abs().max())
    parallel_error = float((parallel-staged).abs().max())
    reference_error = float(abs(table-analytic_output_table(p)).max())
    ready_error = max(float((ready-4/9).abs().max()), float((staged_ready-4/9).abs().max()))
    assert max(semigroup_error, parallel_error, ready_error) < 2e-13 and reference_error < 2e-12
    return table, {"coordinate_split_pairs": len(pairs), "semigroup_boundary_error": semigroup_error,
        "parallel_scan_error": parallel_error, "ready_equilibrium_error": ready_error,
        "analytic_output_table_error": reference_error, "fixed_calibration": float(calibration)}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--upstream-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True); args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False); source = Path(__file__).parent
    report = {"schema": "hepta.finite-ndu-hcsn-torch-bridge.v1", "all_passed": False,
        "upstream_commit": UPSTREAM_COMMIT, "upstream_sha256": PINS, "trained_parameters": 0,
        "actual_operator": "pinned affine_coefficients and renewal_scan",
        "source_sha256": {n: hashlib.sha256((source/n).read_bytes()).hexdigest()
            for n in ("__init__.py", "finite_control.py", "torch_bridge.py", "THEORY_ZH.md")}}
    started = time.perf_counter(); arrays = {}; rows = []
    try:
        import torch
        torch.set_num_threads(1); report["torch"] = torch.__version__
        model = load_flow(args.upstream_dir)
        for units, budget in ((4, .25), (8, 1), (12, 1), (12, 2), (24, 1)):
            p = Profile(units=units, budget=budget); table, flow = actual_table(model, p)
            actual, analytic = solve(p, table), solve(p)
            value_error = float(abs(actual["root_values"]-analytic["root_values"]).max())
            z_error = float(abs(actual["root_z"]-analytic["root_z"]).max())
            replay = evaluate_policy(p, actual["early_counts"], actual["late_final_counts"], table)
            assert max(value_error, z_error, abs(replay["value"]-actual["value"])) < 5e-11
            key = f"k{units}_b{budget}"
            arrays[key+"_actual_table"] = table; arrays[key+"_root_values"] = actual["root_values"]
            arrays[key+"_root_z"] = actual["root_z"]
            rows.append({"profile": asdict(p), "flow": flow, "value": actual["value"],
                "early_counts": actual["early_counts"].tolist(), "late_final_counts": actual["late_final_counts"].tolist(),
                "all_action_value_error_vs_analytic_flow": value_error, "all_action_z_error": z_error,
                "fixed_policy_replay_error": abs(replay["value"]-actual["value"]), "diagnostics": actual["diagnostics"]})
        report["cases"] = rows; report["all_passed"] = True
        np.savez_compressed(args.output_dir/"TORCH_FLOW_CONTROL.npz", **arrays)
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"TORCH_QUALIFICATION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_passed": True, "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
