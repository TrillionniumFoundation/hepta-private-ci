"""One predeclared T6 attempt; candidate calls are never retried after ambiguity."""
import json
import math
from fractions import Fraction
from pathlib import Path
import resource
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "t4" / "source"))
from ndu_model import credit_gradient, bellman_sensitivity, evaluate, family, worlds
from native_journal import JournaledNativeUpdates
from native_updates import S
from interval_model import acceptance_certificate, fixed_checks, subtract, training_bounds


def validate_protocol(protocol, regression):
    required = {"id","scope","replicate_seeds","methods","regression_seeds","horizon",
        "training_worlds","assessment_worlds","training_seed_offset","assessment_seed_offset",
        "initial_parameters_q32","initial_step_q32","minimum_step_q32","delta_bound_q32",
        "parameter_bound_q32","max_candidate_proposals_per_fit","gradient_absolute_limit",
        "native_image_sha256","maximum_native_calls","adaptive_acceptance","production_claims"}
    missing = required-set(protocol)
    if missing:
        raise ValueError("Missing protocol fields before any native call: "+str(sorted(missing)))
    if (protocol["replicate_seeds"]!=list(range(276001,276025))
            or protocol["regression_seeds"]!=[275001,275005,275024]
            or protocol["methods"]!=["fixed_normalized","monotone_backtracking"]):
        raise ValueError("Unexpected frozen seeds or arms")
    if (protocol["horizon"],protocol["training_worlds"],protocol["assessment_worlds"],
            protocol["max_candidate_proposals_per_fit"])!=(10,12,32,48):
        raise ValueError("Unexpected frozen model budget")
    if (protocol["initial_step_q32"]!=S//32 or protocol["delta_bound_q32"]!=S//32
            or protocol["minimum_step_q32"]!=1 or protocol["parameter_bound_q32"]!=3865470566
            or protocol["initial_parameters_q32"]!=[0,0]):
        raise ValueError("Unexpected frozen Q32 constraints")
    maximum = (len(protocol["replicate_seeds"])*len(protocol["methods"])+len(protocol["regression_seeds"]))*48*2
    if protocol["maximum_native_calls"]!=maximum or maximum!=4896:
        raise ValueError("Declared native budget differs from complete design")
    rule = protocol["adaptive_acceptance"]
    if (Fraction(rule["armijo_fraction_numerator"],rule["armijo_fraction_denominator"])!=Fraction(1,4)
            or Fraction(rule["strict_improvement_floor_decimal"])!=Fraction(1,10**12)):
        raise ValueError("Unexpected predeclared acceptance rule")
    if set(regression["worlds"])!=set(map(str,protocol["regression_seeds"])):
        raise ValueError("Wrong saved regression families")
    if any(len(regression["worlds"][str(seed)])!=12 for seed in protocol["regression_seeds"]):
        raise ValueError("Wrong regression world count")
    if {row["seed"] for row in regression["saved_fixed_baseline_fits"]}!=set(protocol["regression_seeds"]):
        raise ValueError("Missing original fixed baseline endpoint")


