"""One frozen simultaneous space/time refinement; no fitting or new observations."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OUTPUT = Path(os.environ.get("HCSN_COMBINED_OUTPUT_DIR", str(HERE))).resolve()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    started = time.perf_counter()
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    for name, record in manifest.items():
        if hashlib.sha256((BASE / record["path"]).read_bytes()).hexdigest() != record["sha256"]:
            raise ArithmeticError(f"Frozen combined-refinement input changed: {name}")
    # The existing refinement imports its sibling under the name 'study'.
    prior = load("study", BASE / "hx_reset_transient/study.py")
    refinement = load("fixed_compact_grid", BASE / "hx_reset_transient/refinement.py")
    bridge, legacy, weights, names, _ = prior.inputs()
    archive = np.load(BASE / "hx_reset_transient/refinement_arrays.npz")
    if not np.array_equal(archive["weights"], weights):
        raise ArithmeticError("Frozen weights differ")
    cell, _ = bridge.smooth_contract(.6, premium=.08)
    grid = refinement.compact_grid(bridge, 2080, 1.3, cell)
    fine = prior.propagate(grid, weights, .00015625, legacy, bridge.prices(cell, 0.))
    coarse = {"joint": archive["reference_joint"], "price": archive["reference_price"],
              "count": archive["reference_count"]}
    comparison = prior.discrepancy(coarse, fine)
    first_time_relative = np.abs(coarse["count"][0] - fine["count"][0]) / fine["count"][0]
    checks = {"combined_t1_count_difference": float(first_time_relative.max()) <= .01,
              "mass": fine["record"]["mass_max_error"] < 1e-9,
              "positivity": min(fine["record"]["minimum_active_or_event_mass"], fine["record"]["minimum_refractory_mass"]) >= -1e-13,
              "projected_mass": fine["record"]["projected_mass_max_error"] < 1e-9}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUTPUT / "checkpoints.npz", weights=weights, names=np.array(names), times=prior.TIMES,
                        coarse_joint=coarse["joint"], coarse_price=coarse["price"], coarse_count=coarse["count"],
                        fine_joint=fine["joint"], fine_price=fine["price"], fine_count=fine["count"])
    result = {"kind": "one additional combined successive-mesh count refinement; no new fitting",
              "source_manifest": manifest, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "coarse_mesh": {"points": 1040, "top": 1.3, "dt": .0003125, "reused_from_frozen_archive": True},
              "fine_mesh": fine["record"], "times": prior.TIMES.tolist(), "models": names,
              "coarse_expected_count_by_time_model": coarse["count"].tolist(),
              "fine_expected_count_by_time_model": fine["count"].tolist(),
              "combined_relative_count_difference_at_t1": first_time_relative.tolist(),
              "maximum_combined_relative_count_difference_at_t1": float(first_time_relative.max()),
              "all_time_comparison": comparison, "checks": {k: bool(v) for k, v in checks.items()},
              "all_checks_pass": bool(all(checks.values())),
              "checkpoints_sha256": hashlib.sha256((OUTPUT / "checkpoints.npz").read_bytes()).hexdigest(),
              "elapsed_seconds": time.perf_counter() - started,
              "limitations": ["Successive combined-mesh difference, not a bound relative to the continuous diffusion solution.",
                              "Earlier primary failures and the earlier 1.66985% combined difference remain recorded.",
                              "No new statistical fitting, biological validation, or architecture-performance conclusion."]}
    (OUTPUT / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_checks_pass": result["all_checks_pass"],
                      "maximum_combined_relative_count_difference_at_t1": result["maximum_combined_relative_count_difference_at_t1"],
                      "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
