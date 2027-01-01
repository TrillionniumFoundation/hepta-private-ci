"""Frozen two-parameter observed-NLL EM prototype; source-only candidate001.

No hidden labels, test inputs, automatic differentiation, files, network,
data generation or actor shortcut. The E step explicitly performs backward
inference. A caller-supplied durable sink is mandatory for a full fit.
"""
import math
import time

Q = 65536
H_LO, H_HI = 1 / 64, 31 / 64
P_LO, P_HI = 33 / 64, 63 / 64
INITIAL = (6882 / Q, 49152 / Q)
ROUNDS = 32
POSTERIOR_TOLERANCE = 1e-10
OBJECTIVE_TOLERANCE_PER_OBSERVATION = 1e-12


class EMFitFailure(RuntimeError):
    def __init__(self, report):
        super().__init__("EM_FIT_REJECTED_OR_INTERRUPTED")
        self.report = report


def new_counts():
    return {
        "e_step_calls": 0, "nll_calls": 0, "validation_observations": 0,
        "forward_observations": 0, "forward_transitions": 0,
        "backward_transitions": 0, "gamma_rows": 0, "xi_rows": 0,
        "m_step_calls": 0, "auxiliary_calls": 0, "quantization_calls": 0,
        "sink_calls": 0,
    }


def _parameters(parameters):
    if type(parameters) not in (tuple, list) or len(parameters) != 2:
        raise ValueError("TWO_PARAMETERS_REQUIRED")
    if any(type(v) not in (float, int) for v in parameters):
        raise ValueError("PLAIN_FINITE_NUMERIC_PARAMETERS_REQUIRED")
    h, p = map(float, parameters)
    if not all(math.isfinite(v) for v in (h, p)):
        raise ValueError("FINITE_PARAMETERS_REQUIRED")
    if not (H_LO <= h <= H_HI and P_LO <= p <= P_HI):
        raise ValueError("ORIGINAL_PARAMETER_BOX_REQUIRED")
    return h, p


def _validate_sequences(sequences, counts):
    if type(sequences) is not list or not 1 <= len(sequences) <= 64:
        raise ValueError("ONE_TO_64_EPISODES_REQUIRED")
    observations = 0
    for sequence in sequences:
        if type(sequence) is not list or not 1 <= len(sequence) <= 64:
            raise ValueError("ONE_TO_64_OBSERVATIONS_PER_EPISODE_REQUIRED")
        counts["validation_observations"] += len(sequence)
        if any(type(x) is not int or x not in (-1, 1) for x in sequence):
            raise ValueError("SIGNED_OBSERVATIONS_REQUIRED")
        observations += len(sequence)
    return observations, observations - len(sequences)


def _emission(x, p):
    return (p, 1 - p) if x == 1 else (1 - p, p)


def _forward(sequence, parameters, counts, keep):
    h, p = parameters
    alpha = (0.5, 0.5)
    alphas, scales, losses = [], [], []
    maximum_sum_error = 0.0
    minimum_scale = 1.0
    for index, x in enumerate(sequence):
        counts["forward_observations"] += 1
        if index:
            counts["forward_transitions"] += 1
            prediction = ((1 - h) * alpha[0] + h * alpha[1],
                          h * alpha[0] + (1 - h) * alpha[1])
        else:
            prediction = alpha
        emission = _emission(x, p)
        raw = (prediction[0] * emission[0], prediction[1] * emission[1])
        scale = math.fsum(raw)
        if not math.isfinite(scale) or not 0 < scale < 1:
            raise ArithmeticError("FINITE_INTERIOR_SCALE_REQUIRED")
        alpha = (raw[0] / scale, raw[1] / scale)
        if not all(math.isfinite(v) and 0 < v < 1 for v in alpha):
            raise ArithmeticError("FINITE_INTERIOR_FORWARD_REQUIRED")
        maximum_sum_error = max(maximum_sum_error, abs(math.fsum(alpha) - 1))
        minimum_scale = min(minimum_scale, scale)
        losses.append(-math.log(scale))
        if keep:
            alphas.append(alpha)
            scales.append(scale)
    return math.fsum(losses), alphas, scales, maximum_sum_error, minimum_scale


def observed_nll(sequences, parameters, counts):
    counts["nll_calls"] += 1
    parameters = _parameters(parameters)
    observations, _ = _validate_sequences(sequences, counts)
    losses = [_forward(sequence, parameters, counts, False)[0]
              for sequence in sequences]
    value = math.fsum(losses) / observations
    if not math.isfinite(value):
        raise ArithmeticError("FINITE_NLL_REQUIRED")
    return value


