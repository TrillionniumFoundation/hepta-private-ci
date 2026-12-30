"""One frozen CPU qualification; time-discretization errors are diagnostics."""

import argparse
from contextlib import contextmanager
from functools import partial
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import time

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()

import numpy as np
import scipy
import torch
from tools.hcsn.renewal_boundary_20261230 import reference as frozen_reference
from . import cases, operator, reference, rejections

HERE = Path(__file__).resolve().parent
P = json.loads((HERE / "PROTOCOL.json").read_text())
EXTRA_PREFIXES = ("autograd", "inverse_gaussian_grid", "inverse_gaussian_density",
                  "continuous_renewal", "continuous_first_passage", "diagnostic_matmul")


def counted(counts, prefix, function, *args, **kwargs):
    counts[prefix + "_attempts"] += 1
    value = function(*args, **kwargs)
    counts[prefix + "_completed"] += 1
    return value


@contextmanager
def count_continuous_reference(counts):
    originals = {"renewal": frozen_reference.renewal,
                 "first_passage": frozen_reference.first_passage}
    try:
        for name, prefix in (("renewal", "continuous_renewal"),
                             ("first_passage", "continuous_first_passage")):
            setattr(frozen_reference, name, partial(counted, counts, prefix, originals[name]))
        yield
    finally:
        for name, function in originals.items():
            setattr(frozen_reference, name, function)


def safe(value):
    if isinstance(value, np.generic):
        return safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": "nan" if math.isnan(value) else ("+inf" if value > 0 else "-inf")}
    if isinstance(value, dict):
        return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(item) for item in value]
    return value


def summary(array):
    a = np.asarray(array, dtype="<f8", order="C")
    raw = a.tobytes(order="C")
    finite = bool(np.isfinite(a).all())
    return {"shape": list(a.shape), "elements": int(a.size), "bytes": len(raw),
            "encoding": "little-endian IEEE754 binary64, C row-major",
            "sha256": hashlib.sha256(raw).hexdigest(), "all_finite": finite,
            "min": float(a.min()) if finite and a.size else None,
            "max": float(a.max()) if finite and a.size else None}


def difference(observed, expected):
    a, b = np.asarray(observed, dtype=np.float64), np.asarray(expected, dtype=np.float64)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        return {"finite_and_same_shape": False, "scaled_max": float("inf"),
                "absolute_max": float("inf"), "coordinate": None}
    delta = np.asarray(np.abs(a-b))
    scale = np.asarray(np.maximum(1.0, np.maximum(np.abs(a), np.abs(b))))
    errors = np.asarray(delta/scale)
    flat = int(np.argmax(errors))
    coordinate = list(np.unravel_index(flat, a.shape)) if a.shape else []
    return {"finite_and_same_shape": True, "scaled_max": float(errors.flat[flat]),
            "absolute_max": float(delta.max()), "coordinate": [int(v) for v in coordinate],
            "observed_at_scaled_max": float(a.flat[flat]),
            "reference_at_scaled_max": float(b.flat[flat]),
            "absolute_at_scaled_max": float(delta.flat[flat]),
            "scale_at_scaled_max": float(scale.flat[flat])}


def scale_gauge(parameters, gradient):
    products = [float(p)*float(g) for p, g in zip(parameters, gradient)]
    if not all(math.isfinite(value) for value in products):
        return {"products": products, "residual": None, "scale": None,
                "scaled_error": float("inf"), "scope": "nonfinite gradient"}
    residual = math.fsum(products)
    scale = max(1.0, math.fsum(abs(value) for value in products))
    return {"products": products, "residual": residual, "scale": scale,
            "scaled_error": abs(residual)/scale}


def inverse_gaussian_node(x, sigma, a, t):
    return x/(sigma*math.sqrt(2.0*math.pi*t**3))*math.exp(
        -(x+a*t)**2/(2.0*sigma*sigma*t))