def save(path, value):
    with path.open("x") as output:
        json.dump(value, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")


def score(raw, data, horizon):
    theta = [x/S for x in raw]
    return statistics.mean(evaluate(theta, world, horizon)[0] for world in data)


def diagnostics(raw, data, horizon):
    theta = [x/S for x in raw]
    values, gradients, references = [], [], []
    for world in data:
        value, gradient = credit_gradient(theta, world, horizon, "shared_broadcast")
        reference_value, reference = bellman_sensitivity(theta, world, horizon)
        if abs(value-reference_value) > 1e-12:
            raise AssertionError("Independent training objectives disagree")
        if abs(value) > 1+1e-12 or any(not math.isfinite(x) for x in gradient+reference):
            raise AssertionError("Finite known-model diagnostic violated")
        if abs(2*gradient[0]-sum(reference)) > 1e-12*(1+max(map(abs,reference))):
            raise AssertionError("Shared gradient differs from tied sensitivity")
        values.append(value)
        gradients.append(gradient)
        references.append(reference)
    gradient = [statistics.mean(row[j] for row in gradients) for j in range(2)]
    reference = [statistics.mean(row[j] for row in references) for j in range(2)]
    if gradient[0] != gradient[1]:
        raise AssertionError("Shared coordinates differ")
    scale = max(map(abs, gradient))
    direction = [x/scale for x in gradient] if scale else [0.0,0.0]
    if any(not math.isfinite(x) or abs(x)>1 for x in direction):
        raise AssertionError("Invalid normalized direction")
    return statistics.mean(values), gradient, reference, direction, scale


def fit(domain, seed, arm, data, protocol, native, curves):
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    start_calls = native.calls
    horizon = protocol["horizon"]
    raw = protocol["initial_parameters_q32"][:]
    current_value = initial_value = score(raw, data, horizon)
    current_bound = initial_bound = training_bounds(raw, data, horizon)
    step = protocol["initial_step_q32"]
    limit = protocol["max_candidate_proposals_per_fit"]
    proposed = accepted = rejected = zero_updates = gradient_batches = 0
    candidate_decreases = accepted_decreases = certified_steps = wrong_directions = adverse_updates = 0
    repeated_accepted = accepted_two_cycles = 0
    accepted_history = [tuple(raw)]
    seen = {tuple(raw)}
    stop_reason = "candidate_budget_exhausted"
    for index in range(1, limit+1):
        before, raw_gradient, reference, direction, scale = diagnostics(raw, data, horizon)
        gradient_batches += 1
        if abs(before-current_value)>1e-12:
            raise AssertionError("Saved accepted state value changed")
        if not scale:
            stop_reason = "computed_zero_shared_gradient"
            break
        # Only this separate in-memory native configuration changes; protocol files do not.
        native.protocol["learning_rate_q32"] = step
        first_sequence = native.sequence+1
        delta = [native.delta(-value) for value in direction]
        proposed += 1
        bound = protocol["parameter_bound_q32"]
        candidate = [max(-bound,min(bound,raw[j]+delta[j])) for j in range(2)]
        if candidate[0] != candidate[1] or max(map(abs,delta)) != step:
            raise AssertionError("Tied Q32 proposal contract failed")
        after = score(candidate, data, horizon)
        after_bound = training_bounds(candidate, data, horizon)
        certificate = acceptance_certificate(current_bound,after_bound,raw,candidate,protocol)
        observed_change = after-before
        directional_dot = sum(direction[j]*reference[j] for j in range(2))
        actual_dot = sum(reference[j]*(candidate[j]-raw[j])/S for j in range(2))
        wrong_directions += directional_dot < 0
        adverse_updates += actual_dot < 0
        candidate_decreases += observed_change < -1e-12
        zero_actual = candidate == raw
        if zero_actual:
            take = False
            reason = "zero_actual_update_stop"
            zero_updates += 1
        elif arm == "fixed_normalized":
            take, reason = True, "fixed_nonzero_proposal_accepted"
        elif certificate["certified_acceptance"]:
            take, reason = True, "certified_armijo_plus_floor"
        else:
            take, reason = False, "armijo_or_floor_not_certified"
        old_raw, old_bound = raw[:], current_bound
        next_step = step
        if take:
            accepted += 1
            accepted_decreases += observed_change < -1e-12
            certified_steps += certificate["certified_acceptance"]
            raw, current_value, current_bound = candidate[:], after, after_bound
            repeated_accepted += tuple(raw) in seen
            if len(accepted_history)>=2:
                accepted_two_cycles += tuple(raw)==accepted_history[-2] and tuple(raw)!=accepted_history[-1]
            seen.add(tuple(raw))
            accepted_history.append(tuple(raw))
        else:
            rejected += 1
            if arm == "monotone_backtracking" and not zero_actual:
                next_step = max(protocol["minimum_step_q32"],step//2)
        curves.write(json.dumps({"domain":domain,"seed":seed,"arm":arm,
            "candidate_index":index,"step_q32":step,"next_step_q32":next_step,
            "parameters_q32":old_raw,"candidate_parameters_q32":candidate,"next_parameters_q32":raw,
            "raw_gradient":raw_gradient,"normalization_scale":scale,"normalized_direction":direction,
            "reference_gradient":reference,"gradient_dot_reference":directional_dot,
            "reference_dot_actual_candidate":actual_dot,"native_wrapper_input":[-x for x in direction],
            "native_delta_q32":delta,"native_sequence_start":first_sequence,"native_sequence_end":native.sequence,
            "training_before":before,"training_candidate":after,"observed_candidate_change":observed_change,
            "accepted":take,"decision_reason":reason,"accepted_state_change":observed_change if take else 0.0,
            "current_interval":old_bound,"candidate_interval":after_bound,"certificate":certificate},
            sort_keys=True,allow_nan=False)+"\n")
        curves.flush()
        if arm == "monotone_backtracking" and (accepted_decreases or repeated_accepted or accepted_two_cycles):
            raise AssertionError("Accepted adaptive path violated its monotonicity contract")
        if zero_actual:
            stop_reason = "zero_actual_update"
            break
        if not take and arm == "monotone_backtracking" and step == protocol["minimum_step_q32"]:
            stop_reason = "minimum_step_rejected"
            break
        step = next_step
    final_value = score(raw, data, horizon)
    if abs(final_value-current_value)>1e-12 or proposed != accepted+rejected:
        raise AssertionError("Final fit bookkeeping mismatch")
    if native.calls-start_calls != 2*proposed:
        raise AssertionError("Proposal/native budget mismatch")
    final_gain_interval = subtract(current_bound["utility"],initial_bound["utility"])
    result = {"domain":domain,"seed":seed,"arm":arm,"parameters_q32":raw,"parameters":[x/S for x in raw],
        "initial_training_ndu":initial_value,"final_training_ndu":final_value,
        "observed_training_gain":final_value-initial_value,"initial_interval":initial_bound,
        "final_interval":current_bound,"final_training_gain_interval":final_gain_interval,
        "candidate_proposals":proposed,"accepted_proposals":accepted,"rejected_proposals":rejected,
        "unused_candidate_budget":limit-proposed,"native_calls":2*proposed,"stop_reason":stop_reason,
        "final_step_q32":step,"zero_actual_updates":zero_updates,"candidate_objective_decreases":candidate_decreases,
        "accepted_objective_decreases":accepted_decreases,"certified_accepted_steps":certified_steps,
        "gradient_wrong_directions":wrong_directions,"adverse_first_order_candidates":adverse_updates,
        "repeated_accepted_states":repeated_accepted,"accepted_two_cycles":accepted_two_cycles,
        "logical_counts":{"gradient_world_evaluations":len(data)*gradient_batches,
            "reference_world_evaluations":len(data)*gradient_batches,"candidate_world_scores":len(data)*proposed,
            "interval_world_evaluations":len(data)*(1+proposed),"initial_and_final_world_scores":2*len(data),
            "native_scalar_calls":2*proposed,"horizon":horizon},
        "training_cpu_seconds_including_all_diagnostics":time.process_time()-start_cpu,
        "training_wall_seconds_including_all_diagnostics":time.perf_counter()-start_wall}
    return result


def summarize(selected):
    count_fields = ["candidate_proposals","accepted_proposals","rejected_proposals","unused_candidate_budget",
                    "native_calls","zero_actual_updates","candidate_objective_decreases","accepted_objective_decreases",
                    "certified_accepted_steps","repeated_accepted_states","accepted_two_cycles"]
    result = {name:sum(row[name] for row in selected) for name in count_fields}
    result["stop_reasons"] = {reason:sum(row["stop_reason"]==reason for row in selected)
                              for reason in sorted({row["stop_reason"] for row in selected})}
    result["logical_counts"] = {name:sum(row["logical_counts"][name] for row in selected)
                                 for name in selected[0]["logical_counts"] if name!="horizon"}
    for clock in ("cpu","wall"):
        key = "training_"+clock+"_seconds_including_all_diagnostics"
        result[key] = sum(row[key] for row in selected)
    return result


def main():
    protocol = json.loads((ROOT/"PROTOCOL.json").read_text())
    regression = json.loads((ROOT/"REGRESSION_INPUTS.json").read_text())
    validate_protocol(protocol,regression)
    output = Path.cwd()/"results"
    output.mkdir(exist_ok=False)
    start_cpu,start_wall = time.process_time(),time.perf_counter()
    save(output/"CHILD_ENVIRONMENT.json",{"python":sys.version,"limits":{name:list(resource.getrlimit(getattr(resource,name)))
         for name in ("RLIMIT_CORE","RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE")}})
    save(output/"INTERVAL_CHECKS.json",fixed_checks())
    specs = {seed:family(seed) for seed in protocol["replicate_seeds"]}
    training = {seed:worlds(specs[seed],seed+protocol["training_seed_offset"],protocol["training_worlds"])
                for seed in protocol["replicate_seeds"]}
    save(output/"TRAINING_INPUTS.json",{"families":specs,"worlds":training,"new_family_data":True})
    config = {"learning_rate_q32":protocol["initial_step_q32"],"delta_bound_q32":protocol["delta_bound_q32"],
              "gradient_absolute_limit":protocol["gradient_absolute_limit"],"native_image_sha256":protocol["native_image_sha256"]}
    native = JournaledNativeUpdates(config,output/"NATIVE_CALLS.jsonl")
    fits = []
    try:
        with (output/"CANDIDATE_CURVES.jsonl").open("x") as curves:
            for seed in protocol["replicate_seeds"]:
                for arm in protocol["methods"]:
                    fits.append(fit("new_families",seed,arm,training[seed],protocol,native,curves))
            for seed in protocol["regression_seeds"]:
                fitted = fit("old_T5_regression",seed,"monotone_backtracking",regression["worlds"][str(seed)],protocol,native,curves)
                old = next(row for row in regression["saved_fixed_baseline_fits"] if row["seed"]==seed)
                fitted["old_data_reused"] = True
                fitted["saved_T5_final_training_ndu"] = old["final_training_ndu"]
                fitted["observed_gain_over_saved_T5_final"] = fitted["final_training_ndu"]-old["final_training_ndu"]
                fitted["mechanism_qualified"] = (fitted["accepted_proposals"]>0
                    and Fraction.from_float(fitted["final_training_gain_interval"][0])>Fraction(protocol["adaptive_acceptance"]["strict_improvement_floor_decimal"])
                    and fitted["certified_accepted_steps"]==fitted["accepted_proposals"]
                    and fitted["repeated_accepted_states"]==fitted["accepted_two_cycles"]==fitted["accepted_objective_decreases"]==0)
                fits.append(fitted)
        if native.calls>protocol["maximum_native_calls"] or native.calls!=sum(row["native_calls"] for row in fits):
            raise AssertionError("Total native budget violated")
        save(output/"FIT_RESULTS.json",fits)
        save(output/"NATIVE_RECEIPT.json",native.receipt())
    finally:
        native.close()
    # No new-family assessment worlds exist before every fit and receipt is saved.
    assessment = {seed:worlds(specs[seed],seed+protocol["assessment_seed_offset"],protocol["assessment_worlds"])
                  for seed in protocol["replicate_seeds"]}
    save(output/"ASSESSMENT_INPUTS.json",assessment)
    rows = []
    for seed in protocol["replicate_seeds"]:
        initial = score([0,0],assessment[seed],protocol["horizon"])
        row = {"seed":seed,"gamma":specs[seed]["gamma"],"initial_ndu":initial,"arms":{}}
        for arm in protocol["methods"]:
            fitted = next(f for f in fits if (f["domain"],f["seed"],f["arm"])==("new_families",seed,arm))
            value = score(fitted["parameters_q32"],assessment[seed],protocol["horizon"])
            row["arms"][arm] = {"ndu":value,"gain_over_initial":value-initial}
        rows.append(row)
    summaries = {}
    for arm in protocol["methods"]:
        selected = [f for f in fits if f["domain"]=="new_families" and f["arm"]==arm]
        gains = [row["arms"][arm]["gain_over_initial"] for row in rows]
        summaries[arm] = {**summarize(selected),"mean_assessment_ndu":statistics.mean(row["arms"][arm]["ndu"] for row in rows),
            "mean_gain_over_initial":statistics.mean(gains),"worst_gain_over_initial":min(gains),
            "improved_families":sum(g>0 for g in gains),"worsened_families":sum(g<0 for g in gains),"equal_families":sum(g==0 for g in gains)}
    gaps = [row["arms"]["monotone_backtracking"]["ndu"]-row["arms"]["fixed_normalized"]["ndu"] for row in rows]
    old_fits = [f for f in fits if f["domain"]=="old_T5_regression"]
    result = {"schema":"hepta.cell.ndu-T6-results.v1","protocol":protocol["id"],"scope":protocol["scope"],
        "new_family_results":rows,"arms":summaries,"paired_adaptive_minus_fixed":{"mean":statistics.mean(gaps),
            "worst":min(gaps),"wins":sum(g>0 for g in gaps),"losses":sum(g<0 for g in gaps),"ties":sum(g==0 for g in gaps)},
        "old_data_regression":{"old_data_reused":True,"fits":old_fits,"summary":summarize(old_fits),
            "all_three_mechanisms_qualified":all(f["mechanism_qualified"] for f in old_fits)},
        "native":json.loads((output/"NATIVE_RECEIPT.json").read_text()),"maximum_native_calls":protocol["maximum_native_calls"],
        "all_fits_completed_before_assessment_generation":True,"independent_data_custody":False,"true_model_known":True,
        "additional_assessment_world_scores":len(rows)*protocol["assessment_worlds"]*(1+len(protocol["methods"])),
        "total_child_cpu_seconds":time.process_time()-start_cpu,"total_child_wall_seconds":time.perf_counter()-start_wall,
        **protocol["production_claims"]}
    save(output/"RESULT.json",result)
    print(json.dumps({"arms":summaries,"paired_adaptive_minus_fixed":result["paired_adaptive_minus_fixed"],
                      "regression_qualified":result["old_data_regression"]["all_three_mechanisms_qualified"],
                      "native":result["native"]},indent=2,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
