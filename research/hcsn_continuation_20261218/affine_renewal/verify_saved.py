"""Saved-array audit; run with python -P to avoid local operator.py shadowing."""

import hashlib
import json
import math
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE / "results" / "run_v1"
RESEARCH = HERE.parent.parent
NAMES = ("initial_margin", "reset_margin", "drift", "sigma", "refractory", "horizon")


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b):
    return bool(np.allclose(a, b, atol=1e-14, rtol=1e-13, equal_nan=False))


def main():
    p, s = read(HERE / "protocol_v1.json"), read(RUN / "summary.json")
    frozen = read(HERE / "FROZEN_SOURCES.json")
    raw = [read(RUN / r["file"]) for r in s["records"]]
    named, reviewed = {r["name"]: r for r in raw}, []
    cases = []
    for drift in p["drifts"]:
        for delay in p["refractory_values"]:
            values = p["base"].copy()
            values[2], values[4] = drift, delay
            cases.append(values)
    cases += p["edge_cases"]
    names = [f"precision_{i:02d}" for i in range(len(cases))]
    names += [f"convolution_{i}" for i in range(3)]
    names += [f"renewal_sampling_{i}" for i in range(2)]
    names += ["rounded_delay_control", "zero_horizon"]
    names += [f"state_{kind}_{i}" for i in range(3) for kind in ("mass", "density_convolution")]
    names += [f"mesh_{n}" for n in p["mesh_steps"]]
    checks = {
        "source_commit": s["source_commit"] == "fc04ed46bd2a45f3f36b2b03af03658ebd3d6597",
        "frozen_sources": all(digest(HERE / f) == v["sha256"] and (HERE / f).stat().st_size == v["bytes"] for f, v in frozen["files"].items()),
        "runtime_sources": all(digest(RESEARCH / f) == v for f, v in s["sources_before"].items()),
        "before_after": read(RUN / "sources_before.json") == s["sources_before"] == s["sources_after"],
        "protocol_copy": (RUN / "protocol.json").read_bytes() == (HERE / "protocol_v1.json").read_bytes(),
        "complete_inventory": [r["name"] for r in raw] == names,
        "summary_records": all(all(r[k] == t[k] for k in ("name", "passed", "required")) for r, t in zip(raw, s["records"])),
        "required_scope": all(r["required"] == (not r["name"].startswith("mesh_")) for r in raw),
        "run_receipt": s["failure"] is None and s["core_qualification_passed"] and s["diagnostic_failures"] == [],
    }

    def emit(r, gates, **metrics):
        gates = {k:bool(v) for k,v in gates.items()}
        reviewed.append({"name": r["name"], "required": r["required"], "saved_passed": r["passed"],
                         "checks": gates, "review_passed": bool(all(gates.values()) and r["passed"]), **metrics})

    value_errors, gradient_errors = [], []
    for i, values in enumerate(cases):
        r = named[f"precision_{i:02d}"]
        a, ref = r["actual"], r["reference_values"]
        tail, prob = np.array(a["tail_probabilities"]), np.array(a["probabilities"])
        k = np.arange(math.floor(values[5]/values[4])+1, dtype=float)
        t = values[5]-k*values[4]
        k, t = k[t > 0], t[t > 0]
        mean, second, count = float(tail.sum()), float((2*k+1) @ tail), np.arange(len(prob))
        gates = {
            "parameters_and_support": r["parameters"] == values and np.array_equal(a["event_indices"], k.astype(int)+1)
                and np.array_equal(a["effective_durations"], t) and np.array_equal(a["effective_distances"], values[0]+k*values[1]),
            "pmf_algebra": close(prob, -np.diff(np.r_[1.0,tail,0.0])) and close(prob.sum(),1)
                and bool(np.all(prob >= 0)) and bool(np.all((tail >= 0) & (tail <= 1))),
            "moment_algebra": close(a["mean_count"],mean) and close(a["second_moment"],second)
                and close(a["variance"],second-mean*mean) and close(prob @ count,mean) and close(prob @ (count**2),second),
            "mean_time_derivative": close(a["gradients"]["mean_count"]["horizon"],a["intensity"]),
            "delay_derivative_sign": a["gradients"]["mean_count"]["refractory"] <= 0,
        }
        ve, ge = [], []
        for output in p["outputs"]:
            error = abs(a[output]-ref[output])
            ve.append(error)
            gates[f"value_{output}"] = error <= p["value_atol"]+p["value_rtol"]*abs(ref[output])
            for name in NAMES:
                exact = r["reference_gradients"][output][name]
                decimal = float(Decimal(r["reference_gradient_decimals"][output][name]))
                error = abs(a["gradients"][output][name]-exact)
                ge.append(error)
                gates[f"gradient_{output}_{name}"] = exact == decimal and error <= p["gradient_atol"]+p["gradient_rtol"]*abs(exact)
        value_errors.extend(ve)
        gradient_errors.extend(ge)
        emit(r,gates,maximum_value_error=max(ve),maximum_gradient_error=max(ge))

    for i, drift in enumerate(p["drifts"]):
        r = named[f"convolution_{i}"]
        with localcontext() as context:
            context.prec = 100
            a, b = Decimal(r["integrated"]), Decimal(r["merged"])
            error = abs(a-b)
            resolution = (Decimal(10)**a.as_tuple().exponent+Decimal(10)**b.as_tuple().exponent)/2
            supported = abs(error-Decimal(str(r["absolute_error"]))) <= resolution
        emit(r,{"drift": r["drift"] == drift, "convolution_gate": error <= Decimal(str(p["convolution_atol"])),
                "reported_error_within_serialization_resolution": supported},
             saved_decimal_difference=str(error),serialization_error_bound=str(resolution))

    for i, drift in enumerate(p["monte_carlo_drifts"]):
        r = named[f"renewal_sampling_{i}"]
        with np.load(RUN / r["counts_file"],allow_pickle=False) as archive:
            counts = archive["counts"].copy()
        prob, n = np.array(r["probabilities"]), p["monte_carlo_samples"]
        histogram = np.bincount(counts,minlength=len(prob))
        empirical, index = histogram/n, np.arange(len(prob))
        mean = float(prob @ index)
        variance = float(prob @ (index**2)-mean**2)
        allowance = p["monte_carlo_sigma_band"]*np.sqrt(prob*(1-prob)/n)+1/n
        empirical_mean = float(counts.mean())
        mean_error = abs(empirical_mean-mean)
        mean_allowance = p["monte_carlo_sigma_band"]*np.sqrt(variance/n)+1/n
        parameters = p["base"].copy()
        parameters[2] = drift
        emit(r,{
            "sample_identity": counts.shape == (n,) and counts.dtype.kind in "iu" and int(counts.min()) >= 0
                and r["samples"] == n and r["seed"] == p["monte_carlo_seed"]+i and r["parameters"] == parameters,
            "histogram": np.array_equal(histogram,r["histogram"]),
            "empirical_probabilities": np.array_equal(empirical,r["empirical_probabilities"]),
            "allowances": close(allowance,r["allowances"]) and close(mean_allowance,r["mean_allowance"]),
            "means": close(mean,r["exact_mean"]) and empirical_mean == r["empirical_mean"] and close(mean_error,r["mean_error"]),
            "distribution_gate": bool(np.all(abs(empirical-prob) <= allowance)) and mean_error <= mean_allowance,
            "probability_domain": bool(np.all(prob >= 0)) and close(prob.sum(),1),
        },histogram=histogram.tolist(),empirical_mean=empirical_mean,exact_mean_from_pmf=mean,
           exact_variance_from_pmf=variance,maximum_bin_allowance_ratio=float(np.max(abs(empirical-prob)/allowance)),
           mean_allowance_ratio=mean_error/mean_allowance)

    r = named["rounded_delay_control"]
    delay, h, e = p["base"][4], p["rounded_delay_step"], p["rounded_delay_fd_step"]
    emit(r,{"same_rounded_delay": round((delay-e)/h)*h == round((delay+e)/h)*h and r["rounded_finite_difference"] == 0,
            "difference": abs(r["analytic"]-r["rounded_finite_difference"]) == r["difference"],
            "control_gate": r["difference"] > p["minimum_delay_gradient_control_difference"]},continuous_delay_gradient=r["analytic"])
    r = named["zero_horizon"]
    a = r["actual"]
    emit(r,{"zero_outputs": all(a[k] == 0 for k in (*p["outputs"],"second_moment")),
            "zero_gradients": all(v == 0 for row in a["gradients"].values() for v in row.values()),
            "degenerate_distribution": a["probabilities"] == [1.0] and all(a[k] == [] for k in
                ("tail_probabilities","event_indices","effective_distances","effective_durations"))})

    finish(p,s,frozen,named,checks,reviewed,emit,value_errors,gradient_errors)


