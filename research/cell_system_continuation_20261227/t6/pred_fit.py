"""Observed arms see only a count-derived point/box; oracle is explicit."""
import math
import time

from interval_credit import actual_step_lower_bound
from ndu_model import bellman_sensitivity, credit_gradient, evaluate
from optimizer_control import controlled_gradient, require_equal_step, unclamped_ascent_q32
from t6_contract import S, append, digest, guard_accepts, sync


def fit_observed(seed, budget, arm, point, box, gamma, protocol, native, proposals):
    if arm not in ("observed_unconstrained", "observed_guarded"):
        raise ValueError("Observed entry cannot select oracle")
    return _fit(seed, budget, arm, point, box, gamma, protocol, native, proposals)


def fit_oracle(seed, budget, true_point, gamma, protocol, native, proposals):
    return _fit(seed, budget, "oracle", true_point, None, gamma, protocol, native, proposals)


def _fit(seed, budget, arm, point, box, gamma, protocol, native, proposals):
    if point["beta"] != 0.6 or point["gamma"] != float(gamma):
        raise ValueError("Point model differs from declared structural beta/gamma")
    raw, rate = [0, 0], protocol["learning_rate_q32"]
    cpu, wall = time.process_time(), time.perf_counter()
    start_call = native.sequence
    model_digest, box_digest = digest(point), digest(box) if box is not None else None
    initial = evaluate([0.0, 0.0], point, protocol["horizon"])[0]
    counters = {name: 0 for name in ("accepted", "rejected", "accepted_nonzero", "zero_gradients")}
    costs = {name: 0.0 for name in ("guard_cpu_seconds", "guard_wall_seconds",
                                  "rejected_proposal_cpu_seconds", "rejected_proposal_wall_seconds")}
    discrepancy = 0.0
    for iteration in range(protocol["iterations"]):
        began_cpu, began_wall = time.process_time(), time.perf_counter()
        theta = [x / S for x in raw]
        value, gradient = credit_gradient(theta, point, protocol["horizon"], "recursive")
        reference_value, reference = bellman_sensitivity(theta, point, protocol["horizon"])
        if not all(math.isfinite(x) for x in [value, *gradient, reference_value, *reference]):
            raise ArithmeticError("Nonfinite model value or credit")
        difference = max(abs(gradient[i] - reference[i]) for i in range(2))
        discrepancy = max(discrepancy, difference)
        if (abs(value) > 1 + 1e-12 or abs(value - reference_value) > 1e-12
                or difference > 1e-12 * (1 + max(map(abs, reference)))
                or max(map(abs, gradient)) > protocol["gradient_absolute_limit"]):
            raise ArithmeticError("Credit/reference or declared finite-model bound differs")
        controlled, norm = controlled_gradient(gradient, "l2_normalized")
        native_input = [-x for x in controlled]
        first_sequence = native.sequence + 1
        identity = {"seed": seed, "budget": budget, "arm": arm, "iteration": iteration,
                    "proposal_index": (first_sequence - 1) // 2,
                    "model_sha256": model_digest, "confidence_box_sha256": box_digest,
                    "gamma": [gamma.numerator, gamma.denominator]}
        intent = {**identity, "phase": "intent", "before_q32": raw,
                  "point_model_value": value, "gradient": gradient, "gradient_l2": norm,
                  "controlled_gradient": controlled, "zero_gradient": norm == 0,
                  "native_input_gradient": native_input,
                  "native_sequences": [first_sequence, first_sequence + 1],
                  "native_arguments": [[round(x * S), -S, rate, S,
                                        -protocol["delta_bound_q32"], protocol["delta_bound_q32"]]
                                       for x in native_input]}
        append(proposals, intent, durable=True)
        delta = [native.delta(x) for x in native_input]
        require_equal_step(delta, rate, protocol["step_norm_tolerance_q32_units"], norm == 0)
        unclipped = [unclamped_ascent_q32(x, rate) for x in controlled]
        candidate = [raw[i] + delta[i] for i in range(2)]
        if delta != unclipped or any(abs(x) > protocol["parameter_bound_q32"] for x in candidate):
            raise AssertionError("Clipping or projection would change the normalized actual step")
        if native.sequence != first_sequence + 1:
            raise AssertionError("Each proposal must perform exactly two native calls")
        guard, guard_cpu, guard_wall = None, 0.0, 0.0
        if arm == "observed_guarded":
            guard_cpu, guard_wall = time.process_time(), time.perf_counter()
            guard = actual_step_lower_bound(box, raw, candidate, protocol["horizon"], gamma)
            accepted = guard_accepts(guard)
            guard_cpu, guard_wall = time.process_time() - guard_cpu, time.perf_counter() - guard_wall
        else:
            accepted = True
        updated = candidate if accepted else list(raw)
        elapsed_cpu, elapsed_wall = time.process_time() - began_cpu, time.perf_counter() - began_wall
        counters["accepted" if accepted else "rejected"] += 1
        counters["accepted_nonzero"] += accepted and any(delta)
        counters["zero_gradients"] += norm == 0
        costs["guard_cpu_seconds"] += guard_cpu
        costs["guard_wall_seconds"] += guard_wall
        if not accepted:
            costs["rejected_proposal_cpu_seconds"] += elapsed_cpu
            costs["rejected_proposal_wall_seconds"] += elapsed_wall
        append(proposals, {**identity, "phase": "completed", "before_q32": raw,
                           "candidate_q32": candidate, "accepted_next_q32": updated,
                           "native_delta_q32": delta, "native_sequences": intent["native_sequences"],
                           "accepted": accepted, "zero_gradient": norm == 0, "guard": guard,
                           "actual_candidate_step_squared_q64": sum(x * x for x in delta),
                           "parameter_projection_components": 0, "delta_clipped_components": 0,
                           "cpu_seconds": elapsed_cpu, "wall_seconds": elapsed_wall,
                           "guard_cpu_seconds": guard_cpu, "guard_wall_seconds": guard_wall})
        raw = updated
    sync(proposals)
    return {"seed": seed, "budget": budget, "arm": arm, "parameters_q32": raw,
            "model_sha256": model_digest, "confidence_box_sha256": box_digest,
            "initial_point_model_ndu": initial,
            "final_point_model_ndu": evaluate([x / S for x in raw], point, protocol["horizon"])[0],
            "counts": counters, "costs": costs, "native_calls": native.sequence - start_call,
            "native_sequence_first": start_call + 1, "native_sequence_last": native.sequence,
            "max_recursive_reference_discrepancy": discrepancy,
            "cpu_seconds_including_reference_native_and_guard": time.process_time() - cpu,
            "wall_seconds_including_reference_native_and_guard": time.perf_counter() - wall}