def _normalized(raw):
    if not all(math.isfinite(v) and v > 0 for v in raw):
        raise ArithmeticError("FINITE_POSITIVE_POSTERIOR_REQUIRED")
    total = math.fsum(raw)
    if not math.isfinite(total) or total <= 0:
        raise ArithmeticError("FINITE_POSITIVE_POSTERIOR_TOTAL_REQUIRED")
    return tuple(v / total for v in raw), abs(total - 1)

def expectation_stats(sequences, parameters, counts, *, include_trace=False):
    counts["e_step_calls"] += 1
    parameters = _parameters(parameters)
    observations, transitions = _validate_sequences(sequences, counts)
    if type(include_trace) is not bool:
        raise ValueError("BOOLEAN_TRACE_FLAG_REQUIRED")
    if include_trace and (len(sequences) > 4 or any(len(x) > 6 for x in sequences)):
        raise ValueError("TRACE_ONLY_FOR_FROZEN_SHORT_CONTROLS")
    h, p = parameters
    losses, flip_terms, match_terms, traces = [], [], [], []
    diagnostic = {
        "maximum_forward_sum_error": 0.0,
        "maximum_raw_gamma_sum_error": 0.0,
        "maximum_raw_xi_sum_error": 0.0,
        "maximum_xi_marginal_error": 0.0,
        "minimum_forward_scale": 1.0,
    }
    for episode_index, sequence in enumerate(sequences):
        loss, alpha, scale, forward_error, min_scale = _forward(
            sequence, parameters, counts, True)
        losses.append(loss)
        diagnostic["maximum_forward_sum_error"] = max(
            diagnostic["maximum_forward_sum_error"], forward_error)
        diagnostic["minimum_forward_scale"] = min(
            diagnostic["minimum_forward_scale"], min_scale)
        length = len(sequence)
        beta = [(1.0, 1.0)] * length
        for index in range(length - 2, -1, -1):
            counts["backward_transitions"] += 1
            emission = _emission(sequence[index + 1], p)
            next_beta = beta[index + 1]
            beta[index] = (
                ((1 - h) * emission[0] * next_beta[0]
                 + h * emission[1] * next_beta[1]) / scale[index + 1],
                (h * emission[0] * next_beta[0]
                 + (1 - h) * emission[1] * next_beta[1]) / scale[index + 1],
            )
            if not all(math.isfinite(v) and v > 0 for v in beta[index]):
                raise ArithmeticError("FINITE_POSITIVE_BACKWARD_REQUIRED")
        gamma, xis = [], []
        for index, x in enumerate(sequence):
            counts["gamma_rows"] += 1
            row, error = _normalized(
                (alpha[index][0] * beta[index][0],
                 alpha[index][1] * beta[index][1]))
            gamma.append(row)
            match_terms.append(row[0 if x == 1 else 1])
            diagnostic["maximum_raw_gamma_sum_error"] = max(
                diagnostic["maximum_raw_gamma_sum_error"], error)
        for index in range(length - 1):
            counts["xi_rows"] += 1
            emission = _emission(sequence[index + 1], p)
            next_beta = beta[index + 1]
            a, b = alpha[index]
            denominator = scale[index + 1]
            # Row is previous state; column is next state.
            row, error = _normalized((
                a * (1 - h) * emission[0] * next_beta[0] / denominator,
                a * h * emission[1] * next_beta[1] / denominator,
                b * h * emission[0] * next_beta[0] / denominator,
                b * (1 - h) * emission[1] * next_beta[1] / denominator,
            ))
            flip_terms.append(math.fsum((row[1], row[2])))
            marginal_error = max(
                abs(math.fsum(row[:2]) - gamma[index][0]),
                abs(math.fsum(row[2:]) - gamma[index][1]),
                abs(math.fsum((row[0], row[2])) - gamma[index + 1][0]),
                abs(math.fsum((row[1], row[3])) - gamma[index + 1][1]),
            )
            diagnostic["maximum_raw_xi_sum_error"] = max(
                diagnostic["maximum_raw_xi_sum_error"], error)
            diagnostic["maximum_xi_marginal_error"] = max(
                diagnostic["maximum_xi_marginal_error"], marginal_error)
            if include_trace:
                xis.append([[row[0], row[1]], [row[2], row[3]]])
        if include_trace:
            traces.append({
                "episode_index": episode_index, "observations": list(sequence),
                "alpha": [list(x) for x in alpha],
                "scaled_beta": [list(x) for x in beta],
                "gamma": [list(x) for x in gamma], "xi_previous_next": xis,
                "forward_scales": scale, "negative_log_evidence": loss,
            })
    result = {
        "parameters": list(parameters), "observations": observations,
        "transitions": transitions, "episodes": len(sequences),
        "expected_flips": math.fsum(flip_terms),
        "expected_matches": math.fsum(match_terms),
        "observed_nll_per_observation": math.fsum(losses) / observations,
        "diagnostic": diagnostic,
    }
    if include_trace:
        result["trace"] = traces
    if not all(math.isfinite(result[name]) for name in
               ("expected_flips", "expected_matches", "observed_nll_per_observation")):
        raise ArithmeticError("FINITE_EXPECTATIONS_REQUIRED")
    return result