def inverse_gaussian_grid(x, sigma, a, grid, counts):
    return np.asarray([0.0] + [counted(counts, "inverse_gaussian_density",
                                      inverse_gaussian_node, x, sigma, a, float(t))
                               for t in grid[1:]], dtype=np.float64)


def continuous_target(spec, cache):
    family = spec["family"]
    if family not in cache:
        x, sigma, a, _ = spec["parameters"]
        try:
            result = frozen_reference.renewal(x, a, sigma, cases.REFRACTORY,
                                              cases.TIME_HORIZON)
            cache[family] = {"status": "completed", "parameters": result["parameters"],
                "values": {"M": result["M"], "JT": result["j"], "F1": result["F1"]},
                "gradients": {key: [result[field][p] for p in ("x", "sigma", "mu")]
                    for key, field in (("M", "gradient"), ("JT", "j_gradient"),
                                       ("F1", "F1_gradient"))},
                "gradient_order": ["x", "sigma", "a"],
                "term_count": result["term_count"], "active_terms": result["active_terms"],
                "scope": "Independent continuous constant-drift reference; b derivative is absent."}
        except Exception as exc:
            cache[family] = {"status": "failed", "exception": type(exc).__name__,
                             "message": str(exc), "not_retried": True}
    return cache[family]


def as_arrays(result, is_torch):
    return {key: (result[key].detach().cpu().numpy() if is_torch else np.asarray(result[key]))
            for key in ("t", "F", "J", "G", "K", "A")}


