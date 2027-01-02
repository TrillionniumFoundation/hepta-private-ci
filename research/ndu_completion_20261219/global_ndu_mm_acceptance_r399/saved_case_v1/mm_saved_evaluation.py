"""One fixed saved-data MM comparison and bounded algebraic checks."""
from fractions import Fraction as F
import hashlib
import json

from mm_acceptance import certify_edit, finite_scale_truncation_bound


def wire(value):
    if type(value) is F:
        return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}
    if type(value) in (tuple, list):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {str(k): wire(v) for k, v in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError("unretained wire type")


def digest(value):
    data = json.dumps(wire(value), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def rational(value):
    if type(value) is not dict:
        raise ValueError("exact rational object")
    if set(value) == {"numerator_hex", "denominator_hex"}:
        n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
    elif set(value) == {"numerator", "denominator"}:
        n, d = int(value["numerator"]), int(value["denominator"])
    else:
        raise ValueError("exact rational wire")
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > 256:
        raise ValueError("input rational bound")
    return F(n, d)


def band(value):
    return value, value


def comparison(evidence, family, binding):
    shared = {
        "input_law": digest(evidence["input_law"]),
        "terminal_contract": digest(evidence["terminal_contract"]),
        "cost_contract": digest(evidence["cost_contract"]),
        "units": digest(evidence["units"]),
    }
    result = {"schema": "hepta.global-ndu.mm-comparison.v1", "objective_family": family}
    for role in ("baseline", "candidate"):
        result[role] = dict(shared)
        for key in ("policy", "execution_law", "moment_evidence"):
            result[role][key] = digest(evidence[role][key])
    result["baseline_anchor_evidence"] = digest(evidence["baseline"]["moment_evidence"])
    errors = {"G_discrepancy": F(0), "scope": "same exact finite laws, no population claim"}
    evidence["error_evidence"] = errors
    result["evaluation_error_evidence"] = (digest(errors), digest(errors))
    evidence["parameter_freeze"] = binding
    result["parameter_freeze"] = digest(binding)
    return result


def evaluate(inputs, manifest, output):
    prior, producer = inputs["PRIOR_NDU_RESULT.json"], inputs["PRODUCER_RESULT.json"]
    proof, config = inputs["INDEPENDENT_PRIOR_REVIEW.json"], inputs["CASE_CONFIG.json"]
    if prior["status"] != "PASS" or producer["status"] != "COMPLETE":
        raise ValueError("completed originals required")
    if proof["passed"] is not True or proof["count"] != 25:
        raise ValueError("retained independent moment/root join")
    if proof["result"] != manifest["files"]["inputs/PRIOR_NDU_RESULT.json"]:
        raise ValueError("independent review binds this whole previous result")
    calc = prior["saved_calculation"]
    if calc["status"] != "COMPLETE" or calc["objective"]["law"] != config["law"]:
        raise ValueError("same finite law required")
    if calc["objective"]["includes_computation_fees"] is not False:
        raise ValueError("quality-only scope")
    rows = producer["exact_delivered_gain"]["per_window"]
    if len(rows) != config["expected_window_count"] or len(rows) != 34:
        raise ValueError("fixed original 34 windows")
    moments = {}
    for role, field in (("copy", "copy_mse"), ("delivered", "delivered_mse")):
        payoffs = tuple(-F(1, 4) - rational(row[field]) for row in rows)
        if any(not -F(5, 4) <= y <= -F(1, 4) for y in payoffs):
            raise ValueError("observed payoff outside fixed box")
        mean = sum(payoffs, F(0)) / 34
        second = sum((y * y for y in payoffs), F(0)) / 34
        variance = second - mean * mean
        recorded = calc["arithmetic"]["values"][role]
        for key, value in (("mean", mean), ("second_moment", second), ("variance", variance)):
            if rational(recorded[key]) != value:
                raise ValueError("exact original moment disagreement: " + role + ":" + key)
        moments[role] = {"payoffs": payoffs, "mean": mean, "second": second, "variance": variance}
    old, new = moments["copy"], moments["delivered"]
    roots = tuple(rational(calc["arithmetic"]["values"]["copy"][k]) for k in ("root_lower", "root_upper"))
    common = {"beta": F(1, 4), "delta": F(1), "eta": old["mean"], "scale": F(1),
              "payoff_box": (-F(5, 4), -F(1, 4)), "error_old": F(0),
              "error_new": F(0), "threshold": F(0)}
    evidence = {
        "input_law": {"law": config["law"], "uniform_count": 34,
                      "windows": [[r["capture"], r["window_start"]] for r in rows],
                      "generation_inputs": producer["generation_inputs"]},
        "terminal_contract": {"payoff": "-1/4 - exact MSE of delivered FP32",
                              "scalar_count_per_window": 12288, "beta": F(1, 4), "delta": F(1)},
        "cost_contract": {"scope": "finite empirical quality only", "all_computation_fees_excluded": True},
        "units": {"quality": "squared normalized pixel", "offset": F(1, 4)},
        "baseline": {"policy": {"operation": "repeat final observed frame four times"},
                     "execution_law": {"producer": manifest["files"]["inputs/PRODUCER_RESULT.json"], "role": "COPY"},
                     "moment_evidence": old},
        "candidate": {"policy": {"frozen_policy": inputs["FROZEN_POLICY.json"],
                                "generation": producer["new_output_policy_generation"]},
                      "execution_law": {"producer": manifest["files"]["inputs/PRODUCER_RESULT.json"], "role": "DELIVERED32"},
                      "moment_evidence": new},
    }
    output["finite_law_binding"] = evidence
    output["moments"] = moments
    output["cases"] = []

    def run_case(name, args, ev, expected, expected_g=None, expected_lower=None):
        row = {"name": name, "inputs": args, "evidence": ev, "journal": {}, "result": None}
        output["cases"].append(row)
        binding = {"configuration": manifest["files"]["inputs/CASE_CONFIG.json"],
                   "name": name, "auxiliary_parameters": args}
        args = dict(args)
        args["comparison"] = comparison(ev, "global_terminal_empirical_quality", binding)
        row["comparison"] = args["comparison"]
        result = certify_edit(**args, journal=row["journal"])
        row["result"] = result
        if result["accepted_under_declared_assumptions"] is not expected:
            raise AssertionError("unexpected strict acceptance: " + name)
        if row["journal"]["checked_operations"] != 48:
            raise AssertionError("fixed 48-operation call graph")
        if expected_g is not None and result["surrogate_G_difference"] != expected_g:
            raise AssertionError("signed auxiliary difference")
        if expected_lower is not None and result["actual_J_gain_lower"] != expected_lower:
            raise AssertionError("anchor/error lower bound")
        return result

    args = dict(common, old_mean=band(old["mean"]), old_second=band(old["second"]),
                new_mean=band(new["mean"]), new_second=band(new["second"]),
                baseline_actual_mean=band(old["mean"]), baseline_actual_variance=band(old["variance"]),
                baseline_root=roots)
    result = run_case("fixed_video", args, evidence, True)
    if not F(0) < result["actual_J_gain_lower"] <= rational(calc["difference"]["lower"]):
        raise AssertionError("MM lower bound versus independently bounded exact J gain")

    def synthetic(name, old_m, old_q, new_m, new_q, delta=F(1), beta=F(1, 2),
                  eta=-F(1, 2), scale=F(1), root=(F(1), F(1)), threshold=F(0)):
        args = dict(beta=beta, delta=delta, eta=eta, scale=scale, payoff_box=(F(-1), F(0)),
                    error_old=F(0), error_new=F(0), threshold=threshold,
                    old_mean=band(old_m), old_second=band(old_q), new_mean=band(new_m),
                    new_second=band(new_q), baseline_actual_mean=band(old_m),
                    baseline_actual_variance=band(old_q-old_m*old_m), baseline_root=root)
        ev = {"input_law": {"kind": "paper finite-law example", "case": name},
              "terminal_contract": {"beta": beta, "delta": delta, "common_box": [-1, 0]},
              "cost_contract": {"kind": "explicit net scalar payoff"},
              "units": {"kind": "dimensionless paper example"}}
        for role, m, q in (("baseline", old_m, old_q), ("candidate", new_m, new_q)):
            ev[role] = {"policy": {"case": name, "role": role},
                        "execution_law": {"case": name, "role": role, "mean": m, "second": q},
                        "moment_evidence": {"mean": m, "second": q}}
        return args, ev

    args, ev = synthetic("small_delta_truncation", -F(1, 2), F(1, 2),
                         -F(1025, 2048), F(1025, 2048)**2, delta=F(1, 2**20),
                         scale=F(64), root=(F(512), F(513)))
    ev["baseline"]["execution_law"]["atoms"] = [F(-1), F(0)]
    ev["candidate"]["execution_law"]["atoms"] = [-F(1025, 2048)]
    run_case("small_delta_truncation", args, ev, False,
             (F(524287, 2**30), F(524287, 2**30)), -F(282117, 2**30))
    args, ev = synthetic("strict_equality", -F(1, 2), F(1, 4), -F(1, 4), F(1, 16),
                         threshold=F(15, 64))
    run_case("strict_equality", args, ev, False, (F(15, 64), F(15, 64)), F(15, 64))
    args, ev = synthetic("net_fee_degradation", -F(1, 2), F(1, 4), -F(9, 16), F(81, 256))
    ev["candidate"]["execution_law"].update(quality=-F(7, 16), fee=F(1, 8))
    run_case("net_fee_degradation", args, ev, False, (-F(65, 1024), -F(65, 1024)), -F(65, 1024))
    args, ev = synthetic("negative_mean_coefficient", -F(1, 2), F(1, 4),
                         -F(1, 4), F(1, 16), beta=F(4), eta=F(-1))
    args["new_mean"], args["new_second"] = (-F(1, 2), -F(1, 4)), (F(1, 16), F(1, 4))
    ev["candidate"]["moment_evidence"]["intervals"] = [args["new_mean"], args["new_second"]]
    run_case("negative_mean_coefficient", args, ev, False, (-F(3, 4), F(3, 8)), -F(5, 4))
    output["truncation"] = []
    for name, delta, expected in (("covered", F(1), F(0)), ("small_delta_uncovered", F(1, 2**20), F(1, 1024))):
        row = {"name": name, "journal": {}, "result": None}
        output["truncation"].append(row)
        row["result"] = finite_scale_truncation_bound(beta=F(1, 2), delta=delta,
                            payoff_box=(F(-1), F(0)), maximum=F(64), journal=row["journal"])
        if row["result"]["unrestricted_to_restricted_loss_upper"] != expected:
            raise AssertionError("finite-scale accounting")
    output.update(status="COMPLETE", new_model_calls=0, optimizer_calls=0, isqrt_calls=0,
                  test_policy_selections=0, policy_activation=False, actual_fee_admission=False,
                  H36_improvement_claimed=False, future_population_claimed=False)
