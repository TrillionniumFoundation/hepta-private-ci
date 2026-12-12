"""Build the two frozen kernels without a Torch runtime dependency."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent


def main():
    started = time.perf_counter()
    if (HERE / "arrays.npz").exists() or (HERE / "build_results.json").exists():
        raise FileExistsError("Use a fresh copy; frozen outputs must not be overwritten")
    seal = json.loads((HERE / "SOURCE_SEAL.json").read_text())
    for name, digest in seal["files"].items():
        if hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source mismatch: {name}")
    spec = importlib.util.spec_from_file_location("normalized_flux_kernel", HERE / "flux_operator.py")
    flux = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(flux)
    critical = json.loads((HERE.parent / "phase_followup/results.json").read_text())["I_c"]
    physical = np.r_[.40+.02*np.arange(11), critical]
    excitation = (flux.REFERENCE_INPUT-physical)*flux.TOP/flux.DIFFUSION
    stress = np.array([-1e4, -1000., -100., -10., 0., 10., 100., 1000., 1e4])
    report = {"source_seal": seal, "environment": {"python": platform.python_version(),
              "numpy": np.__version__, "scipy": scipy.__version__, "device": "cpu"},
              "kernels": {}, "warnings": [], "torch_gates": "pending",
              "independent_reference_status": "not_yet_compared"}
    arrays = {"physical_input": physical, "excitation": excitation, "stress_excitation": stress}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for label, nodes in [("coarse", 32), ("fine", 64)]:
            kernel, metadata = flux.build_kernel(nodes)
            report["kernels"][label] = metadata
            for name, value in kernel.items():
                arrays[label+"_"+name] = value
            for suffix, inputs in [("grid", excitation), ("stress", stress)]:
                value, derivative = flux.numpy_forward(kernel, inputs)
                arrays[label+"_"+suffix+"_value"] = value
                arrays[label+"_"+suffix+"_derivative"] = derivative
                metadata[suffix+"_bound_pass"] = bool(np.isfinite(value).all() and np.isfinite(derivative).all()
                    and value.min() >= -1e-12 and value.max() <= 1+1e-12 and abs(derivative).max() <= .25+1e-12)
                metadata[suffix+"_maximum_absolute_derivative"] = float(abs(derivative).max())
        report["coarse_fine_maximum_absolute_difference"] = float(max(
            abs(arrays["coarse_grid_value"]-arrays["fine_grid_value"]).max(),
            abs(arrays["coarse_grid_derivative"]-arrays["fine_grid_derivative"]).max()))
        report["warnings"] = [str(item.message) for item in caught]
    np.savez_compressed(HERE / "arrays.npz", **arrays)
    report["arrays_sha256"] = hashlib.sha256((HERE / "arrays.npz").read_bytes()).hexdigest()
    report["wall_seconds_before_result_serialization"] = time.perf_counter()-started
    (HERE / "build_results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