def run_case(spec, row, check, core_counts, ref_counts, counts, cache):
    label, N = spec["name"], spec["N"]
    m, h = N+1, cases.TIME_HORIZON/N
    tensors = tuple(torch.tensor(v, dtype=torch.float64, requires_grad=True)
                    for v in spec["parameters"])
    phases = row["phase_cost"] = {}
    start, cpu = time.perf_counter(), time.process_time()
    actual = operator.evaluate(*tensors, N, counters=core_counts)
    phases["torch_forward"] = {"wall_seconds": time.perf_counter()-start,
                               "cpu_seconds": time.process_time()-cpu}
    start, cpu = time.perf_counter(), time.process_time()
    expected = reference.evaluate(*spec["parameters"], N, counters=ref_counts)
    phases["analytic_reference"] = {"wall_seconds": time.perf_counter()-start,
                                     "cpu_seconds": time.process_time()-cpu}
    a, b = as_arrays(actual, True), as_arrays(expected, False)
    shapes = all(z["F"].shape == (m, m) and z["J"].shape == (m,)
                 and z["t"].shape == (m,) and all(z[k].shape == (m, m) for k in ("G", "K", "A"))
                 for z in (a, b))
    shapes = (shapes and np.shape(expected["dF"]) == (4, m, m)
              and np.shape(expected["dJ"]) == (4, m)
              and all(np.shape(expected["d"+key]) == (4,) for key in cases.OUTPUT_ORDER))
    check("output_shapes", shapes, label)
    if not shapes:
        raise ArithmeticError("output shapes differ from the frozen layout")
    grid = np.arange(m, dtype=np.float64)*h
    check("fixed_grid_metadata", all(np.array_equal(z["t"], grid) for z in (a, b))
          and all(out["N"] == N and out["T"] == 2.0 and out["r"] == 0.25
                  and out["h"] == h and out["reset_steps"] == N//8
                  for out in (actual, expected)), label)
    check("execution_profile_and_original_parameter_graph",
          all(actual[k].dtype == torch.float64 and actual[k].device.type == "cpu"
              and actual[k].layout == torch.strided for k in ("t", "F", "J", "G", "K", "A", "M", "JT", "F1"))
          and all(actual[k].requires_grad for k in cases.OUTPUT_ORDER)
          and all(v.dtype == np.float64 for v in b.values())
          and all(np.asarray(expected[k]).dtype == np.float64 for k in ("dF", "dJ", "dM", "dJT", "dF1"))
          and tuple(actual["parameter_order"]) == tuple(expected["parameter_order"]) == cases.PARAMETER_ORDER, label)
    row["matrix_summaries"] = {backend: {"F": summary(z["F"])}
                               for backend, z in (("torch", a), ("reference", b))}
    row["reference_dF_summary"] = summary(expected["dF"])
    row["trajectories"] = {"t": grid.tolist(), "torch_f0": a["F"][:, 0].tolist(),
        "reference_f0": b["F"][:, 0].tolist(), "torch_J": a["J"].tolist(),
        "reference_J": b["J"].tolist()}
    values = {backend: {key: float(out[key].detach()) if backend == "torch" else float(out[key])
                        for key in cases.OUTPUT_ORDER}
              for backend, out in (("torch", actual), ("reference", expected))}
    row["values"] = values
    finite = (all(np.isfinite(v).all() for z in (a, b) for v in z.values())
              and all(math.isfinite(v) for z in values.values() for v in z.values())
              and np.isfinite(expected["dF"]).all() and np.isfinite(expected["dJ"]).all()
              and all(np.isfinite(expected["d"+key]).all() for key in cases.OUTPUT_ORDER))
    check("finite_forward_and_reference_arrays", finite, label)
    if not finite:
        raise ArithmeticError("nonfinite forward/reference output; raw available arrays retained")
    check("upper_triangle_including_diagonal_zero",
          all(np.count_nonzero(np.triu(z["F"])) == 0 for z in (a, b)), label)
    check("initial_density_zero", all(z["J"][0] == 0.0 and z["F"][0, 0] == 0.0
                                       for z in (a, b)), label)
    check("first_passage_nonnegative", all(z["F"].min() >= 0.0 for z in (a, b)), label)
    check("renewal_flux_nonnegative", all(z["J"].min() >= 0.0 for z in (a, b)), label)
    check("F1_probability_bounds", all(0.0 <= z["F1"] <= 1.0 for z in values.values()), label)
    check("M_count_bounds", all(0.0 <= z["M"] <= 8.0 for z in values.values()), label)
    check("M_at_least_F1", all(z["M"] >= z["F1"] for z in values.values()), label)
    comparisons = row["discrete_comparisons"] = {
        "F": difference(a["F"], b["F"]), "J": difference(a["J"], b["J"])}
    for key in ("F", "J"):
        check(key+"_complete_array_discrete_match",
              comparisons[key]["scaled_max"] <= P["discrete_scaled_tolerance"], label)
    residuals = row["residuals"] = {}
    for backend, z in (("torch", a), ("reference", b)):
        residuals[backend] = {
            "F": difference(z["F"], z["G"]+counted(counts, "diagnostic_matmul", np.matmul, z["K"], z["F"])),
            "J": difference(z["J"], z["F"][:, 0]+counted(counts, "diagnostic_matmul", np.matmul, z["A"], z["J"]))}
        for key in ("F", "J"):
            check(backend+"_"+key+"_discrete_residual",
                  residuals[backend][key]["scaled_max"] <= P["residual_scaled_tolerance"], label)
    gradients = row["gradients"] = {}
    for index, key in enumerate(cases.OUTPUT_ORDER):
        comparisons[key] = difference(values["torch"][key], values["reference"][key])
        check(key+"_readout_discrete_match",
              comparisons[key]["scaled_max"] <= P["discrete_scaled_tolerance"], label)
        start, cpu = time.perf_counter(), time.process_time()
        gradient = counted(counts, "autograd", torch.autograd.grad, actual[key], tensors,
                           retain_graph=index < len(cases.OUTPUT_ORDER)-1)
        phases[key+"_backward"] = {"wall_seconds": time.perf_counter()-start,
                                    "cpu_seconds": time.process_time()-cpu}
        grad = np.asarray([float(v.detach()) for v in gradient], dtype=np.float64)
        ref_grad = np.asarray(expected["d"+key], dtype=np.float64)
        comparison = difference(grad, ref_grad)
        if comparison["coordinate"] is not None:
            comparison["parameter"] = cases.PARAMETER_ORDER[comparison["coordinate"][0]]
        gradients[key] = {"torch": grad.tolist(), "reference": ref_grad.tolist(),
                          "parameter_order": list(cases.PARAMETER_ORDER), "comparison": comparison}
        check(key+"_gradient_finite", bool(np.isfinite(grad).all()), label)
        check(key+"_gradient_discrete_match",
              comparison["scaled_max"] <= P["gradient_scaled_tolerance"], label)
        gauges = gradients[key]["scale_gauge"] = {}
        for backend, vector in (("torch", grad), ("reference", ref_grad)):
            gauges[backend] = scale_gauge(spec["parameters"], vector)
            check(key+"_"+backend+"_scale_gauge",
                  gauges[backend]["scaled_error"] <= P["scale_gauge_scaled_tolerance"], label)
    if spec["constant_drift"]:
        x, sigma, drift, _ = spec["parameters"]
        ig = counted(counts, "inverse_gaussian_grid", inverse_gaussian_grid,
                     x, sigma, drift, grid, counts)
        lag = np.arange(m)[:, None]-np.arange(m)[None, :]
        ig_matrix = ig[np.maximum(lag, 0)]
        targets = continuous_target(spec, cache)
        diagnostic = row["continuous_diagnostics"] = {
            "scope": "b=0 node identity is gated; integrated/renewal discretization errors are diagnostics only.",
            "inverse_gaussian_f0": ig.tolist(),
            "inverse_gaussian_matrix_summary": summary(ig_matrix),
            "inverse_gaussian_node_difference": difference(a["F"], ig_matrix),
            "continuous_target_family": spec["family"], "target_status": targets["status"]}
        check("constant_first_passage_nodes_match_inverse_gaussian",
              diagnostic["inverse_gaussian_node_difference"]["scaled_max"] <= P["constant_node_scaled_tolerance"], label)
        ok = np.isfinite(ig).all() and targets["status"] == "completed"
        if targets["status"] == "completed":
            diagnostic["readout_differences"] = {key: difference(values["torch"][key], targets["values"][key])
                                                 for key in cases.OUTPUT_ORDER}
            diagnostic["gradient_differences"] = {
                key: difference(gradients[key]["torch"][:3], targets["gradients"][key])
                for key in cases.OUTPUT_ORDER}
            ok = ok and all(math.isfinite(v) for v in targets["values"].values())
            ok = ok and all(math.isfinite(v) for vv in targets["gradients"].values() for v in vv)
        check("constant_continuous_diagnostics_finite", bool(ok), label)