def _validated_stats(stats):
    observations, transitions = stats["observations"], stats["transitions"]
    flips, matches = stats["expected_flips"], stats["expected_matches"]
    if (type(observations) is not int or type(transitions) is not int
            or not 1 <= observations <= 4096
            or not 0 <= transitions < observations):
        raise ValueError("VALID_EPISODE_DENOMINATORS_REQUIRED")
    if (type(flips) not in (int, float) or type(matches) not in (int, float)
            or not all(math.isfinite(v) for v in (flips, matches))
            or not 0 <= flips <= transitions or not 0 <= matches <= observations):
        raise ValueError("EXPECTED_COUNTS_WITHIN_DENOMINATORS_REQUIRED")
    return observations, transitions, flips, matches


def m_step(stats, previous_parameters, counts):
    counts["m_step_calls"] += 1
    previous_h, _ = _parameters(previous_parameters)
    observations, transitions, flips, matches = _validated_stats(stats)
    h = previous_h if transitions == 0 else min(H_HI, max(H_LO, flips / transitions))
    p = min(P_HI, max(P_LO, matches / observations))
    return _parameters((h, p))


def auxiliary(stats, parameters, counts):
    counts["auxiliary_calls"] += 1
    h, p = _parameters(parameters)
    observations, transitions, flips, matches = _validated_stats(stats)
    value = math.fsum((
        flips * math.log(h), (transitions - flips) * math.log1p(-h),
        matches * math.log(p), (observations - matches) * math.log1p(-p),
    ))
    if not math.isfinite(value):
        raise ArithmeticError("FINITE_AUXILIARY_REQUIRED")
    return value


def quantize_positive_float(value, counts):
    counts["quantization_calls"] += 1
    if type(value) is not float or not math.isfinite(value) or value <= 0:
        raise ValueError("POSITIVE_FINITE_FLOAT_REQUIRED")
    numerator, denominator = value.as_integer_ratio()
    whole, remainder = divmod(numerator * Q, denominator)
    return whole + int(2 * remainder >= denominator)

