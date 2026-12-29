"""Fixed saved-word proof; no candidate imports, native calls or target reads."""
from pathlib import Path
from hashlib import sha256
import json
import os
import resource
import stat
import sys
import time
from proof_math import F, obj, tup, array, fword, fraction, approximation, up, ce_defect, context_defect, STATS
from c0_certificate import certify

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "first_analysis_v1"
START, CPU_START = time.monotonic(), time.process_time()
CHECKS, ROWS, CE_ROWS, SCALAR_INPUTS = [], [], [], []


def projected(x):
    if isinstance(x, F):
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if isinstance(x, dict):
        if any(not isinstance(k, str) for k in x):
            raise ValueError("Explicit string report keys")
        return {k: projected(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [projected(v) for v in x]
    return x


def canonical(x):
    return (json.dumps(projected(x), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write(name, value):
    raw = canonical(value)
    if len(raw) > 16 * 1024**2:
        raise ValueError("Fixed output cap")
    with (OUT / name).open("xb") as h:
        h.write(raw); h.flush(); os.fsync(h.fileno())
    if (OUT / name).read_bytes() != raw:
        raise OSError("Analysis output readback")
    return {"name": name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def check(value, name, detail=None):
    CHECKS.append({"name": name, "passed": bool(value), "detail": detail})
    if not value:
        raise ValueError("Saved-word check failed: " + name)


def parse(raw):
    def pairs(xs):
        d = {}
        for k, v in xs:
            if k in d:
                raise ValueError("Duplicate JSON key")
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def read_original(d):
    p = Path(d["path"])
    with p.open("rb") as h:
        a = os.fstat(h.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size > 8 * 1024**2:
            raise ValueError("Bounded saved original")
        raw = h.read(); b = os.fstat(h.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(a) != identity(b) or len(raw) != d["bytes"] or sha256(raw).hexdigest() != d["sha256"]:
        raise ValueError("Original bytes differ or changed")
    return raw


def metrics(rows):
    result = []
    ids = [{k: r[k] for k in ("arm", "path", "action", "row")} for r in rows]
    def add(name, values):
        values = list(zip(ids, values))
        lo, hi = min(values, key=lambda p: p[1]), max(values, key=lambda p: p[1])
        result.append({"name": name, "minimum": lo[1], "minimum_at": lo[0], "minimum_decimal_display": approximation(lo[1]),
                       "maximum": hi[1], "maximum_at": hi[0], "maximum_decimal_display": approximation(hi[1])})
    for name in ("mean_increment", "mean_utility", "covariance", "cross_moment", "z"):
        add("native_" + name + "_absolute_error", [abs(r["native_minus_exact_fields"][name]) for r in rows])
    for name in ("returned_weight_sum_minus_one", "saved_reported_residual_word", "native_z_minus_returned_cross_over_covariance"):
        add(name + "_absolute", [abs(r[name]) for r in rows])
    for name in ("solver_and_RHS_real_equation_defect_bound", "native_field_root_effect_bound", "matrix_split_field_root_effect_bound", "outside_fee_subtraction_error_exact", "total_local_bound_direct", "total_local_bound_split", "total_local_bound_used", "all_real_child_monotonic_margin", "child_lipschitz"):
        add(name, [r[name] for r in rows])
    add("actual_exact_raw_covariance", [r["exact_raw_law_moments"]["covariance"] for r in rows])
    add("actual_native_returned_covariance", [r["native_returned_fields"]["covariance"] for r in rows])
    add("actual_exact_raw_abs_z", [abs(r["exact_raw_law_moments"]["z"]) for r in rows])
    for mode in ("native_fields", "exact_raw_law"):
        add("real_residual_" + mode + "_absolute_upper", [max(map(abs, r["real_residual_interval_given_" + mode])) for r in rows])
    return result


def main():
    raw_binding = (ROOT / "INPUT_BINDING.json").read_bytes()
    binding = parse(raw_binding)
    originals = {k: read_original(d) for k, d in binding["files"].items()}
    before = {k: {"bytes": len(v), "sha256": sha256(v).hexdigest()} for k, v in originals.items()}
    check(len(originals) == 16, "sixteen_pinned_originals")
    write("INPUT_BEFORE.json", before)
    fm, am = parse(originals["original_full_audit_manifest"]), parse(originals["law_application_manifest"])
    check(fm["files"]["COMPLETE_SAVED_OBJECTIVES.words.json"] == before["objectives"], "original_projection_manifest")
    for role, name in (("law_application", "C0_LAW_BINDINGS.json"), ("fees", "ACTUAL_FEE_AND_ETA_WORDS.json"), ("common_box", "COMMON_BOX_AND_MASS_BRIDGE.json")):
        check(am["files"][name] == before[role], "prior_application_manifest_" + role)
    common, law, policy = (parse(originals[k]) for k in ("common_scalars", "law_application", "policies"))
    objectives = obj(parse(originals["objectives"])["actual_objectives"])
    summary = parse(originals["actual_summary"])
    check(len(common["rows"]) == law["completed_rows"] == 20 and law["error"] is None, "twenty_original_law_rows")
    paths = [()]
    for depth in (1, 2):
        paths += [p + ((a, s),) for p in paths.copy() if len(p) == depth - 1 for a in (1, 2) for s in (-1, 1)]
    check(len(paths) == len(set(paths)) == 21, "complete_fixed_topology")
    policies = {tuple(map(tuple, r["path"])): r for r in policy["rows"] if r["tree_kind"] == "dynamic_tree"}
    check(set(policies) == set(paths), "complete_original_log_policy_paths")
    laws = {(tuple(map(tuple, r["path"])), r["action"], r["row"]): r for r in law["complete_prefix"]}
    records, arms = {}, {}
    for arm in ("base_dynamic", "shared_dynamic"):
        o = arms[arm] = obj(objectives[arm])
        steps = {k: obj(v) for k, v in obj(o["fresh_native_steps"]).items()}
        actions = {p: array(v, (2, 3)) for p, v in obj(o["action_values"]).items()}
        values = {p: array(v, (2,)) for p, v in obj(o["values"]).items()}
        check(set(values) == set(actions) == set(paths) and len(steps) == 10, "full_scalar_tree_" + arm)
        for row in common["rows"]:
            p, a, i = tuple(map(tuple, row["path"])), row["action"], row["row"]
            s = steps[p, a]
            scalar = obj(tup(s["scalar_steps"])[i])
            fee, net = tup(s["current_fees"])[i], tup(s["values"])[i]
            rec, inp, (_, _, ym, yp) = certify(row, arm, scalar, fee, net, laws[p, a, i], check)
            check((ym, yp) == (values[p + ((a, -1),)][i], values[p + ((a, 1),)][i])
                  and fword(net) == actions[p][i][a], "saved_child_and_action_wiring", rec["original_scalar_capture"])
            records[arm, p, a, i] = rec; ROWS.append(rec); SCALAR_INPUTS.append(inp)
    check(len(ROWS) == 40, "forty_saved_C0_steps")
    write("C0_ORIGINAL_INPUTS.json", {"original_frame": common["original_frame"], "steps": SCALAR_INPUTS})
    write("C0_CERTIFICATES.json", {"rows": ROWS, "new_native_or_candidate_calls": 0})
    trees, action_inputs = {}, []
    for arm, o in arms.items():
        values = {p: array(v, (2,)) for p, v in obj(o["values"]).items()}
        actions = {p: array(v, (2, 3)) for p, v in obj(o["action_values"]).items()}
        gross = {p: tuple(map(fraction, tup(v))) for p, v in obj(o["gross_exact"]).items()}
        emit = fword(o["emit_fee_f64"])
        errors = {"raw": {}, "normalized": {}}
        for p in sorted(paths, key=lambda p: (-len(p), p)):
            pr = policies[p]
            check(pr["tree_identity"] == o["original_control_tree"], "original_policy_tree_" + arm, p)
            raw = bytes.fromhex(pr["raw_le_hex"])
            check(len(raw) == 48 and sha256(raw).hexdigest() == pr["raw_sha256"], "policy_word_digest", p)
            for i in (0, 1):
                logs = [fword(x, minus_infinity=True) for x in pr["rows"][i]]
                check(b"".join(bytes.fromhex(x["ieee754_le_hex"]) for x in pr["rows"][i]) == raw[24*i:24*(i+1)], "policy_row_bytes", [p, i])
                cert = ce_defect(logs, actions[p][i], values[p][i])
                emit_error = abs(actions[p][i][0] - (gross[p][i] - emit))
                check(0 <= gross[p][i] <= 1 and F(-7, 20) <= values[p][i] <= 1, "saved_quality_and_value_box", [arm, p, i])
                continuations = {"raw": [], "normalized": []}
                if len(p) < 2:
                    for a in (1, 2):
                        r = records[arm, p, a, i]
                        for kind in errors:
                            child = max(errors[kind][p + ((a, s),), i] for s in (-1, 1))
                            continuations[kind].append(up(r["total_local_bound_used"] + r["child_lipschitz"] * child))
                else:
                    check(logs == [F(0), None, None], "forced_Emit_original", [arm, p, i])
                for kind, field in (("raw", "raw_log_CE_error_bound"), ("normalized", "normalized_log_CE_error_bound")):
                    errors[kind][p, i] = up(cert[field] + max([emit_error] + continuations[kind]))
                CE_ROWS.append({"arm": arm, "path": p, "row": i, "policy_capture": pr["capture"], **cert,
                                "emit_conversion_and_subtraction_error_exact": emit_error,
                                "raw_reference_subtree_error_bound": errors["raw"][p, i],
                                "normalized_reference_subtree_error_bound": errors["normalized"][p, i]})
                action_inputs.append({"arm": arm, "path": p, "row": i, "policy_capture": pr["capture"],
                                      "log_policy_words": pr["rows"][i], "action_values": actions[p][i],
                                      "saved_value": values[p][i], "gross_exact": gross[p][i], "emit_fee_word_as_real": emit})
        context, fixed, base, extra = (array(o[k], (2,)) for k in ("context_values", "row_fixed_fee", "base_setup_copy_fee", "extra_root_fee"))
        ndu = fword(o["recursive_ndu"])
        check(F.from_float(summary["actual_objectives"][arm]["recursive_ndu"]) == ndu, "original_summary_NDU_" + arm)
        subtract = [abs(context[i] - (values[()][i] - (base[i] + extra[i]))) for i in (0, 1)]
        cc, ci = context_defect(context, ndu)
        final = {kind: up(cc + max(errors[kind][(), i] + subtract[i] for i in (0, 1))) for kind in errors}
        trees[arm] = {"saved_recursive_ndu_word_as_real": ndu, "ideal_context_law": (F(1, 2), F(1, 2)),
                      "context_CE_error_bound": cc, "context_exponential_residual_interval": ci,
                      "saved_context_values": context, "base_fee_words_as_reals": base, "extra_fee_words_as_reals": extra,
                      "combined_fixed_fee_words_as_reals": fixed, "fee_combination_and_context_subtraction_error_exact": subtract,
                      "raw_log_reference_total_error_bound": final["raw"], "normalized_log_reference_total_error_bound": final["normalized"],
                      "raw_log_reference_NDU_interval": (ndu - final["raw"], ndu + final["raw"]),
                      "normalized_log_reference_NDU_interval": (ndu - final["normalized"], ndu + final["normalized"]),
                      "reference_scope": "Fixed saved coefficients/increments/log policies and exact saved gross qualities. Fees are exact interpretations of separately saved F64 base/extra/emit/refine words. No upstream state/encoder/head or real monetary tariff error is certified."}
    check(len(CE_ROWS) == 84, "eighty_four_saved_action_CE_rows")
    write("ACTION_ORIGINAL_INPUTS.json", {"rows": action_inputs})
    write("ACTION_CE_CERTIFICATES.json", {"rows": CE_ROWS})
    write("TREE_CERTIFICATES.json", trees)
    weight_errors = [abs(x) for r in ROWS for x in r["returned_weight_differences"]]
    check(sum(x != 0 for x in weight_errors) == 8 and max(weight_errors) == F(1, 1 << 54), "eight_of_eighty_original_weight_differences")
    gain = trees["shared_dynamic"]["saved_recursive_ndu_word_as_real"] - trees["base_dynamic"]["saved_recursive_ndu_word_as_real"]
    gain_intervals = {}
    for mode in ("raw_log", "normalized_log"):
        err = sum(trees[a][mode + "_reference_total_error_bound"] for a in trees)
        gain_intervals[mode] = gain - err, gain + err
    after = {k: read_original(d) for k, d in binding["files"].items()}
    after_pins = {k: {"bytes": len(v), "sha256": sha256(v).hexdigest()} for k, v in after.items()}
    check(after_pins == before, "all_original_inputs_unchanged")
    write("INPUT_AFTER.json", after_pins)
    result = {"schema": "ndu.c0-saved-word-stability.result.v1", "passed": True,
              "input_binding_sha256": sha256(raw_binding).hexdigest(),
              "analysis_source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(ROOT.glob('*.py'))},
              "source_candidates_imported": 0, "new_models_native_FD_VJP_targets": 0,
              "law_rows": 20, "C0_steps": 40, "normalized_weight_words": 80, "different_normalized_weight_words": 8,
              "maximum_weight_difference": max(weight_errors),
              "nonunit_real_sums_of_returned_normalized_words": sum(r["returned_weight_sum_minus_one"] != 0 for r in ROWS),
              "reported_zero_normalization_residual_but_nonunit_real_sum": sum(r["returned_weight_sum_minus_one"] != 0 and r["native_reported_normalization_residual"] == 0 for r in ROWS),
              "reported_zero_cubic_residual_words": sum(r["saved_reported_residual_word"] == 0 for r in ROWS),
              "reported_zero_but_real_residual_excludes_zero": sum(r["saved_reported_residual_word"] == 0 and not r["real_residual_interval_given_native_fields"][0] <= 0 <= r["real_residual_interval_given_native_fields"][1] for r in ROWS),
              "action_CE_rows": len(CE_ROWS), "context_CE_rows": 2, "metrics": metrics(ROWS), "tree_reports": trees,
              "saved_shared_minus_base": gain, "frozen_scalar_reference_difference_intervals": gain_intervals,
              "all_neural_IEEE_graph_certified": False, "coefficient_state_feature_generation_error_certified": False,
              "cubic_iteration_error_separately_identifiable": False,
              "cubic_residual_scope": "Real saved-coefficient equation at the saved pre-fee root; includes unseparated RHS-formation and solver effects.",
              "exponential_proof": {**STATS, "terms": 96, "dyadic_bits": 200, "platform_exp_log_tanh_calls": 0},
              "checks": len(CHECKS), "all_checks_passed": all(c["passed"] for c in CHECKS)}
    write("RESULT.json", result)
    return result


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    sys.set_int_max_str_digits(40000)
    OUT.mkdir(exist_ok=False)
    error = None
    try:
        main()
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        write("FAILURE.json", {"error": error, "completed_C0_rows": len(ROWS), "completed_CE_rows": len(CE_ROWS)})
    finally:
        write("CHECKS.json", CHECKS)
        write("PROCESS.json", {"error": error, "passed": error is None,
                               "wall_seconds": time.monotonic() - START, "process_cpu_seconds": time.process_time() - CPU_START,
                               "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                               "new_model_native_target_calls": 0})
        files = {}
        for p in sorted(OUT.iterdir()):
            if p.is_file():
                raw = p.read_bytes(); files[p.name] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
        write("FILE_MANIFEST.json", {"files": files})
    if error is not None:
        raise SystemExit(json.dumps(error))
    print(json.dumps({"passed": True, "C0_steps": 40, "action_CE_rows": 84, "checks": len(CHECKS), "wall_seconds": time.monotonic() - START}))
