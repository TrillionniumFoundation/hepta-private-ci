"""One bounded global proposal with exact original and shared-root checks."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import signal
import stat
import sys
import time
import warnings
from fractions import Fraction as F

BEGIN = time.monotonic()
FROZEN_SHA = "fc200321e333702e99c0bfde407270bd67105cc0540cb181dc5642bc8900b34e"
MATRIX_SHA = "2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79"
SCHEMA = "hepta.continuous-policy-root-coupling.request.v1"
O = None


def initial_pin(pin):
    if type(pin) is not dict or set(pin) != {"path", "bytes", "sha256"} or type(pin["bytes"]) is not int or not 0 <= pin["bytes"] <= 131072:
        raise ValueError("initial_pin_shape")
    p = Path(pin["path"])
    st = p.lstat()
    if not p.is_absolute() or not stat.S_ISREG(st.st_mode) or st.st_size != pin["bytes"]:
        raise ValueError("initial_pin_regular")
    with p.open("rb") as f:
        raw = f.read(131073)
    if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("initial_pin_identity")
    return raw


def load_frozen(pin):
    initial_pin(pin)
    if pin["sha256"] != FROZEN_SHA:
        raise ValueError("frozen_v3_identity")
    spec = importlib.util.spec_from_file_location("ndu_frozen_slack_v3_definitions", pin["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.START = BEGIN
    return module


def prepare(request):
    O.need(type(request) is dict and set(request) == {"schema", "source", "frozen_source", "base_input", "output"}, "request_fields")
    O.need(request["schema"] == SCHEMA and request["source"]["path"] == str(Path(__file__).resolve()), "new_source_identity")
    O.read_pin(request["source"], 131072)
    base_request = O.parse(O.read_pin(request["base_input"], 16384))
    O.need(base_request["source"] == request["frozen_source"], "same_frozen_definitions_as_base_request")
    matrix, baseline, problems = O.admit(base_request)
    O.need(O.MATRIX_SHA == MATRIX_SHA, "same_frozen_matrix_identity")
    features = O.parse(O.read_pin(base_request["data"]["FEATURE_CONDITIONS.json"]))
    roots = [r for r in features["nodes"] if r["node"] == 0]
    O.need(len(roots) == 8 and [r["context"] for r in roots] == list(range(8)), "root_feature_order")
    feature_values = [[O.q(v) for v in r["reduced_feature18"]] for r in roots]
    O.need(all(len(v) == 18 and v[16:] == [F(1), F(1)] for v in feature_values), "root_remaining_and_affine_constant")
    # The 22-word suffix is r=1, 1-r=0 and four observed mask ones.
    suffix = "0000803f000000000000803f0000803f0000803f0000803f"
    O.need(all(len(r["feature_f32_hex"]) == 176 and r["feature_f32_hex"].endswith(suffix) for r in roots), "same_root_mask_and_budget_words")
    new_rows, pairs = [], []
    for c in range(8):
        for d in range(c + 1, 8):
            distance = O.total(abs(O.sub(x, y)) for x, y in zip(feature_values[c][:16], feature_values[d][:16]))
            bound = O.mul(F(33, 16), distance)
            pairs.append({"contexts": [c, d], "h16_l1": O.pair(distance), "q_coordinate_bound": O.pair(bound)})
            for a in range(5):
                for sign in (1, -1):
                    new_rows.append({"kind": "shared_root_lipschitz", "contexts": [c, d], "action": a, "sign": sign,
                                     "rhs": O.pair(-bound), "terms": [[45 * c + a, str(sign), "1"], [45 * d + a, str(-sign), "1"]]})
    O.need(len(new_rows) == 280, "exact_280_root_couplings")
    coupled = dict(matrix)
    coupled["schema"] = "hepta.continuous-policy-root-coupling.matrix.v1"
    coupled["F"] = matrix["F"] + new_rows
    coupled["base_matrix_sha256"] = MATRIX_SHA
    coupled["root_coupling"] = {"coefficient": ["33", "16"], "pairs": pairs, "new_rows": 280,
                                "scope": "necessary exact-real box4 head constraints; no general F32 error theorem"}
    coupled["global_common_slack_aggregation"] = "one coupled global LP; not minimum of independent root optima"
    rows = {name: [{"coeff": O.sparse(r), "rhs": O.q(r["rhs"])} for r in coupled[name]] for name in ("E", "F", "A")}
    numeric_F = [None] * 1832
    transforms = []
    for p in problems:
        for r, numeric in zip(p["F"], p["numeric_F"]):
            numeric_F[r["index"]] = {"coeff": {45 * p["context"] + j: v for j, v in numeric["coeff"].items()}, "rhs": numeric["rhs"]}
        for t in p["quality_transforms"]:
            transforms.append({"index": p["F"][t["local_F_index"]]["index"], "scale": t["scale"], "kappa": t["kappa"],
                               "flow_indices": [p["E"][i]["index"] for i in p["flow"]]})
    O.need(all(r is not None for r in numeric_F) and len(transforms) == 32, "numeric_original_row_map")
    numeric_F += rows["F"][1832:]
    d = [O.q(v) for v in matrix["layers"]["binary64_margin_counterpart"]]
    base_u = [O.q(v) for v in baseline["occupancy"]]
    return coupled, rows, numeric_F, transforms, problems, d, base_u


def primal_values(rows, d, u):
    O.need(len(u) == 360 and all(v >= 0 for v in u), "global_primal_nonnegative")
    e = [O.sub(O.dot(r["coeff"], u), r["rhs"]) for r in rows["E"]]
    f = [O.sub(O.dot(r["coeff"], u), r["rhs"]) for r in rows["F"]]
    O.need(all(v == 0 for v in e) and all(v >= 0 for v in f), "global_primal_E_and_all_2112_F")
    a = [O.sub(O.dot(r["coeff"], u), rhs) for r, rhs in zip(rows["A"], d)]
    tau = min(a)
    for v in u + [tau]:
        O.bound(v, 512)
    return {"occupancy": O.pairs(u), "tau": O.pair(tau), "E_residuals": O.pairs(e), "F_slacks": O.pairs(f),
            "A_minus_d": O.pairs(a)}, tau


def propose_primal(rows, d, baseline, raw_x):
    base_record, base_tau = primal_values(rows, d, baseline)
    try:
        if raw_x is None or len(raw_x) != 361:
            raise O.MissingNumerical("missing_global_primal")
        raw = [O.finite_fraction(v) for v in raw_x]
    except O.MissingNumerical as exc:
        return base_record, {"selected": "baseline", "reason": str(exc)}
    trial = [F(0)] * 360
    for c in range(8):
        start = 45 * c
        trial[start:start + 4] = [O.grid(raw[start + a]) for a in range(4)]
        trial[start + 4] = O.sub(F(1), O.total(trial[start:start + 4]))
        for a0 in range(4):
            n0, n1 = 1 + 2 * a0, 2 + 2 * a0
            child = [O.grid(O.div(O.add(raw[start + n0 * 5 + a], raw[start + n1 * 5 + a]), F(2))) for a in range(4)]
            child.append(O.sub(O.div(trial[start + a0], F(2)), O.total(child)))
            trial[start + n0 * 5:start + n0 * 5 + 5] = child
            trial[start + n1 * 5:start + n1 * 5 + 5] = child
    O.need(all(O.dot(r["coeff"], trial) == r["rhs"] for r in rows["E"]), "reconstructed_flow_alias")
    trial_slack = trial + [O.sub(O.dot(r["coeff"], trial), r["rhs"]) for r in rows["F"]]
    base_slack = baseline + [O.q(v) for v in base_record["F_slacks"]]
    t, limiting = F(1), []
    for i, (b, v) in enumerate(zip(base_slack, trial_slack)):
        if v < 0:
            candidate = O.div(b, O.sub(b, v))
            if candidate < t:
                t, limiting = candidate, [i]
            elif candidate == t:
                limiting.append(i)
    O.need(0 <= t <= 1, "global_segment_fraction")
    u = [O.add(O.mul(O.sub(F(1), t), b), O.mul(t, v)) for b, v in zip(baseline, trial)]
    record, tau = primal_values(rows, d, u)
    chosen = record if tau >= base_tau else base_record
    return chosen, {"selected": "common_global_segment" if tau >= base_tau else "baseline", "t": O.pair(t),
                    "limiting_nonnegative_then_F_rows": limiting, "trial_occupancy": O.pairs(trial),
                    "baseline_tau": O.pair(base_tau), "segment_tau": O.pair(tau)}


def dual_values(rows, d, y, z, lam):
    ey, fz, al = [O.transpose(rows[k], weights, 360) for k, weights in (("E", y), ("F", z), ("A", lam))]
    w = [O.sub(O.sub(e, f), a) for e, f, a in zip(ey, fz, al)]
    B = O.sub(O.sub(O.total(O.mul(r["rhs"], v) for r, v in zip(rows["E"], y)),
                    O.total(O.mul(r["rhs"], v) for r, v in zip(rows["F"], z))), O.total(O.mul(v, k) for v, k in zip(d, lam)))
    return w, B


def propose_dual(rows, d, transforms, problems, raw_eq, raw_ineq):
    try:
        if raw_eq is None or raw_ineq is None or len(raw_eq) != 232 or len(raw_ineq) != 2136:
            raise O.MissingNumerical("missing_global_dual")
        y = [-O.grid(O.finite_fraction(v)) for v in raw_eq]
        zs = [-O.grid(O.finite_fraction(v)) for v in raw_ineq[:2112]]
        ls = [-O.grid(O.finite_fraction(v)) for v in raw_ineq[2112:]]
    except O.MissingNumerical as exc:
        return None, {"reason": str(exc)}
    z, lam = [max(F(0), v) for v in zs], [max(F(0), v) for v in ls]
    normalizer = O.total(lam)
    if normalizer == 0:
        return None, {"reason": "zero_lambda_sum"}
    y, z, lam = ([O.div(v, normalizer) for v in vector] for vector in (y, z, lam))
    for t in transforms:
        z[t["index"]] = O.div(z[t["index"]], t["scale"])
        shift = O.mul(t["kappa"], z[t["index"]])
        for i in t["flow_indices"]:
            y[i] = O.add(y[i], shift)
    before_w, before_B = dual_values(rows, d, y, z, lam)
    epsilons = []
    for p in problems:
        c = p["context"]
        epsilon = max(F(0), -min(before_w[45 * c:45 * c + 45]))
        epsilons.append(epsilon)
        for i in p["flow"]:
            global_index = p["E"][i]["index"]
            y[global_index] = O.add(y[global_index], O.mul(F(2) if i == p["root_flow"] else F(1), epsilon))
    w, B = dual_values(rows, d, y, z, lam)
    O.need(all(v >= 0 for v in z + lam + w) and O.total(lam) == 1, "global_dual_all_original_and_coupled_columns")
    O.need(O.sub(B, before_B) == O.mul(F(2), O.total(epsilons)), "global_dual_upper_increment_2_sum_epsilon")
    O.need(w == [O.add(v, O.mul(F(2) if j % 45 == 4 else F(1), epsilons[j // 45])) for j, v in enumerate(before_w)], "all_360_repaired_columns")
    for v in y + z + lam:
        O.bound(v, 512)
    O.bound(B, 4096)
    return {"y": O.pairs(y), "z": O.pairs(z), "lambda": O.pairs(lam), "upper": O.pair(B), "column_slacks": O.pairs(w)}, {
        "normalizer": O.pair(normalizer), "negative_z_clipped": sum(v < 0 for v in zs), "negative_lambda_clipped": sum(v < 0 for v in ls),
        "epsilons_per_root": O.pairs(epsilons), "columns_before_repair": O.pairs(before_w), "upper_before_repair": O.pair(before_B),
        "upper_increment": O.pair(O.mul(F(2), O.total(epsilons)))}


def numerical_proposal(rows, numeric_F, d, directory):
    O.work()
    eq = [[float(r["coeff"].get(j, F(0))) for j in range(360)] + [0.0] for r in rows["E"]]
    ub = [[-float(r["coeff"].get(j, F(0))) for j in range(360)] + [0.0] for r in numeric_F]
    ub += [[-float(r["coeff"].get(j, F(0))) for j in range(360)] + [1.0] for r in rows["A"]]
    eb = [float(r["rhs"]) for r in rows["E"]]
    fb = [-float(r["rhs"]) for r in numeric_F] + [-float(v) for v in d]
    options = dict(O.OPTIONS)
    options["time_limit"] = 25.0
    import numpy
    import scipy
    from scipy.optimize import linprog
    O.need(numpy.__version__ == "2.3.5" and scipy.__version__ == "1.17.0", "frozen_imported_versions")
    started_wall, started_cpu = time.monotonic(), time.process_time()
    result, exception = None, None
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            O.COUNTS["solver_calls_entered"] += 1
            result = linprog([0.0] * 360 + [-1.0], A_ub=ub, b_ub=fb, A_eq=eq, b_eq=eb,
                             bounds=[(0.0, None)] * 360 + [(None, None)], method="highs-ds", options=options)
            O.COUNTS["solver_calls_returned"] += 1
        except Exception as exc:
            exception = {"type": type(exc).__name__, "message": str(exc)}
        warning_records = [{"category": type(w.message).__name__, "message": str(w.message)} for w in seen]
    record = {"schema": "hepta.continuous-policy-root-coupling.numerical.v1", "method": "highs-ds", "options": options,
              "Aeq_hex": [[[j, v.hex()] for j, v in enumerate(row) if v != 0] for row in eq], "beq_hex": [v.hex() for v in eb],
              "Aub_hex": [[[j, v.hex()] for j, v in enumerate(row) if v != 0] for row in ub], "bub_hex": [v.hex() for v in fb],
              "objective": [0] * 360 + [-1], "tau_free": True, "occupancy_nonnegative": True,
              "result": None if result is None else O.solver_record(result), "exception": exception, "warnings": warning_records,
              "CPU_seconds": time.process_time() - started_cpu, "wall_seconds": time.monotonic() - started_wall,
              "status_is_not_an_exact_proof": True}
    O.publish(directory, "NUMERICAL.json", record, sealing=True)
    O.COUNTS["numerical_records_saved"] += 1
    for w in warning_records:
        text = w["message"]
        if not (text.startswith("Unrecognized options detected:") and "'threads': 1" in text and "'parallel': False" in text
                and text.endswith("These will be passed to HiGHS verbatim.")):
            raise O.Limited("unconfirmed_solver_option_warning")
    if exception is not None:
        raise O.Limited("preserved_solver_exception:" + exception["type"])
    O.work()
    return result


def main():
    global O
    directory, owned, runtime = None, False, {}
    status, reason, exit_code, postimages = "UNKNOWN_PREFIX", None, 1, False
    try:
        raw_request = sys.stdin.buffer.read(16385)
        if len(raw_request) > 16384:
            raise ValueError("request_size")
        request = json.loads(raw_request, parse_constant=lambda v: (_ for _ in ()).throw(ValueError("nonfinite_json")))
        O = load_frozen(request["frozen_source"])
        runtime = O.configure_resources()
        O.COUNTS["global_certificates_saved"] = 0
        matrix, rows, numeric_F, transforms, problems, d, baseline = prepare(request)
        O.need((len(rows["E"]), len(rows["F"]), len(rows["A"])) == (232, 2112, 24), "coupled_matrix_shape")
        base_record, base_tau = primal_values(rows, d, baseline)
        directory = Path(request["output"])
        O.need(directory.is_absolute() and not directory.exists() and not directory.is_symlink(), "new_output")
        directory.mkdir(mode=0o700)
        owned = True
        versions = {name: O.importlib.metadata.version(name) for name in ("numpy", "scipy")}
        O.need(versions == {"numpy": "2.3.5", "scipy": "1.17.0"}, "frozen_package_metadata")
        matrix_sha = hashlib.sha256(O.canonical(matrix)).hexdigest()
        O.publish(directory, "ADMISSION.json", {"schema": "hepta.continuous-policy-root-coupling.admission.v1",
                  "source": request["source"], "frozen_definitions": request["frozen_source"],
                  "request_sha256": hashlib.sha256(raw_request).hexdigest(), "base_matrix_sha256": MATRIX_SHA,
                  "coupled_matrix_sha256": matrix_sha, "input_pins": O.INPUT_PINS, "runtime": runtime, "packages": versions,
                  "frozen_main_or_old_eight_calls_invoked": False, "max_global_LP_calls": 1, "baseline_tau": O.pair(base_tau),
                  "shared115_or_actual_float_feasibility_claim": None}, 131072)
        O.publish(directory, "COUPLED_MATRIX.json", matrix)
        O.publish(directory, "COUPLING.json", {"schema": "hepta.continuous-policy-root-coupling.rows.v1",
                  "coupled_matrix_sha256": matrix_sha, "description": matrix["root_coupling"],
                  "rows": matrix["F"][1832:], "baseline_slacks": base_record["F_slacks"][1832:],
                  "child_cross_context_linear_couplings_added": 0}, 131072)
        result = numerical_proposal(rows, numeric_F, d, directory)
        primal, primal_details = propose_primal(rows, d, baseline, result.x)
        dual, dual_details = propose_dual(rows, d, transforms, problems,
                        getattr(getattr(result, "eqlin", None), "marginals", None),
                        getattr(getattr(result, "ineqlin", None), "marginals", None))
        lower = O.q(primal["tau"])
        upper = None if dual is None else O.bound(F(int(dual["upper"][0]), int(dual["upper"][1])))
        O.need(upper is None or upper >= lower, "global_weak_duality")
        O.publish(directory, "EXACT_CERTIFICATE.json", {"schema": "hepta.continuous-policy-root-coupling.certificate.v1",
                  "coupled_matrix_sha256": matrix_sha, "layer": "binary64_margin_counterpart", "row_counts": [232, 2112, 24],
                  "primal": primal, "dual": dual, "primal_reconstruction": primal_details, "dual_reconstruction": dual_details,
                  "all_original_quality_rows": 32, "root_coupling_rows": 280,
                  "per_export_vector_bits_max": 512, "global_objective_bits_max": 4096})
        O.COUNTS["global_certificates_saved"] += 1
        O.unchanged_inputs()
        postimages = True
        O.need(O.COUNTS["solver_calls_entered"] == O.COUNTS["solver_calls_returned"] == O.COUNTS["numerical_records_saved"] == O.COUNTS["global_certificates_saved"] == 1, "one_complete_call_and_certificate")
        status = "COUPLED_LP_PROPOSAL_AND_EXACT_CHECKS_COMPLETE"
        O.publish(directory, "RESULT.json", {"schema": "hepta.continuous-policy-root-coupling.result.v1", "status": status,
                  "coupled_matrix_sha256": matrix_sha, "lower": O.pair(lower), "upper": None if upper is None else O.pair(upper),
                  "gap": None if upper is None else O.pair(O.sub(upper, lower)),
                  "exact_margin_outer_feasible": True if lower >= 0 else None,
                  "exact_margin_outer_infeasible": True if upper is not None and upper < 0 else None,
                  "exact_outer_optimum_closed": upper is not None and upper == lower,
                  "shared115_feasibility": None, "actual_float_gate_feasibility": None, "actual_float_error_bound": None,
                  "global_mean_factor_applied": False, "counts": dict(O.COUNTS)}, 131072)
        exit_code = 0
    except Exception as exc:
        reason = type(exc).__name__ + ":" + str(exc)
        if O is not None and isinstance(exc, (O.Limited, MemoryError)):
            status = "UNKNOWN_RESOURCE_OR_NUMERICAL_LIMIT"
        elif isinstance(exc, ValueError) or (O is not None and isinstance(exc, O.Rejected)):
            status = "REJECTED_INPUT_OR_EXACT_CHECK"
        elif isinstance(exc, OSError):
            status = "UNKNOWN_IO_OR_PUBLICATION"
        else:
            status = "UNKNOWN_IMPLEMENTATION"
    primary = {"status": status, "reason": reason, "exit_code": exit_code, "counts": {} if O is None else dict(O.COUNTS)}
    publication_complete = False
    try:
        if O is None or not owned or O.UNSEALED:
            raise RuntimeError("publication_not_sealable")
        O.publish(directory, "RECEIPT.json", {"schema": "hepta.continuous-policy-root-coupling.receipt.v1",
                  "status": status, "reason": reason, "complete": exit_code == 0, "counts": dict(O.COUNTS),
                  "input_pins": O.INPUT_PINS, "input_before_after_verified": postimages, "runtime": runtime,
                  "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - BEGIN,
                  "maxrss_bytes_linux": O.resource.getrusage(O.resource.RUSAGE_SELF).ru_maxrss * 1024,
                  "model_exp_log_rank_calls": 0, "old_solver_main_calls": 0, "old_per_root_solver_calls": 0,
                  "fraction_operation_counter_scope": "inherited checked wrappers only; not all arithmetic or HiGHS operations",
                  "normal_exit0_full_manifest_required": True}, 131072, sealing=True)
        O.seal_inventory(directory)
        O.publish(directory, "MANIFEST.json", {"schema": "hepta.continuous-policy-root-coupling.manifest.v1", "files": list(O.FILES),
                  "manifest_excludes_itself": True, "normal_exit0_and_full_manifest_required": True}, 131072, sealing=True)
        O.seal_inventory(directory)
        O.need(exit_code != 0 or len(O.FILES) == 8, "complete_eight_outputs")
        publication_complete = True
    except Exception as exc:
        status, reason, exit_code = "UNKNOWN_PUBLICATION_PREFIX", type(exc).__name__ + ":" + str(exc), 1
    signal.alarm(0)
    print(json.dumps({"status": status, "reason": reason, "primary": primary, "publication_complete": publication_complete,
                      "files": 0 if O is None else len(O.FILES), "bytes": 0 if O is None else sum(f["bytes"] for f in O.FILES),
                      "exit_code": exit_code}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
