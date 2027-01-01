"""Bounded two-parameter BPTT baseline; no latent labels or test data."""
import math
import time

Q = 65536
H_LO, H_HI = 1 / 64, 31 / 64
P_LO, P_HI = 33 / 64, 63 / 64
INITIAL = (6882 / Q, 49152 / Q)


def new_counts():
    return {"loss_calls": 0, "gradient_calls": 0, "forward_observations": 0,
            "backward_observations": 0, "validation_observations": 0,
            "line_search_calls": 0}


def loss_and_gradient(sequences, parameters, counts, need_gradient):
    counts["loss_calls"] += 1
    if need_gradient:
        counts["gradient_calls"] += 1
    h, p = parameters
    if not all(math.isfinite(x) for x in (h, p)):
        raise ValueError("FINITE_PARAMETERS_REQUIRED")
    if not (H_LO <= h <= H_HI and P_LO <= p <= P_HI):
        raise ValueError("PARAMETER_BOX_REQUIRED")
    if type(sequences) is not list or not sequences:
        raise ValueError("NONEMPTY_OBSERVATION_SEQUENCES_REQUIRED")
    losses, h_terms, p_terms = [], [], []
    total = 0
    for sequence in sequences:
        if type(sequence) is not list or not sequence:
            raise ValueError("NONEMPTY_EPISODE_REQUIRED")
        counts["validation_observations"] += len(sequence)
        if any(type(x) is not int or x not in (-1, 1) for x in sequence):
            raise ValueError("SIGNED_OBSERVATIONS_REQUIRED")
        q, tape = 0.5, []
        for cursor, x in enumerate(sequence):
            counts["forward_observations"] += 1
            total += 1
            previous = q
            u = previous if cursor == 0 else h + (1 - 2 * h) * previous
            e = p if x == 1 else 1 - p
            likelihood = (1 - e) + (2 * e - 1) * u
            if not 0 < likelihood < 1:
                raise ArithmeticError("INTERIOR_LIKELIHOOD_REQUIRED_NO_CLIPPING")
            q = e * u / likelihood
            if not 0 < q < 1:
                raise ArithmeticError("INTERIOR_POSTERIOR_REQUIRED_NO_CLIPPING")
            losses.append(-math.log(likelihood))
            if need_gradient:
                tape.append((cursor, x, previous, u, e, likelihood))
        if need_gradient:
            adjoint = 0.0
            for cursor, x, previous, u, e, likelihood in reversed(tape):
                counts["backward_observations"] += 1
                square = likelihood * likelihood
                grad_u = -(2 * e - 1) / likelihood + adjoint * e * (1 - e) / square
                grad_e = -(2 * u - 1) / likelihood + adjoint * u * (1 - u) / square
                p_terms.append(x * grad_e)
                if cursor:
                    h_terms.append(grad_u * (1 - 2 * previous))
                    adjoint = grad_u * (1 - 2 * h)
    loss = math.fsum(losses) / total
    gradient = None if not need_gradient else (
        math.fsum(h_terms) / total, math.fsum(p_terms) / total)
    return loss, gradient


def quantize_positive_float(value):
    n, d = value.as_integer_ratio()
    whole, remainder = divmod(n * Q, d)
    return whole + int(2 * remainder >= d)


def gradient_controls(counts):
    fixtures = [
        ([1, -1, 1, 1], (0.125, 0.8)),
        ([-1, -1, 1, -1, 1], (0.25, 0.65)),
        ([1] * 8 + [-1] * 4, (0.4, 0.9)),
    ]
    rows = []
    epsilon = 1e-6
    for values, point in fixtures:
        loss, gradient = loss_and_gradient([values], point, counts, True)
        numerical = []
        for axis in range(2):
            plus, minus = list(point), list(point)
            plus[axis] += epsilon
            minus[axis] -= epsilon
            high = loss_and_gradient([values], plus, counts, False)[0]
            low = loss_and_gradient([values], minus, counts, False)[0]
            numerical.append((high - low) / (2 * epsilon))
        errors = [abs(a - b) for a, b in zip(gradient, numerical)]
        rows.append({"observations": values, "parameters": list(point), "loss": loss,
                     "adjoint": list(gradient), "central_difference": numerical,
                     "absolute_errors": errors, "tolerance": 5e-6,
                     "passed": max(errors) <= 5e-6})
    return {"schema": "hepta.regime-bp.gradient-controls.v1",
            "rows": rows, "passed": all(row["passed"] for row in rows),
            "control_observations_are_fixed_literals": True}


