"""One frozen positive LP table compression, with descriptive CPU costs."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import scipy
from scipy.optimize import linprog


HERE = Path(__file__).resolve().parent
ANCHORS = np.array([-40., -31., -22., -13., -4., 0., 9., 18., 27.])
INPUT_SHA = "36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0"


def main():
    started = time.perf_counter()
    seal = json.loads((HERE/"SOURCE_SEAL.json").read_text())
    for relative, expected in seal["sha256"].items():
        if hashlib.sha256((HERE/relative).read_bytes()).hexdigest() != expected:
            raise ArithmeticError("frozen source mismatch: "+relative)
    input_path = HERE.parent/"normalized_flux"/"arrays.npz"
    if hashlib.sha256(input_path.read_bytes()).hexdigest() != INPUT_SHA:
        raise ArithmeticError("original kernel identity mismatch")
    raw = np.load(input_path, allow_pickle=False)
    original = {key:raw["fine_"+key].copy() for key in ["log_weights", "slopes", "features"]}
    q, features = original["slopes"][1:], original["features"][1:]
    if len(q) != 256 or np.any(q <= 0) or np.any(q > 1):
        raise ArithmeticError("wrong positive active support")
    if np.any(original["features"] < 0) or np.any(original["features"] > 1):
        raise ArithmeticError("feature bounds fail")
    if not (original["slopes"][0] == 0 and np.array_equal(original["features"][0], [1., 0., 0.])):
        raise ArithmeticError("wrong refractory atom")
    rows = []
    for u in ANCHORS:
        logits = original["log_weights"][1:]-u*q
        weight = np.exp(logits-logits.max())
        for f in [np.ones_like(q), features[:, 1], features[:, 2]]:
            for k in [0, 1]:
                contribution = weight*f*(q if k else 1.)
                if contribution.sum() <= 0:
                    raise ArithmeticError("zero normalized moment")
                rows.append(contribution/contribution.sum())
    matrix = np.array(rows)
    spec = importlib.util.spec_from_file_location("frozen_flux", HERE.parent/"normalized_flux"/"flux_operator.py")
    flux = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(flux)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        lp_started = time.perf_counter()
        fit = linprog(np.ones(len(q)), A_eq=matrix, b_eq=np.ones(len(matrix)),
                      bounds=(0., None), method="highs-ds",
                      options={"presolve": True, "primal_feasibility_tolerance": 1e-9,
                               "dual_feasibility_tolerance": 1e-9, "time_limit": 30.})
        lp_seconds = time.perf_counter()-lp_started
        eta = np.array([]) if fit.x is None else np.asarray(fit.x, dtype=np.float64)
        positivity = bool(len(eta) == 256 and np.all(np.isfinite(eta)) and np.all(eta >= 0))
        arrays = {"anchors": ANCHORS, "normalized_moments": matrix, "eta": eta}
        arrays.update({"original_"+k:v for k,v in original.items()})
        report = {"environment": {"python":platform.python_version(), "numpy":np.__version__,
                                  "scipy":scipy.__version__, "device":"cpu", "dtype":"float64"},
                  "input_sha256":INPUT_SHA, "source_seal":seal, "training_steps":0,
                  "solver":{"status":int(fit.status), "success":bool(fit.success),
                            "message":str(fit.message), "iterations":int(fit.nit),
                            "wall_seconds":lp_seconds,
                            "objective":None if fit.fun is None else float(fit.fun)},
                  "construction_gates":{"solver_success":bool(fit.success), "strict_nonnegative_eta":positivity},
                  "interval_certificate":"pending separate frozen verifier", "timing":[]}
        if fit.success and positivity:
            selected = np.flatnonzero(eta > 0)
            compressed = {
                "log_weights":np.r_[original["log_weights"][0],
                                    original["log_weights"][1:][selected]+np.log(eta[selected])],
                "slopes":np.r_[original["slopes"][0], q[selected]],
                "features":np.vstack([original["features"][0], features[selected]])}
            arrays["selected_original_indices"] = np.r_[0, selected+1]
            arrays.update({"compressed_"+k:v for k,v in compressed.items()})
            report["total_atoms"] = len(compressed["slopes"])
            report["eta_maximum"] = float(eta.max())
            report["moment_maximum_absolute_residual"] = float(np.max(abs(matrix@eta-1)))
            finite = all(np.all(np.isfinite(v)) for v in compressed.values())
            report["construction_gates"].update({"finite_tables":bool(finite), "at_most55_atoms":len(compressed["slopes"]) <= 55})
            if finite:
                grid = np.linspace(-40., 27., 6701)
                arrays["float_diagnostic_grid"] = grid
                values, derivatives = [], []
                for name, kernel in [("original", original), ("compressed", compressed)]:
                    value, derivative = flux.numpy_forward(kernel, grid)
                    arrays[name+"_diagnostic_value"] = value
                    arrays[name+"_diagnostic_derivative"] = derivative
                    values.append(value)
                    derivatives.append(derivative)
                report["float_node_maximum_value_difference"] = float(np.max(abs(values[0]-values[1])))
                report["float_node_maximum_derivative_difference"] = float(np.max(abs(derivatives[0]-derivatives[1])))
                for batch in [1, 4096]:
                    u = np.array([0.]) if batch == 1 else np.linspace(-40., 27., batch)
                    kernels = [original, compressed]
                    for kernel in kernels:
                        for _ in range(3):
                            flux.numpy_forward(kernel, u)
                    timings = np.zeros((20, 2))
                    checksums = np.zeros((20, 2))
                    for repeat in range(20):
                        for index in ([0, 1] if repeat % 2 == 0 else [1, 0]):
                            begin = time.perf_counter()
                            value, derivative = flux.numpy_forward(kernels[index], u)
                            timings[repeat, index] = time.perf_counter()-begin
                            checksums[repeat, index] = float(value.sum()+derivative.sum())
                    arrays[f"batch{batch}_times_original_compressed"] = timings
                    arrays[f"batch{batch}_checksums"] = checksums
                    ratio = timings[:, 0]/timings[:, 1]
                    report["timing"].append({"batch":batch,
                        "median_seconds_original_compressed":np.median(timings, axis=0).tolist(),
                        "min_seconds_original_compressed":timings.min(axis=0).tolist(),
                        "max_seconds_original_compressed":timings.max(axis=0).tolist(),
                        "paired_original_over_compressed_median":float(np.median(ratio)),
                        "paired_ratio_range":[float(ratio.min()),float(ratio.max())]})
    np.savez_compressed(HERE/"arrays.npz", **arrays)
    payload = (HERE/"arrays.npz").read_bytes()
    report.update({"arrays_bytes":len(payload), "arrays_sha256":hashlib.sha256(payload).hexdigest(),
                   "warnings":[str(w.message) for w in caught],
                   "all_construction_gates_pass":all(report["construction_gates"].values()),
                   "main_seconds_before_results_json":time.perf_counter()-started})
    (HERE/"results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:report.get(k) for k in ["construction_gates", "total_atoms",
                     "float_node_maximum_value_difference", "float_node_maximum_derivative_difference",
                     "main_seconds_before_results_json"]}, allow_nan=False))


if __name__ == "__main__":
    main()

