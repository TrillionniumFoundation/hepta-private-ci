"""T8 guard-only extension; baseline/fixed call the frozen original T7 fit."""
import json
from fractions import Fraction
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from t7 import rules as frozen_rules
from guard_session import GuardSession, GUARDED_ARM

diagnostics = frozen_rules.diagnostics
score = frozen_rules.score
S = frozen_rules.S
acceptance_bounds = frozen_rules.acceptance_bounds
training_bounds = frozen_rules.training_bounds
subtract = frozen_rules.subtract
summarize = frozen_rules.summarize


def guarded_fit(domain, seed, arm, data, protocol, native, curves, guard_state, proof_budget):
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
    guard = GuardSession(seed, data, protocol, guard_state, proof_budget)
    for index in range(1, limit+1):
        guard_decision = guard.check(index, raw, current_bound, step)
        if guard_decision["stop"]:
            stop_reason = "armijo_a_global_remainder_below_floor"
            break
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
        acceptance = acceptance_bounds(current_bound,after_bound,raw,candidate,protocol)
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
        elif arm == "fixed_unconditional":
            take, reason = True, "fixed_nonzero_proposal_accepted"
        elif acceptance["certified_acceptance"]:
            take, reason = True, "certified_armijo_plus_floor"
        else:
            take, reason = False, "armijo_or_floor_not_certified"
        old_raw, old_bound = raw[:], current_bound
        next_step = step
        if take:
            accepted += 1
            accepted_decreases += observed_change < -1e-12
            certified_steps += acceptance["certified_acceptance"]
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
        curves.write(json.dumps({"domain":domain,"seed":seed,"arm":GUARDED_ARM,
            "candidate_index":index,"step_q32":step,"next_step_q32":next_step,
            "parameters_q32":old_raw,"candidate_parameters_q32":candidate,"next_parameters_q32":raw,
            "raw_gradient":raw_gradient,"normalization_scale":scale,"normalized_direction":direction,
            "reference_gradient":reference,"gradient_dot_reference":directional_dot,
            "reference_dot_actual_candidate":actual_dot,"native_wrapper_input":[-x for x in direction],
            "native_delta_q32":delta,"native_sequence_start":first_sequence,"native_sequence_end":native.sequence,
            "training_before":before,"training_candidate":after,"observed_candidate_change":observed_change,
            "accepted":take,"decision_reason":reason,"accepted_state_change":observed_change if take else 0.0,
            "current_interval":old_bound,"candidate_interval":after_bound,"acceptance":acceptance},
            sort_keys=True,allow_nan=False)+"\n")
        curves.flush()
        if arm != "fixed_unconditional" and (accepted_decreases or repeated_accepted or accepted_two_cycles):
            raise AssertionError("Accepted adaptive path violated its monotonicity contract")
        if zero_actual:
            stop_reason = "zero_actual_update"
            break
        if not take and arm == "fixed_monotone_gate":
            stop_reason = "unchanged_fixed_proposal_rejected"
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
    result = {"guard":guard.summary(),"algorithm_rule":arm,"domain":domain,"seed":seed,"arm":GUARDED_ARM,"parameters_q32":raw,"parameters":[x/S for x in raw],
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


def run_fit(domain, seed, arm, data, protocol, native, curves, guard_state, proof_budget):
    if arm in ("monotone_backtracking", "fixed_monotone_gate"):
        return frozen_rules.fit(domain, seed, arm, data, protocol, native, curves)
    if arm == GUARDED_ARM:
        # Algorithm arm remains the frozen original branch key. Only reports use
        # GUARDED_ARM, so rejection halving and minimum-step stopping are unchanged.
        return guarded_fit(domain, seed, "monotone_backtracking", data, protocol,
                           native, curves, guard_state, proof_budget)
    raise ValueError("Unexpected predeclared T8 arm")