def fit_em(sequences, counts, sink):
    """One fixed 32-round fit; sink(event, payload) must durably write or raise.

    The caller must supply only the frozen training observations. No independent
    reference or test-data callback is accepted. Failure raises EMFitFailure
    carrying the completed prefix; hard termination only leaves prior sink data.
    """
    if not callable(sink):
        raise ValueError("DURABLE_SINK_REQUIRED")
    started_wall, started_cpu = time.monotonic_ns(), time.process_time_ns()
    phase_cost = {
        name: {"wall_ns": 0, "process_cpu_ns": 0}
        for name in ("expectation", "maximization", "objective_checks",
                     "quantization", "sink")
    }
    point, history, initial_loss = INITIAL, [], None

    def measured(name, function, *args):
        wall, cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            return function(*args)
        finally:
            phase_cost[name]["wall_ns"] += time.monotonic_ns() - wall
            phase_cost[name]["process_cpu_ns"] += time.process_time_ns() - cpu

    def emit(event, payload):
        counts["sink_calls"] += 1
        if event in ("EM_FIT_RESULT", "EM_FIT_FAILURE"):
            payload["operation_counts"] = dict(counts)
        envelope = {
            "event": event, "operation_counts": dict(counts), "payload": payload,
        }
        return measured("sink", sink, event, envelope)

    try:
        emit("EM_FIT_INTENT", {
            "initial_parameters": list(INITIAL), "rounds": ROUNDS,
            "training_shape": [64, 64], "uses_hidden_labels": False,
            "posteriors_have_backward_inference": True,
            "objective": "observed marginal negative log likelihood",
        })
        if (type(sequences) is not list or len(sequences) != 64
                or any(type(x) is not list or len(x) != 64 for x in sequences)):
            raise ValueError("FROZEN_64_BY_64_TRAINING_ROSTER_REQUIRED")
        for iteration in range(ROUNDS):
            stats = measured("expectation", expectation_stats, sequences, point, counts)
            old_loss = stats["observed_nll_per_observation"]
            if initial_loss is None:
                initial_loss = old_loss
            proposal = measured("maximization", m_step, stats, point, counts)
            old_q = measured("objective_checks", auxiliary, stats, point, counts)
            new_q = measured("objective_checks", auxiliary, stats, proposal, counts)
            new_loss = measured("objective_checks", observed_nll,
                                sequences, proposal, counts)
            q_gain = (new_q - old_q) / stats["observations"]
            nll_increase = new_loss - old_loss
            em_gap = -nll_increase - q_gain
            if not all(math.isfinite(v) for v in (q_gain, nll_increase, em_gap)):
                raise ArithmeticError("FINITE_UPDATE_DIAGNOSTIC_REQUIRED")
            errors = {k: v for k, v in stats["diagnostic"].items()
                      if k != "minimum_forward_scale"}
            passed = (
                max(errors.values()) <= POSTERIOR_TOLERANCE
                and q_gain >= -OBJECTIVE_TOLERANCE_PER_OBSERVATION
                and nll_increase <= OBJECTIVE_TOLERANCE_PER_OBSERVATION
                and em_gap >= -OBJECTIVE_TOLERANCE_PER_OBSERVATION
            )
            row = {
                "iteration": iteration, "parameters": list(point),
                "proposal": list(proposal), "expectation": stats,
                "old_auxiliary_total": old_q, "new_auxiliary_total": new_q,
                "q_gain_per_observation": q_gain,
                "proposal_nll_per_observation": new_loss,
                "signed_nll_increase": nll_increase,
                "signed_em_gap_per_observation": em_gap,
                "floating_nll_increase_observed": nll_increase > 0,
                "diagnostic_passed": passed,
                "posterior_tolerance": POSTERIOR_TOLERANCE,
                "objective_tolerance_per_observation":
                    OBJECTIVE_TOLERANCE_PER_OBSERVATION,
            }
            history.append(row)
            emit("EM_ROUND", row)
            if not passed:
                raise ArithmeticError("PREDECLARED_EM_DIAGNOSTIC_FAILED")
            point = proposal
        continuous_loss = measured("objective_checks", observed_nll,
                                   sequences, point, counts)
        h_raw = measured("quantization", quantize_positive_float, point[0], counts)
        p_raw = measured("quantization", quantize_positive_float, point[1], counts)
        if not (1024 <= h_raw <= 31744 and 33792 <= p_raw <= 64512):
            raise ArithmeticError("ENCODED_PARAMETERS_OUTSIDE_ORIGINAL_BOX")
        encoded = (h_raw / Q, p_raw / Q)
        encoded_loss = measured("objective_checks", observed_nll,
                                sequences, encoded, counts)
        report = {
            "schema": "hepta.regime-em.fit.v1",
            "status": "RESEARCH_POINT_CANDIDATE",
            "initial_parameters": list(INITIAL),
            "continuous_parameters": list(point), "encoded_parameters": list(encoded),
            "initial_training_nll_per_observation": initial_loss,
            "final_training_nll_per_observation": continuous_loss,
            "encoded_training_nll_per_observation": encoded_loss,
            "signed_encoding_nll_increase": encoded_loss - continuous_loss,
            "history": history, "completed_rounds": len(history),
            "stop_reason": "FIXED_32_ROUND_BUDGET_COMPLETE",
            "maximum_iterations": ROUNDS, "denominator": Q,
            "h_raw": h_raw, "p_raw": p_raw,
            "phase_cost_before_final_sink": {
                k: dict(v) for k, v in phase_cost.items()
            },
            "fit_wall_ns_before_final_sink": time.monotonic_ns() - started_wall,
            "fit_process_cpu_ns_before_final_sink": time.process_time_ns() - started_cpu,
            "strict_monotonicity_certified": False,
            "global_optimality_certified": False, "production_adoption": False,
            "uses_hidden_labels": False, "gradient_calls": 0,
            "backward_inference_is_actual_work": True,
            "objective": "observed marginal negative log likelihood",
            "cost_scope": "fit entry through result preparation; final sink, actor "
                          "construction, imports and process exit excluded",
        }
        emit("EM_FIT_RESULT", report)
        return report
    except BaseException as error:
        report = {
            "schema": "hepta.regime-em.failure.v1", "status": "FAILED",
            "error": {"type": type(error).__name__, "message": str(error)[:4096]},
            "initial_parameters": list(INITIAL),
            "last_accepted_parameters": list(point),
            "completed_round_records": history,
            "phase_cost_before_failure_sink": {
                k: dict(v) for k, v in phase_cost.items()
            },
            "wall_ns_before_failure_sink": time.monotonic_ns() - started_wall,
            "process_cpu_ns_before_failure_sink": time.process_time_ns() - started_cpu,
            "candidate_returned": False, "automatic_retry": False,
        }
        try:
            emit("EM_FIT_FAILURE", report)
        except BaseException as sink_error:
            report["failure_sink_error"] = {
                "type": type(sink_error).__name__, "message": str(sink_error)[:4096],
            }
            report["operation_counts"] = dict(counts)
        raise EMFitFailure(report) from error