def finish(p,s,frozen,named,checks,reviewed,emit,value_errors,gradient_errors):
    mass_errors, density_errors, cohort_errors = [], [], []
    for i, drift in enumerate(p["drifts"]):
        r = named[f"state_mass_{i}"]
        a, tolerance = r["analytic"], r["mass_absolute_tolerance"]
        active = a["initial_survival"]+sum(a["active_cohort_masses"])
        refractory = sum(a["refractory_event_masses"])
        integral = r["left_integral"]+r["right_integral"]
        tail_record = named[f"precision_{i*4+2:02d}"]
        tails = np.array(tail_record["actual"]["tail_probabilities"])
        ac = np.array(a["active_cohort_masses"]+[0.0])
        rc = np.array(a["refractory_event_masses"])
        error = abs(integral-active)
        mass_errors.append(error)
        emit(r,{
            "parameters": r["parameters"] == tail_record["parameters"] and r["parameters"][2] == drift,
            "cohort_accounting": close(active,a["active_mass"]) and close(refractory,a["refractory_mass"])
                and a["active_cohort_indices"] == [1,2,3] and a["refractory_event_indices"] == [1,2,3,4],
            "tail_cross_check": close(ac+rc,tails-np.r_[tails[1:],0.0]) and close(a["initial_survival"],1-tails[0]),
            "saved_integral": integral == r["density_integral"],
            "mass_gate": abs(active+refractory-1) <= tolerance and error <= tolerance
                and abs(integral+refractory-1) <= tolerance and 0 <= r["estimated_quadrature_error"] <= tolerance,
            "balance_receipt": close(a["balance_defect"],active+refractory-1),
        },active_mass=active,refractory_mass=refractory,quadrature_difference=error,
           estimated_quadrature_error_recorded=r["estimated_quadrature_error"])

        r = named[f"state_density_convolution_{i}"]
        actual, reference = np.array(r["actual"]), np.array(r["reference"])
        ac, rc = np.array(r["actual_cohorts"]), np.array(r["reference_cohorts"])
        errors, ce = abs(actual-reference), abs(ac-rc)
        density_errors.extend(errors.tolist())
        cohort_errors.extend(ce.ravel().tolist())
        emit(r,{
            "positions_and_cohorts": r["positions"] == [0,.085,.17,.34,.23+2*.17]
                and r["cohort_indices"] == [1,2,3] and ac.shape == rc.shape == (3,5),
            "decimal_references": np.array_equal(reference,[float(Decimal(v)) for v in r["reference_decimals"]]),
            "saved_errors": float(errors.max()) == r["maximum_density_error"] and float(ce.max()) == r["maximum_cohort_error"],
            "density_gate": bool(np.all(errors <= r["density_atol"]+r["density_rtol"]*abs(reference))),
            "cohort_gate": bool(np.all(ce <= r["density_atol"]+r["density_rtol"]*abs(rc))),
            "positive_absorbing_state": actual[0] == 0 and bool(np.all(actual >= 0))
                and bool(np.all(ac >= 0)) and bool(np.all(actual-ac.sum(axis=0) >= -1e-14)),
        },maximum_density_error=float(errors.max()),maximum_cohort_error=float(ce.max()))

    for steps in p["mesh_steps"]:
        r = named[f"mesh_{steps}"]
        with np.load(RUN / f"mesh_{steps}.npz",allow_pickle=False) as archive:
            rho,intensity,grid,weights = (archive[k].copy() for k in ("density","intensity","grid","weights"))
        times = np.arange(steps+1)*(p["base"][5]/steps)
        count = float(np.trapezoid(intensity,times))
        nodes, d = p["mesh_nodes"], r["diagnostics"]
        retained = sum(x.nbytes for x in (rho,intensity,grid,weights))+2*times.nbytes
        estimate = 8*((steps+1)*nodes+16*nodes*nodes+32*nodes+16*(steps+1))
        emit(r,{
            "saved_array_domain": rho.shape == (steps+1,nodes) and intensity.shape == (steps+1,)
                and grid.shape == weights.shape == (nodes,) and all(np.isfinite(x).all() for x in (rho,intensity,grid,weights))
                and bool(np.all(rho >= 0)) and bool(np.all(intensity >= 0))
                and bool(np.all(np.diff(grid) > 0)) and bool(np.all(weights > 0))
                and bool(np.all(rho[0] == 0)) and intensity[0] == 0,
            "saved_count_and_rate": count == r["grid_count"] and float(intensity[-1]) == r["grid_rate"],
            "saved_errors": abs(r["exact_count"]-count) == r["count_error"]
                and abs(r["exact_rate"]-float(intensity[-1])) == r["rate_error"],
            "terminal_mass": close(float(rho[-1] @ weights),d["terminal_grid_mass"]),
            "named_memory_accounting": rho.nbytes == d["saved_density_bytes"]
                and retained == d["retained_array_bytes"] and estimate == d["estimated_array_bytes"],
            "diagnostic_scope": not r["required"] and r["scope"] == p["mesh_scope"],
        },count_error=r["count_error"],rate_error=r["rate_error"],terminal_grid_mass=float(rho[-1] @ weights),retained_array_bytes=retained)

    output = {
        "schema": "hcsn-affine-retained-data-review-v1",
        "scope": "Stored JSON/NPZ arithmetic, decimal round-trip and source review. No analytic solver, quadrature, differentiation, sampling or transport rerun.",
        "checks": checks,"records": reviewed,
        "value_comparisons": len(value_errors),"gradient_comparisons": len(gradient_errors),
        "maximum_value_error": max(value_errors),"maximum_gradient_error": max(gradient_errors),
        "maximum_state_mass_error": max(mass_errors),"maximum_state_density_error": max(density_errors),
        "maximum_state_cohort_error": max(cohort_errors),
        "source_frozen_file_count": len(frozen["files"]),"runtime_source_count": len(s["sources_before"]),
        "artifact_hashes": {str(q.relative_to(HERE)): digest(q) for q in sorted(RUN.iterdir()) if q.is_file()},
        "passed": bool(all(checks.values()) and all(r["review_passed"] for r in reviewed)),
        "limits": ["Saved high-precision oracles were audited and compared, not recalculated.",
                   "Quadrature error estimates and measured times are original-run receipts.",
                   "Per-step local mesh guards cannot be reconstructed from aggregated diagnostics alone.",
                   "Mesh outcomes are diagnostics, not a monotonic convergence or speedup qualification."]}
    (HERE / "RAW_REVIEW.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:output[k] for k in ("passed","checks","value_comparisons","gradient_comparisons",
          "maximum_value_error","maximum_gradient_error","maximum_state_mass_error",
          "maximum_state_density_error","maximum_state_cohort_error")},indent=2))
    for r in reviewed:
        if not r["review_passed"]:
            print(json.dumps({"failed_record":r["name"],"failed_checks":[k for k,v in r["checks"].items() if not v]}))


if __name__ == "__main__":
    main()