def observed_order(coarse_error, fine_error):
    if not (math.isfinite(coarse_error) and math.isfinite(fine_error)):
        return {"value": None, "reason": "nonfinite difference"}
    if coarse_error <= 0.0 or fine_error <= 0.0:
        return {"value": None, "reason": "zero difference; logarithmic order undefined"}
    return {"value": math.log2(coarse_error)-math.log2(fine_error), "reason": "diagnostic only"}


def across_grids(rows, targets):
    output = []
    by_name = {row["name"]: row for row in rows}
    for family, _ in cases.FAMILIES:
        members = [by_name.get(f"{family}_N{N}") for N in cases.GRID_LEVELS]
        if any(row is None or any(key not in row.get("gradients", {}) for key in cases.OUTPUT_ORDER)
               for row in members):
            output.append({"family": family, "status": "incomplete_saved_cases"})
            continue
        item = {"family": family, "N": list(cases.GRID_LEVELS),
                "constant_drift": family in cases.CONSTANT_FAMILIES, "readouts": {}}
        for key in cases.OUTPUT_ORDER:
            values = [row["values"]["torch"][key] for row in members]
            changes = [abs(values[i+1]-values[i]) for i in range(3)]
            gradients = [np.asarray(row["gradients"][key]["torch"]) for row in members]
            grad_changes = [float(np.max(np.abs(gradients[i+1]-gradients[i]))) for i in range(3)]
            result = {"values": values, "successive_absolute_changes": changes,
                      "self_difference_orders": [observed_order(changes[i], changes[i+1]) for i in range(2)],
                      "gradient_successive_max_absolute_changes": grad_changes,
                      "gradient_self_difference_orders": [observed_order(grad_changes[i], grad_changes[i+1]) for i in range(2)]}
            coordinates = result["gradient_coordinates"] = {}
            for coordinate, parameter in enumerate(cases.PARAMETER_ORDER):
                seq = [float(g[coordinate]) for g in gradients]
                diffs = [abs(seq[i+1]-seq[i]) for i in range(3)]
                entry = {"values": seq, "successive_absolute_changes": diffs,
                         "self_difference_orders": [observed_order(diffs[i], diffs[i+1]) for i in range(2)]}
                if item["constant_drift"] and coordinate < 3 and targets.get(family, {}).get("status") == "completed":
                    target = targets[family]["gradients"][key][coordinate]
                    errs = [abs(value-target) for value in seq]
                    entry.update(continuous_reference=target, continuous_absolute_errors=errs,
                                 continuous_observed_orders=[observed_order(errs[i], errs[i+1]) for i in range(3)])
                coordinates[parameter] = entry
            if item["constant_drift"] and all("readout_differences" in row.get("continuous_diagnostics", {}) for row in members):
                errors = [row["continuous_diagnostics"]["readout_differences"][key]["absolute_max"] for row in members]
                grad_errors = [row["continuous_diagnostics"]["gradient_differences"][key]["absolute_max"] for row in members]
                result.update({"continuous_absolute_errors": errors,
                    "continuous_observed_orders": [observed_order(errors[i], errors[i+1]) for i in range(3)],
                    "continuous_x_sigma_a_gradient_max_errors": grad_errors,
                    "continuous_gradient_observed_orders": [observed_order(grad_errors[i], grad_errors[i+1]) for i in range(3)]})
            item["readouts"][key] = result
        item["scope"] = ("Independent continuous constant-drift comparison; observed orders are not a rigorous bound."
                         if item["constant_drift"] else
                         "Successive-grid changes only; no independent continuous variable-drift truth or error bound.")
        output.append(item)
    return output