def fit_bp(sequences, counts):
    if len(sequences) != 64 or any(len(x) != 64 for x in sequences):
        raise ValueError("FROZEN_TRAINING_ROSTER_REQUIRED")
    started_wall, started_cpu = time.monotonic_ns(), time.process_time_ns()
    point, history = INITIAL, []
    stopped = "ITERATION_BUDGET_COMPLETE"
    initial_loss = None
    for iteration in range(32):
        value, gradient = loss_and_gradient(sequences, point, counts, True)
        if initial_loss is None:
            initial_loss = value
        if not all(math.isfinite(x) for x in (value, *gradient)):
            raise ArithmeticError("FINITE_OBJECTIVE_AND_GRADIENT_REQUIRED")
        row = {"iteration": iteration, "parameters": list(point), "loss": value,
               "gradient": list(gradient), "trials": [], "accepted": False}
        history.append(row)
        zero_step = False
        for backtrack in range(12):
            step = 0.1 / (2 ** backtrack)
            proposal = (min(H_HI, max(H_LO, point[0] - step * gradient[0])),
                        min(P_HI, max(P_LO, point[1] - step * gradient[1])))
            displacement = tuple(a - b for a, b in zip(proposal, point))
            if proposal == point:
                row["trials"].append({"backtrack": backtrack, "step": step,
                                      "zero_projected_step": True})
                zero_step = True
                break
            counts["line_search_calls"] += 1
            new_value = loss_and_gradient(sequences, proposal, counts, False)[0]
            linear = math.fsum(g * d for g, d in zip(gradient, displacement))
            threshold = value + 1e-4 * linear
            accepted = new_value <= threshold
            row["trials"].append({"backtrack": backtrack, "step": step,
                "proposal": list(proposal), "loss": new_value,
                "projected_directional_term": linear, "armijo_threshold": threshold,
                "accepted": accepted})
            if accepted:
                point = proposal
                row["accepted"] = True
                break
        if zero_step:
            stopped = "ZERO_PROJECTED_STEP"
            break
        if not row["accepted"]:
            stopped = "LINE_SEARCH_EXHAUSTED"
            break
    final_loss = loss_and_gradient(sequences, point, counts, False)[0]
    h_raw, p_raw = (quantize_positive_float(x) for x in point)
    if not (1024 <= h_raw <= 31744 and 33792 <= p_raw <= 64512):
        raise ValueError("ENCODED_PARAMETER_OUTSIDE_FROZEN_BOX")
    return {"schema": "hepta.regime-bp.fit.v1", "status": "RESEARCH_POINT_CANDIDATE",
            "initial_parameters": list(INITIAL), "continuous_parameters": list(point),
            "initial_training_nll_per_observation": initial_loss,
            "final_training_nll_per_observation": final_loss,
            "history": history, "stop_reason": stopped, "maximum_iterations": 32,
            "maximum_backtracks": 12, "denominator": Q, "h_raw": h_raw, "p_raw": p_raw,
            "fit_wall_ns": time.monotonic_ns() - started_wall,
            "fit_process_cpu_ns": time.process_time_ns() - started_cpu,
            "uses_hidden_labels": False, "production_adoption": False,
            "objective": "observed marginal negative log likelihood",
            "moment_method_has_a_different_fitting_objective": True}
