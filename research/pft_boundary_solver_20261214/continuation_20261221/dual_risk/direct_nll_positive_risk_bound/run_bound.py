"""Read an existing anchor once and evaluate positive-old-risk dual bounds."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
from bound import cuts, geometry_bound, matrix

PARENT_SHA = "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc"
HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    paths = dict(parent=args.parent, candidate=args.candidate,
                 runner=Path(__file__).resolve(), kernel=HERE/"bound.py")
    if args.multiplier_result is not None:
        paths["multiplier_result"] = args.multiplier_result
    before = {role: dict(sha256=digest(path), bytes=path.stat().st_size) for role, path in paths.items()}
    protocol = dict(schema="pft.direct-nll.positive-risk-bound.protocol.v1", inputs=before,
        update_key=args.update_key, lambda_path=args.lambda_path, nu_nll=args.nu_nll,
        original=dict(rho=.95, delta=.01), design=dict(rho=.951, delta=.009),
        old_risk_budget=2.5e-5, protection_tolerance=1e-5,
        multipliers_are_caller_supplied_retained_values_not_optimized=True,
        multiplier_result_binding_only=args.multiplier_result is not None,
        scalar_eta_only=True, ordinary_F64_diagnostic=True, strict_interval_bound=False,
        next64_access=False, candidate_fits=0, model_calls=0, network_backprop_calls=0)
    write_new(args.output/"PROTOCOL.json", protocol)
    result = dict(protocol=protocol, completed=False, diagnostic_accepted=False)
    try:
        if before["parent"]["sha256"] != PARENT_SHA:
            raise ValueError("only the fixed already-exposed parent statistics are admitted")
        lam, nu = args.lambda_path, args.nu_nll
        if not np.isfinite([lam, nu]).all() or min(lam, nu) < 0:
            raise ValueError("fixed finite nonnegative multipliers required")
        with np.load(args.parent, allow_pickle=False) as archive:
            data = {key: archive[key].copy() for key in archive.files}
        with np.load(args.candidate, allow_pickle=False) as archive:
            u = matrix(archive[args.update_key], "retained update")
        p = matrix(data["protection_hidden"], "protection")
        rows = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
        if p.shape != (16, 128) or rows.shape != (96, 128):
            raise ValueError("original protection/old96 geometry required")
        values, gradients, compression = cuts(data, u)
        g = lam*gradients["teacher"]+nu*gradients["fresh64"]
        geometry, arrays = geometry_bound(p, rows, g)
        inner_l = float(np.sum(gradients["teacher"]*u))
        inner_d = float(np.sum(gradients["fresh64"]*u))
        energy, risk = float(np.sum(u*u)/2), float(np.sum((rows@u)**2)/192)
        protection = float(np.max(np.abs(p@u)))
        cases = {}
        for name, rho, delta in (("design", .951, .009), ("original", .95, .01)):
            alpha = -math.log(rho)
            beta = lam*(values["teacher"]-inner_l-alpha)+nu*(values["fresh64"]-inner_d-delta)
            lower = beta+geometry["common_dual_residual_corrected"]
            relaxed = lower-geometry["relaxed_protection_penalty"]
            feasible = bool(values["teacher"] <= alpha and values["fresh64"] <= delta
                            and risk <= 2.5e-5 and protection <= 1e-5)
            cases[name] = dict(rho=rho, alpha=alpha, delta=delta, beta=beta,
                dual_lower_bound_F64=lower, relaxed_protection_lower_bound_F64=relaxed,
                anchor_two_cut_risk_protection_feasible_F64=feasible,
                anchor_energy_minus_relaxed_lower=energy-relaxed,
                relative_gap_to_relaxed_lower=(energy-relaxed)/relaxed if relaxed > 0 else None,
                comparison_to_exact_P_bound_is_not_exact_P_feasibility_proof=True,
                weak_duality_consistent_with_feasible_anchor=not feasible or relaxed <= energy+1e-7*max(1., energy))
        arrays.update(path_gradient=gradients["teacher"], exposed64_nll_gradient=gradients["fresh64"])
        with (args.output/"DUAL_ARITHMETIC.npz").open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        result.update(completed=True, geometry=geometry, cases=cases,
            diagnostic_accepted=bool(geometry["numerical_integrity_accepted"]
                and all(case["weak_duality_consistent_with_feasible_anchor"] for case in cases.values())),
            anchor=dict(energy=energy, path_loss=values["teacher"], path_probability=math.exp(-values["teacher"]),
                exposed64_mean_delta_nll=values["fresh64"], old96_risk=risk, protection_max=protection,
                update_array_sha256=hashlib.sha256(np.ascontiguousarray(u).tobytes()).hexdigest()),
            baseline_partition_compression_errors=compression,
            combined_inner_product_roundoff=float(np.sum(g*u))-lam*inner_l-nu*inner_d,
            original_minus_design_lower=cases["original"]["dual_lower_bound_F64"]-cases["design"]["dual_lower_bound_F64"],
            expected_threshold_translation=-lam*math.log(.951/.95)-.001*nu,
            cached_loss_gradient_panel_evaluations=2, positive_risk_optimum_solved=False,
            scalar_optimization_does_not_refit_candidate=True,
            arithmetic_sha256=digest(args.output/"DUAL_ARITHMETIC.npz"))
    except Exception as error:
        message = str(error)
        for role, path in paths.items():
            message = message.replace(str(path), "input/"+role)
        result.update(error_type=type(error).__name__, error=message)
    result.update(inputs_unchanged=all(digest(path)==before[role]["sha256"] for role, path in paths.items()),
                  wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu)
    result["diagnostic_accepted"] = bool(result["diagnostic_accepted"] and result["inputs_unchanged"])
    write_new(args.output/"RESULTS.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--update-key", default="direct_nll_update")
    parser.add_argument("--lambda-path", type=float, required=True)
    parser.add_argument("--nu-nll", type=float, required=True)
    parser.add_argument("--multiplier-result", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args())
    print(json.dumps({key: result[key] for key in ("completed", "diagnostic_accepted", "inputs_unchanged")}))
    raise SystemExit(0 if result["completed"] else 1)
