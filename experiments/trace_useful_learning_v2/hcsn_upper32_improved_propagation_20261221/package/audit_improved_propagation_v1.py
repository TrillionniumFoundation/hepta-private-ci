#!/usr/bin/env python3
"""One frozen saved-residual follow-up; no model/law/solver/network execution."""
import time
START_WALL = time.perf_counter()
START_CPU = time.process_time()
import argparse
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA = "c6ba92446cda7670d4255326f0d6d25b2a5208f713f3fbde69c4d9421d344a1e"
REPORT_SHA = "0b1e70589e586d69be7eb3cf5ae448152c2667f94a7473871d7184d1d64f99ba"
VARIANTS = ["linear_sum", "column_max", "column_max_state_cap"]
parser = argparse.ArgumentParser()
parser.add_argument("--original", required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()
original = Path(args.original)
out = Path(args.out)
out.mkdir(exist_ok=False)
(out / "trajectories").mkdir()
np.seterr(over="raise", invalid="raise", divide="raise")
checks, errors, candidates, examples, matrices = [], [], [], [], []
inputs = {}
counts = {
    "model_forwards": 0, "body_vjp": 0, "body_jvp": 0,
    "new_model_finite_differences": 0, "law_replays": 0,
    "training_updates": 0, "solver_calls": 0, "cloud_requests": 0,
    "constant_field_points": 0, "saved_residual_values_read": 0,
    "new_residual_values_computed": 0, "recurrence_cell_updates": 0,
    "fixed_head_rows": 0, "softmax_rows": 0, "ce_rows": 0,
    "rounds_complete": 0, "candidates_complete": 0, "examples_complete": 0,
}
check_stream = gzip.open(out / "CHECKS.jsonl.gz", "wt", encoding="utf8")
example_stream = gzip.open(out / "PAIRED_EXAMPLES.jsonl.gz", "wt", encoding="utf8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def require(name, ok, **details):
    item = {"name": name, "passed": bool(ok), **details}
    checks.append(item)
    check_stream.write(json.dumps(item, allow_nan=False) + "\n")
    if not ok:
        raise ValueError(name)


def close_check(name, left, right, atol=1e-11, rtol=2e-12):
    left, right = np.asarray(left), np.asarray(right)
    if left.shape != right.shape:
        require(name, False, left_shape=list(left.shape), right_shape=list(right.shape))
    error = np.abs(left - right)
    require(name, np.all(np.isfinite(left)) and np.all(np.isfinite(right)) and
            np.all(error <= atol + rtol * np.maximum(np.abs(left), np.abs(right))),
            maximum_absolute_error=float(error.max()) if error.size else 0.0,
            absolute_tolerance=atol, relative_tolerance=rtol)


def stats(values):
    a = np.asarray(values, dtype=float).ravel()
    if a.size == 0:
        return {"count": 0}
    require("finite_summary", np.all(np.isfinite(a)))
    return {"count": int(a.size), "min": float(a.min()), "median": float(np.median(a)),
            "mean": float(a.mean()), "p95": float(np.quantile(a, .95)), "max": float(a.max())}


def ratio(a, b):
    return float(a / b) if np.isfinite(b) and b > 0 else None


def first_cap(flags):
    return np.where(flags.any(axis=1), np.argmax(flags, axis=1) + 1, -1)


def captured_error(scope, exc, **identity):
    errors.append({"scope": scope, **identity, "type": type(exc).__name__,
                   "message": str(exc), "traceback": traceback.format_exc()})


try:
    freeze = json.loads((ROOT / "FREEZE.json").read_text())
    for item in freeze["files"]:
        data = (ROOT / item["path"]).read_bytes()
        require("frozen:" + item["path"], len(data) == item["bytes"] and sha(data) == item["sha256"])
    raw_manifest = (original / "PACKAGE_MANIFEST.json").read_bytes()
    require("original_manifest", sha(raw_manifest) == MANIFEST_SHA)
    manifest = json.loads(raw_manifest)
    manifest_by_path = {item["path"]: item for item in manifest["files"]}
    require("original_manifest_unique", len(manifest_by_path) == manifest["file_count"] == 49)

    def read_original(name):
        data = (original / name).read_bytes()
        item = manifest_by_path[name]
        require("original_input:" + name, len(data) == item["bytes"] and sha(data) == item["sha256"])
        inputs[name] = {"bytes": len(data), "sha256": sha(data)}
        return data

    old_report_raw = read_original("execution-v1/REPORT.json")
    require("original_report_pin", sha(old_report_raw) == REPORT_SHA)
    old_report = json.loads(old_report_raw)
    require("original_run_complete", old_report["complete"] and old_report["passed_consistency"] and
            old_report["error_count"] == 0 and old_report["counts"]["candidates_complete"] == 192)
    old_constants = json.loads(read_original("execution-v1/CONSTANTS.json"))
    old_candidates = json.loads(read_original("execution-v1/CANDIDATES.json"))
    old_matrices = json.loads(read_original("execution-v1/MATRICES.json"))
    old_c_by_key = {(c["round"], c["candidate"]): c for c in old_candidates}
    old_m_by_key = {(m["round"], m["candidate"], m["upper_cell"]): m for m in old_matrices}
    require("original_complete_candidate_identity", len(old_candidates) == len(old_c_by_key) == 192 and
            set(old_c_by_key) == {(r, c) for r in range(24) for c in range(8)})
    require("original_complete_matrix_identity", len(old_matrices) == len(old_m_by_key) == 768)
    identity = json.loads((ROOT / "INPUT_IDENTITIES.json").read_text())
    initial_bytes = (ROOT / "INITIAL.f64le").read_bytes()
    initial_record = identity["initial_member"]
    require("fixed_head_initial", len(initial_bytes) == initial_record["bytes"] == 1328 and
            sha(initial_bytes) == initial_record["sha256"])
    initial = np.frombuffer(initial_bytes, dtype="<f8")
    require("fixed_head_initial_finite", initial.shape == (166,) and np.all(np.isfinite(initial)))
    weights, bias = initial[76:156].reshape(8, 10), initial[156:166]
    pair_abs = np.abs(weights[:, :, None] - weights[:, None, :])

    physics = old_constants["physics"]
    require("fixed_declared_domain", physics == {
        "mu": -.5, "sigma": .25, "discount": .5, "Q": 1., "reset": .2,
        "tau": .1, "low": -.45, "high": -.05, "span": .4, "rho": 1.5,
        "L": 2., "h": .05, "dt": .0125, "diffusion": .03125})
    mu, discount, diffusion, length = physics["mu"], physics["discount"], physics["diffusion"], physics["L"]
    span, rho, dt = physics["span"], physics["rho"], physics["dt"]
    cv, cb = old_constants["c_v"], old_constants["c_b"]
    LC, old_LP, old_FC = old_constants["L_C"], old_constants["L_P"], old_constants["F_C"]
    delta, missing = old_constants["delta"], old_constants["missing"]
    kp = (-mu + math.sqrt(mu * mu + 4. * diffusion * discount)) / (2. * diffusion)
    km = -discount / (diffusion * kp)
    root_exp = math.exp((km - kp) * length)
    denominator = kp - km * root_exp
    gap_min, gap_max = physics["reset"] - physics["high"], physics["reset"] - physics["low"]

    def hit_point(y):
        counts["constant_field_points"] += 1
        one_minus_hit = -(kp / denominator * math.expm1(km * y) +
                          (-km * root_exp / denominator) * math.expm1(kp * y))
        hit_dy = (kp * km / denominator * math.exp(km * y) *
                  -math.expm1((km - kp) * (length - y)))
        return {"y": y, "one_minus_hit": one_minus_hit,
                "hit": 1. - one_minus_hit, "hit_dy": hit_dy}

    minimum_point, maximum_point = hit_point(gap_min), hit_point(gap_max)
    Upsi = 2. * maximum_point["one_minus_hit"] * (-minimum_point["hit_dy"])
    den_min = missing + delta * minimum_point["one_minus_hit"] ** 2
    gap_LP = missing * Upsi / den_min ** 2
    LP = min(old_LP, gap_LP)
    gamma = np.asarray(old_constants["age_gamma_endpoints"], dtype=float)
    require("call_endpoint_schema", gamma.shape == (2, 8) and np.all(np.isfinite(gamma)))
    call_min, call_max = min(0., float(gamma[1].min())), max(1., float(gamma[0].max()))
    KC = .5 * (call_max - call_min)
    require("positive_improved_constants", gap_min == .25 and gap_max == .65 and
            0 < LP <= old_LP and 0 < KC <= old_FC and den_min > 0 and Upsi > 0 and
            0 < maximum_point["hit"] <= minimum_point["hit"] <= 1 and
            minimum_point["hit_dy"] <= maximum_point["hit_dy"] < 0)
    constants = {
        "schema": "upper32-gap-oscillation-constants-v1",
        "scope": "Binary64 diagnostic of exact-real, nonnegative unit-mass-domain analytic bounds; not an interval/native guarantee",
        "old_constants_sha256": inputs["execution-v1/CONSTANTS.json"]["sha256"],
        "physics": physics, "k_plus": kp, "k_minus": km,
        "gap_min_point": minimum_point, "gap_max_point": maximum_point,
        "delta": delta, "missing": missing, "U_psi": Upsi, "den_min": den_min,
        "L_P_old": old_LP, "L_P_gap": gap_LP, "L_P_new": LP,
        "L_C_unchanged": LC, "F_C_old": old_FC,
        "call_full_domain_min": call_min, "call_full_domain_max": call_max,
        "call_oscillation_half": KC, "risk_oscillation_half": .5,
        "population_one_step_multiplier": 1., "minorization_used_numerically": False,
        "native_mass_or_rounding_correction_available": False,
    }
    write_json(out / "CONSTANTS.json", constants)

    def bound_upper(feature_bound, gradient, labels):
        linear = np.sum(np.abs(gradient) * feature_bound, axis=1)
        ranges = np.einsum("nj,jkl->nkl", feature_bound, pair_abs, optimize=False).max(axis=(1, 2))
        quadratic = linear + ranges * ranges / 8.
        linear_ce = np.array([np.max(np.sum(np.abs(weights - weights[:, label, None]) *
                                           feature_bound[n, :, None], axis=0))
                              for n, label in enumerate(labels)])
        return np.minimum(quadratic, linear_ce)

    def one_variant(name, bounds, trajectories, upper, gaps):
        return {"feature_bound_inf": stats(bounds.max(axis=1)),
                "feature_bound_l2": stats(np.linalg.norm(bounds, axis=1)),
                "mean_U": float(upper.mean()), "mean_gap": float(gaps.mean()),
                "CE_sufficient": bool(gaps.mean() > 1e-10),
                "gap_exceeds_gate_and_diagnostic_margin": bool(gaps.mean() > 2e-10),
                "individual_positive_gap_count": int(np.count_nonzero(gaps > 1e-10)),
                "max_boundary_bound": float(trajectories[..., 0].max()),
                "max_population_bound": float(trajectories[..., 1].max())}

    for round_index in range(24):
        try:
            path = f"execution-v1/trajectories/round_{round_index:02d}.npz"
            raw = read_original(path)
            with np.load(io.BytesIO(raw), allow_pickle=False) as saved:
                arrays = {key: saved[key] for key in saved.files}
            shapes = {"candidate_ids": (8,), "installed_theta": (8, 4, 8),
                      "residual": (8, 32, 80, 4), "bounds": (8, 3, 32, 81, 4, 2),
                      "feature_bounds": (8, 3, 32, 8), "actual_feature_error": (8, 32, 8),
                      "capped_flags": (8, 32, 80, 4, 2), "samples": (32,), "labels": (32,),
                      "forced_features": (32, 8), "budget": (32,), "radii": (32, 2)}
            require(f"saved_schema:{round_index}", set(arrays) == set(shapes) and
                    all(arrays[k].shape == s for k, s in shapes.items()))
            require(f"saved_values:{round_index}",
                    all(np.all(np.isfinite(a)) for k, a in arrays.items() if k != "radii") and
                    np.array_equal(arrays["candidate_ids"], np.arange(8)) and
                    np.all(arrays["bounds"] >= 0) and np.all(arrays["feature_bounds"] >= 0) and
                    np.all(arrays["installed_theta"][:, :, 6:] >= 1e-8))
            sample, labels = arrays["samples"], arrays["labels"]
            require(f"sample_schedule:{round_index}",
                    np.array_equal(sample, [(37 * (32 * round_index + j) + 17) % 1000 for j in range(32)]) and
                    np.all((labels >= 0) & (labels < 10)))
            budget, radii = arrays["budget"], arrays["radii"]
            require(f"positive_saved_budget:{round_index}", np.all(budget > 0) and
                    np.all(np.isfinite(radii)) and np.all(radii > 0))
            logits = arrays["forced_features"] @ weights + bias
            exponential = np.exp(logits - logits.max(axis=1)[:, None])
            probability = exponential / exponential.sum(axis=1)[:, None]
            qtarget = probability.copy()
            qtarget[np.arange(32), labels] -= 1.
            gradient = qtarget @ weights.T
            counts["fixed_head_rows"] += 32
            counts["softmax_rows"] += 32
            counts["saved_residual_values_read"] += int(arrays["residual"].size)
            traces, feature_rows, flag_rows, round_ids = [], [], [], []
            for candidate_index in range(8):
                try:
                    old_c = old_c_by_key[(round_index, candidate_index)]
                    theta = arrays["installed_theta"][candidate_index]
                    residual = arrays["residual"][candidate_index]
                    old_bounds = arrays["bounds"][candidate_index]
                    old_features = arrays["feature_bounds"][candidate_index]
                    actual_error = arrays["actual_feature_error"][candidate_index]
                    A_self = 2. * np.abs(theta[:, 1]) / span
                    A_call = theta[:, 6] * LC
                    A_risk = theta[:, 7] * LP
                    A, G = A_self + A_call + A_risk, theta[:, 6] * KC + theta[:, 7] / 2.
                    alpha = 1. - dt * rho + dt * rho * span * A / 4.
                    lam, eta = dt * rho * span * G / 4., dt * rho * span / 4.
                    av, gv, ev = rho * (1. + span * A / 4.), rho * span * G / 4., rho * span / 4.
                    M = np.empty((4, 2, 2))
                    M[:, 0, 0], M[:, 0, 1] = alpha, lam
                    M[:, 1, 0], M[:, 1, 1] = cv * av + cb * alpha, 1. + cv * gv + cb * lam
                    q = np.array([eta, cv * ev + cb * eta])
                    spectral = (M[:, 0, 0] + M[:, 1, 1] + np.sqrt((M[:, 0, 0] - M[:, 1, 1]) ** 2 +
                                4. * M[:, 0, 1] * M[:, 1, 0])) / 2.
                    old_M = np.array([old_m_by_key[(round_index, candidate_index, upper + 4)]["M"] for upper in range(4)])
                    require(f"ordered_nonnegative_matrices:{round_index}:{candidate_index}",
                            np.all(M >= 0) and np.all(q >= 0) and np.all(M[:, 1, 1] >= 1.) and
                            np.all(M <= old_M + 1e-12 * (1. + old_M)))
                    trajectories = np.zeros((3, 32, 81, 4, 2))
                    flags = np.zeros((32, 80, 4, 2), dtype=np.uint8)
                    for t in range(80):
                        abs_r = np.abs(residual[:, t, :])
                        previous = trajectories[0, :, t]
                        trajectories[0, :, t + 1] = (np.einsum("cij,ncj->nci", M, previous, optimize=False) +
                                                     abs_r[:, :, None] * q)
                        for variant in (1, 2):
                            B, E = trajectories[variant, :, t, :, 0], trajectories[variant, :, t, :, 1]
                            raw_B = alpha * B + lam * E + eta * abs_r
                            next_B = np.minimum(span, raw_B) if variant == 2 else raw_B
                            V = av * B + gv * E + ev * abs_r
                            raw_E = E + np.maximum(cv * V, cb * next_B)
                            next_E = np.minimum(2., raw_E) if variant == 2 else raw_E
                            trajectories[variant, :, t + 1, :, 0] = next_B
                            trajectories[variant, :, t + 1, :, 1] = next_E
                            if variant == 2:
                                flags[:, t, :, 0], flags[:, t, :, 1] = raw_B >= span, raw_E >= 2.
                    counts["recurrence_cell_updates"] += 3 * residual.size
                    require(f"finite_ordered_new_trajectories:{round_index}:{candidate_index}",
                            np.all(np.isfinite(trajectories)) and np.all(trajectories >= 0) and
                            np.all(trajectories[1] <= trajectories[0] + 1e-12 * (1. + trajectories[0])) and
                            np.all(trajectories[2] <= trajectories[1] + 1e-12 * (1. + trajectories[1])))
                    require(f"new_below_old_trajectories:{round_index}:{candidate_index}",
                            np.all(trajectories <= old_bounds + 1e-12 * (1. + old_bounds)),
                            largest_new_minus_old=float((trajectories - old_bounds).max()))
                    features = np.concatenate([(2. / span) * trajectories[:, :, 1:, :, 0].mean(axis=2),
                                               (2. / span) * trajectories[:, :, -1, :, 0]], axis=2)
                    require(f"new_below_old_features:{round_index}:{candidate_index}",
                            np.all(features <= old_features + 1e-12 * (1. + old_features)))
                    old_U = np.array([bound_upper(f, gradient, labels) for f in old_features])
                    new_U = np.array([bound_upper(f, gradient, labels) for f in features])
                    old_gaps, new_gaps = budget[None, :] - old_U, budget[None, :] - new_U
                    actual_inf, actual_l2 = np.max(np.abs(actual_error), axis=1), np.linalg.norm(actual_error, axis=1)
                    require(f"new_below_old_fixed_head_upper:{round_index}:{candidate_index}",
                            np.all(new_U <= old_U + 1e-11 * (1. + old_U)))
                    first_B, first_E = first_cap(flags[:, :, :, 0]), first_cap(flags[:, :, :, 1])
                    old_flags = arrays["capped_flags"][candidate_index]
                    old_first_B, old_first_E = first_cap(old_flags[:, :, :, 0]), first_cap(old_flags[:, :, :, 1])
                    record = {"round": round_index, "candidate": candidate_index, "tau": old_c["tau"],
                              "native_acceptable": old_c["native_acceptable"], "native_selected": old_c["native_selected"],
                              "actual_mean_saved_CE_change": old_c["actual_mean_saved_CE_change"],
                              "actual_signed_CE_sufficient": old_c["actual_signed_CE_sufficient"],
                              "mean_target_budget": float(budget.mean()), "variants": {},
                              "state_caps": {"new_boundary_first_steps": first_B.tolist(),
                                             "new_population_first_steps": first_E.tolist(),
                                             "old_boundary_first_steps": old_first_B.tolist(),
                                             "old_population_first_steps": old_first_E.tolist(),
                                             "new_boundary_hit_cell_steps": int(flags[:, :, :, 0].sum()),
                                             "new_population_hit_cell_steps": int(flags[:, :, :, 1].sum()),
                                             "new_boundary_saturated_at_final": int(np.count_nonzero(trajectories[2, :, -1, :, 0] >= span)),
                                             "new_population_saturated_at_final": int(np.count_nonzero(trajectories[2, :, -1, :, 1] >= 2.))}}
                    for variant, name in enumerate(VARIANTS):
                        require(f"saved_actual_feature_coverage:{round_index}:{candidate_index}:{name}",
                                np.all(np.abs(actual_error) <= features[variant] + 1e-10 + 2e-12 * features[variant]),
                                max_actual_abs_error=float(np.abs(actual_error).max()),
                                minimum_new_feature_bound=float(features[variant].min()))
                        close_check(f"old_head_upper_pairing:{round_index}:{candidate_index}:{name}",
                                    old_U[variant].mean(), old_c["variants"][name]["mean_U"])
                        close_check(f"old_head_gap_pairing:{round_index}:{candidate_index}:{name}",
                                    old_gaps[variant].mean(), old_c["variants"][name]["mean_gap"])
                        record["variants"][name] = {
                            "old": one_variant(name, old_features[variant], old_bounds[variant], old_U[variant], old_gaps[variant]),
                            "new": one_variant(name, features[variant], trajectories[variant], new_U[variant], new_gaps[variant]),
                            "paired_new_over_old_feature_inf": stats(features[variant].max(axis=1) / old_features[variant].max(axis=1)),
                            "paired_new_over_old_U": stats(new_U[variant] / old_U[variant])}
                    for upper in range(4):
                        old_matrix = old_m_by_key[(round_index, candidate_index, upper + 4)]
                        matrices.append({"round": round_index, "candidate": candidate_index, "upper_cell": upper + 4,
                                         "old_A": old_matrix["A"], "new_A": float(A[upper]),
                                         "old_G": old_matrix["G"], "new_G": float(G[upper]),
                                         "new_A_self": float(A_self[upper]), "new_A_call": float(A_call[upper]),
                                         "new_A_risk": float(A_risk[upper]),
                                         "old_M": old_matrix["M"], "new_M": M[upper].tolist(), "q": q.tolist(),
                                         "old_upper_matrix_spectral_radius": old_matrix["upper_matrix_spectral_radius"],
                                         "new_upper_matrix_spectral_radius": float(spectral[upper])})
                    for n in range(32):
                        row = {"round": round_index, "candidate": candidate_index, "position": n,
                               "sample": int(sample[n]), "label": int(labels[n]), "tau": old_c["tau"],
                               "native_acceptable": old_c["native_acceptable"], "native_selected": old_c["native_selected"],
                               "target_budget": float(budget[n]), "actual_feature_error": actual_error[n].tolist(),
                               "actual_feature_error_inf": float(actual_inf[n]), "actual_feature_error_l2": float(actual_l2[n]),
                               "radius_inf": float(radii[n, 0]), "radius_l2": float(radii[n, 1]),
                               "old_first_boundary_cap": old_first_B[n].tolist(), "new_first_boundary_cap": first_B[n].tolist(),
                               "old_first_population_cap": old_first_E[n].tolist(), "new_first_population_cap": first_E[n].tolist(),
                               "variants": {}}
                        for variant, name in enumerate(VARIANTS):
                            old_f, new_f = old_features[variant, n], features[variant, n]
                            old_inf, new_inf = float(old_f.max()), float(new_f.max())
                            old_l2, new_l2 = float(np.linalg.norm(old_f)), float(np.linalg.norm(new_f))
                            row["variants"][name] = {
                                "old_feature_bound": old_f.tolist(), "new_feature_bound": new_f.tolist(),
                                "old_bound_inf": old_inf, "new_bound_inf": new_inf,
                                "old_bound_l2": old_l2, "new_bound_l2": new_l2,
                                "old_U": float(old_U[variant, n]), "new_U": float(new_U[variant, n]),
                                "old_gap": float(old_gaps[variant, n]), "new_gap": float(new_gaps[variant, n]),
                                "new_over_old_inf": ratio(new_inf, old_inf),
                                "new_over_old_U": ratio(new_U[variant, n], old_U[variant, n]),
                                "new_inf_over_actual_error": ratio(new_inf, actual_inf[n]),
                                "new_inf_over_radius": ratio(new_inf, radii[n, 0]),
                                "new_l2_over_radius": ratio(new_l2, radii[n, 1])}
                        example_stream.write(json.dumps(row, allow_nan=False) + "\n")
                        examples.append(row)
                    candidates.append(record)
                    traces.append(trajectories)
                    feature_rows.append(features)
                    flag_rows.append(flags)
                    round_ids.append(candidate_index)
                    counts["candidates_complete"] += 1
                    counts["examples_complete"] += 32
                except Exception as exc:
                    captured_error("candidate", exc, round=round_index, candidate=candidate_index)
            if round_ids:
                np.savez_compressed(out / "trajectories" / f"round_{round_index:02d}.npz",
                                    candidate_ids=np.asarray(round_ids, dtype=np.int16),
                                    new_bounds=np.stack(traces), new_feature_bounds=np.stack(feature_rows),
                                    new_capped_flags=np.stack(flag_rows),
                                    original_npz_sha256=np.asarray(inputs[path]["sha256"]))
            if len(round_ids) == 8:
                counts["rounds_complete"] += 1
            print(json.dumps({"round": round_index, "completed": len(round_ids), "errors": len(errors)}), flush=True)
        except Exception as exc:
            captured_error("round", exc, round=round_index)
            print(json.dumps({"round": round_index, "status": "failed", "errors": len(errors)}), flush=True)
except Exception as exc:
    captured_error("global", exc)

summary = {}
try:
    for name in VARIANTS:
        rows = [r["variants"][name] for r in examples]
        summary[name] = {
            "old_candidate_batch_CE_sufficient": sum(c["variants"][name]["old"]["CE_sufficient"] for c in candidates),
            "new_candidate_batch_CE_sufficient": sum(c["variants"][name]["new"]["CE_sufficient"] for c in candidates),
            "new_candidate_batch_exceeds_gate_and_margin": sum(c["variants"][name]["new"]["gap_exceeds_gate_and_diagnostic_margin"] for c in candidates),
            "old_individual_CE_sufficient": sum(r["old_gap"] > 1e-10 for r in rows),
            "new_individual_CE_sufficient": sum(r["new_gap"] > 1e-10 for r in rows),
            "old_bound_inf": stats([r["old_bound_inf"] for r in rows]),
            "new_bound_inf": stats([r["new_bound_inf"] for r in rows]),
            "old_bound_l2": stats([r["old_bound_l2"] for r in rows]),
            "new_bound_l2": stats([r["new_bound_l2"] for r in rows]),
            "new_over_old_inf": stats([r["new_over_old_inf"] for r in rows]),
            "new_over_old_U": stats([r["new_over_old_U"] for r in rows]),
            "new_inf_over_actual_error": stats([r["new_inf_over_actual_error"] for r in rows if r["new_inf_over_actual_error"] is not None]),
            "new_inf_over_radius": stats([r["new_inf_over_radius"] for r in rows if r["new_inf_over_radius"] is not None]),
            "new_l2_over_radius": stats([r["new_l2_over_radius"] for r in rows if r["new_l2_over_radius"] is not None]),
            "old_U": stats([r["old_U"] for r in rows]), "new_U": stats([r["new_U"] for r in rows]),
            "old_gap": stats([r["old_gap"] for r in rows]), "new_gap": stats([r["new_gap"] for r in rows]),
        }
    state_summary = {
        "new_boundary_first_step": stats([s for c in candidates for r in c["state_caps"]["new_boundary_first_steps"] for s in r if s >= 0]),
        "new_population_first_step": stats([s for c in candidates for r in c["state_caps"]["new_population_first_steps"] for s in r if s >= 0]),
        "new_boundary_never_capped": sum(s < 0 for c in candidates for r in c["state_caps"]["new_boundary_first_steps"] for s in r),
        "new_population_never_capped": sum(s < 0 for c in candidates for r in c["state_caps"]["new_population_first_steps"] for s in r),
        "new_boundary_hit_cell_steps": sum(c["state_caps"]["new_boundary_hit_cell_steps"] for c in candidates),
        "new_population_hit_cell_steps": sum(c["state_caps"]["new_population_hit_cell_steps"] for c in candidates),
        "new_boundary_saturated_at_final": sum(c["state_caps"]["new_boundary_saturated_at_final"] for c in candidates),
        "new_population_saturated_at_final": sum(c["state_caps"]["new_population_saturated_at_final"] for c in candidates),
    }
    spectral_summary = {
        "old": stats([m["old_upper_matrix_spectral_radius"] for m in matrices]),
        "new": stats([m["new_upper_matrix_spectral_radius"] for m in matrices]),
        "new_A": stats([m["new_A"] for m in matrices]), "new_G": stats([m["new_G"] for m in matrices]),
        "new_A_self": stats([m["new_A_self"] for m in matrices]),
        "new_A_call": stats([m["new_A_call"] for m in matrices]),
        "new_A_risk": stats([m["new_A_risk"] for m in matrices]),
    }
except Exception as exc:
    captured_error("summary", exc)
    state_summary, spectral_summary = {}, {}

complete = (counts["rounds_complete"] == 24 and counts["candidates_complete"] == 192 and
            counts["examples_complete"] == 6144 and counts["saved_residual_values_read"] == 1966080 and
            counts["recurrence_cell_updates"] == 5898240 and counts["constant_field_points"] == 2 and
            counts["fixed_head_rows"] == counts["softmax_rows"] == 768)
write_json(out / "PAIRED_CANDIDATES.json", candidates)
write_json(out / "MATRICES.json", matrices)
write_json(out / "INPUT_USAGE.json", {"original_package_manifest_sha256": MANIFEST_SHA, "files": inputs,
                                      "small_initial_input": identity.get("initial_member") if "identity" in globals() else None})
write_json(out / "ERRORS.json", errors)
example_stream.close()
check_stream.close()
report = {
    "schema": "upper32-improved-saved-propagation-diagnostic-v1", "complete": complete,
    "passed_consistency": complete and not errors and all(c["passed"] for c in checks),
    "scope": "One pre-frozen gap-aware plus oscillation/2 follow-up on original saved candidates; exact-real-domain binary64 diagnostic, not interval proof",
    "protocol_sha256": sha((ROOT / "PROTOCOL.md").read_bytes()),
    "script_sha256": sha(Path(__file__).read_bytes()),
    "freeze_sha256": sha((ROOT / "FREEZE.json").read_bytes()),
    "original_manifest_sha256": MANIFEST_SHA, "original_report_sha256": REPORT_SHA,
    "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
                    "executable": sys.executable},
    "counts": counts, "check_count": len(checks), "failed_check_count": sum(not c["passed"] for c in checks),
    "error_count": len(errors), "summary": summary, "state_caps": state_summary,
    "bound_matrix": spectral_summary,
    "unchanged_native_labels": {"acceptable": sum(c["native_acceptable"] for c in candidates),
                                "selected": sum(c["native_selected"] for c in candidates),
                                "saved_mean_CE_decreased": sum(c["actual_mean_saved_CE_change"] < 0 for c in candidates),
                                "actual_signed_CE_sufficient": sum(c["actual_signed_CE_sufficient"] for c in candidates)},
    "timing": {"wall_seconds": time.perf_counter() - START_WALL,
               "cpu_seconds": time.process_time() - START_CPU,
               "includes": "Imports, frozen/input SHA checks, one new recurrence pass, paired fixed-head bounds and output writes before REPORT",
               "excludes": "Interpreter startup, this final report and output manifest writes, packaging and transfer"},
    "limitations": ["No new model/law/solver or training; all native outcomes are historical unchanged labels",
                    "No native rounding/mass-error enclosure; zero-mass inequality is an exact-real model premise",
                    "No population trajectory/Jacobian was fabricated or inferred from final features",
                    "No 25-step minorization improvement was used numerically", "No new independent dev evaluation"],
}
write_json(out / "REPORT.json", report)
entries = []
for path in sorted(out.rglob("*")):
    if path.is_file():
        raw = path.read_bytes()
        entries.append({"path": str(path.relative_to(out)), "bytes": len(raw), "sha256": sha(raw)})
write_json(out / "OUTPUT_MANIFEST.json", {"schema": "upper32-improved-output-manifest-v1", "file_count": len(entries), "files": entries})
print(json.dumps({"complete": complete, "passed_consistency": report["passed_consistency"], "counts": counts,
                  "checks": len(checks), "failed_checks": report["failed_check_count"], "errors": len(errors),
                  "wall_seconds": report["timing"]["wall_seconds"], "cpu_seconds": report["timing"]["cpu_seconds"]}), flush=True)
sys.exit(0 if report["passed_consistency"] else 1)