def source_paths():
    names = ("operator.py", "reference.py", "cases.py", "rejections.py", "qualify.py", "README.md", "PROTOCOL.json")
    result = {name: HERE/name for name in names}
    result["frozen_renewal_reference.py"] = Path(frozen_reference.__file__)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("result output exists; provide a new path")
    torch.set_num_threads(1)
    paths = source_paths()
    sources = {name: path.read_bytes() for name, path in paths.items()}
    core_counts, ref_counts = operator.new_counters(), reference.new_counters()
    counts = {prefix+suffix: 0 for prefix in EXTRA_PREFIXES for suffix in ("_attempts", "_completed")}
    counts.update(model_training_calls=0, optimizer_updates=0, training_sample_reads=0, checkpoint_reads=0)
    records, rows, refused, cache = [], [], [], {}

    def check(name, passed, detail=""):
        records.append({"name": name, "passed": bool(passed), "detail": detail})

    try:
        identity = (set(P["source_sha256"]) == set(sources)-{"PROTOCOL.json"}
                    and all(hashlib.sha256(sources[name]).hexdigest() == digest
                            for name, digest in P["source_sha256"].items()))
        layout_ok = (cases.specs() == P["cases"] and P["parameter_order"] == list(cases.PARAMETER_ORDER)
                     and P["output_order"] == list(cases.OUTPUT_ORDER)
                     and P["T"] == cases.TIME_HORIZON and P["r"] == cases.REFRACTORY
                     and P["discrete_scaled_tolerance"] == P["gradient_scaled_tolerance"]
                     == P["residual_scaled_tolerance"] == P["constant_node_scaled_tolerance"]
                     == P["scale_gauge_scaled_tolerance"] == 2e-10)
        rejection_ok = [s[0] for s in rejections.OP_SPECS+rejections.REF_SPECS] == P["rejection_names"]
        check("frozen_source_identity", identity)
        check("predeclared_protocol_frozen", P["frozen"] is True)
        check("case_layout_matches_protocol", layout_ok)
        check("rejection_layout_matches_protocol", rejection_ok)
        if not identity or P["frozen"] is not True or not layout_ok or not rejection_ok:
            raise ValueError("source/protocol is not frozen or contract differs; no numerical evaluation")
        with count_continuous_reference(counts):
            for spec in cases.specs():
                row = dict(spec)
                rows.append(row)
                start, cpu, first = time.perf_counter(), time.process_time(), len(records)
                before = {"operator": dict(core_counts), "reference": dict(ref_counts), "qualification": dict(counts)}
                try:
                    run_case(spec, row, check, core_counts, ref_counts, counts, cache)
                    check("case_execution_completed", True, spec["name"])
                    row["status"] = "completed"
                except Exception as exc:
                    check("case_execution_completed", False, spec["name"])
                    row.update(status="exception", exception={"type": type(exc).__name__, "message": str(exc)})
                row["case_checks_passed"] = all(r["passed"] for r in records[first:])
                row["cost"] = {"wall_seconds": time.perf_counter()-start, "cpu_seconds": time.process_time()-cpu}
                row["entry_count_deltas"] = {group: {k: value-before[group].get(k, 0) for k, value in current.items()}
                    for group, current in (("operator", core_counts), ("reference", ref_counts), ("qualification", counts))}
        refused = rejections.run(check, core_counts, ref_counts)
    except Exception as exc:
        check("qualification_execution_completed", False, type(exc).__name__+": "+str(exc))
    grid_error = None
    try:
        grid_results = across_grids(rows, cache)
    except Exception as exc:
        grid_results = []
        grid_error = {"type": type(exc).__name__, "message": str(exc)}
        check("grid_diagnostics_execution_completed", False, str(grid_error))
    actual_counts = {"operator": core_counts, "reference": ref_counts, "qualification": counts}
    for group, expected in P["expected_execution_counts"].items():
        for key, value in expected.items():
            check("actual_entry_count", actual_counts[group].get(key) == value, group+"."+key)
    source_recheck_error = None
    try:
        unchanged = all(path.read_bytes() == sources[name] for name, path in paths.items())
    except OSError as exc:
        unchanged, source_recheck_error = False, str(exc)
    check("source_bytes_unchanged", unchanged)
    check("unique_check_identity", len({(r["name"], r["detail"]) for r in records}) == len(records))
    check("declared_check_count", len(records)+1 == P["expected_total_checks"])
    failures = [r for r in records if not r["passed"]]
    gradient_candidates = [dict(case=row["name"], readout=key, **item["comparison"])
                           for row in rows for key, item in row.get("gradients", {}).items()]
    result = {"schema": "hepta.hcsn.nonautonomous-linear-result.v1", "all_passed": not failures,
        "checks": len(records), "check_records": records, "failures": failures,
        "cases": rows, "rejections": refused, "continuous_reference_targets": cache,
        "grid_diagnostics": grid_results, "grid_diagnostics_error": grid_error,
        "maximum_gradient_disagreement": max(gradient_candidates, key=lambda row: row["scaled_max"], default=None),
        "execution_counts": actual_counts, "protocol": P,
        "source_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
        "source_recheck_error": source_recheck_error,
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
            "numpy": np.__version__, "scipy": scipy.__version__, "torch": torch.__version__,
            "device": "cpu", "dtype": "float64", "torch_threads": torch.get_num_threads()},
        "cost": {"wall_seconds_before_result_write": time.perf_counter()-BOOT_WALL,
            "cpu_seconds_before_result_write": time.process_time()-BOOT_CPU,
            "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "nested_case_and_phase_times_must_not_be_added": True,
            "native_internal_kernels_and_uninstrumented_scalar_arithmetic_not_counted": True},
        "scope": P["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(safe(result), handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        handle.write("\n")
    print(json.dumps(safe({"all_passed": result["all_passed"], "checks": len(records),
        "failures": len(failures), "maximum_gradient_disagreement": result["maximum_gradient_disagreement"],
        "cost": result["cost"]}), allow_nan=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
