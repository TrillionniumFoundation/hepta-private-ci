"""Checks over retained small-case results; no candidate evaluation is called here."""
from fractions import Fraction
import math
import numpy as np


def _same_heads(left, right):
    return len(left) == len(right) and all(a.shape == b.shape
        and a.dtype == b.dtype and a.tobytes() == b.tobytes() for a, b in zip(left, right))


def _evaluation_checks(add, name, evaluation, prepared):
    add(name + "_problem", evaluation.problem_signature == prepared.signature)
    add(name + "_node_values", len(evaluation.node_values) == len(prepared.problem.nodes)
        and all(math.isfinite(v) and -9 <= v <= 0 for v in evaluation.node_values))
    add(name + "_head_axes", len(evaluation.theta_gradient) == len(prepared.shapes)
        and all(a.shape == shape and a.dtype == np.dtype("float64")
                and bool(np.isfinite(a).all())
                for a, shape in zip(evaluation.theta_gradient, prepared.shapes)))
    k = len(prepared.problem.model_ids)
    add(name + "_weight_gradient", evaluation.weight_gradient.shape == (k,)
        and bool(np.isfinite(evaluation.weight_gradient).all()))
    add(name + "_probability_modalities", len(evaluation.probabilities) == len(prepared.shapes))
    for m, (q, shape, phi) in enumerate(zip(
            evaluation.probabilities, prepared.shapes, prepared.features)):
        add(name + "_q_" + str(m), q.shape == (shape[0], phi.shape[1], shape[1])
            and q.dtype == np.dtype("float64") and bool(np.isfinite(q).all())
            and bool((q > 0).all()) and bool((q <= 1).all())
            and float(np.max(np.abs(q.sum(axis=2) - 1.0))) <= 1e-12)


def _partial_checks(add, spec, prepared, error, events):
    case_id = spec["case_id"]
    if case_id not in ("C07", "C11", "C13"):
        return
    failures = [e["payload"] for e in events if e["event"] == "evaluation_failure"]
    partial = (getattr(error, "ndu_partial", None) if case_id == "C13" else
               failures[0].get("evaluation_partial") if len(failures) == 1 else None)
    add("bounded_original_partial_present", type(partial) is dict)
    if type(partial) is not dict:
        return
    add("partial_schema", partial.get("schema") == "hepta.direct-ndu-evaluation-partial.v1")
    add("pre_reverse_gradients_are_null", partial.get("theta_gradient") is None
        and partial.get("weight_gradient") is None and partial.get("gradient_complete") is False)
    add("no_completed_node_is_invented", partial.get("node_values") == [])
    if case_id == "C13":
        add("original_state_failure_stage", partial.get("stage") == "state"
            and partial.get("current_node") is None and partial.get("probabilities") == []
            and partial.get("mode") == "TRUE_FROZEN_NDU")
        return
    add("original_domain_failure_stage", partial.get("stage") == "node_forward"
        and partial.get("current_node") == 0
        and partial.get("mode") == "TANGENT_CONCAVE_SURROGATE")
    q = partial.get("probabilities")
    add("completed_probability_original", type(q) is list and len(q) == 1)
    if type(q) is list and len(q) == 1:
        add("failed_proposal_q_words", q[0].shape == (2, 1, 2)
            and q[0].dtype == np.dtype("float64") and bool(np.isfinite(q[0]).all())
            and bool((q[0] > 0).all())
            and float(np.max(np.abs(q[0].sum(axis=2) - 1.0))) <= 1e-12)
    if case_id == "C11":
        add("primary_and_failure_event_same_partial",
            getattr(error, "ndu_partial", None) is partial)


def check_case(spec, prepared, initial_theta, initial_weights, result, error,
               work_record, events, injected):
    checks = []

    def add(name, passed, detail=None):
        checks.append(dict(name=name, passed=bool(passed), detail=detail))

    add("evaluation_entries", work_record["attempts"] == spec["expected_entries"])
    add("completed_evaluations", work_record["completed"] == spec["expected_completed"])
    add("local_cap", work_record["attempts"] <= spec["cap"])
    add("diagnostic_work_scope", work_record["numeric_semantics"] == "BINARY64_DIAGNOSTIC"
        and work_record["model_calls"] == work_record["full_stem_gradients"] == 0)
    for number, event in enumerate(events):
        if event["event"] in ("evaluation_return", "direct_return"):
            _evaluation_checks(add, "retained_evaluation_" + str(number),
                               event["payload"]["result"], prepared)
    _partial_checks(add, spec, prepared, error, events)
    expected = spec["expected_error"]
    add("expected_exception_type", (None if error is None else type(error).__name__) == expected)
    if error is not None:
        add("no_public_return_on_exception", result is None)
        add("retention_failure_marker",
            bool(getattr(error, "ndu_retention_failure", False)) == spec["expected_retention_failure"])
        secondary = getattr(error, "ndu_retention_secondary", None)
        add("secondary_exception_type",
            (None if secondary is None else type(secondary).__name__) == spec["expected_secondary"])
        if spec["fault"] is not None:
            add("exactly_one_fault", len(injected) == 1)
            add("original_fault_identity", len(injected) == 1 and
                ((secondary is injected[0]) if spec["expected_secondary"] else (error is injected[0])))
            add("no_normal_optimizer_return",
                not any(e["event"] == "optimization_return" for e in events))
        messages = dict(C08="evaluation cap before next recorded call",
                        C12="true head concavity mode requires one bundle",
                        C13="head lies outside the joint radius",
                        C11="true or surrogate leaf outside [-9,0]")
        if spec["case_id"] in messages:
            add("original_failure_message", str(error) == messages[spec["case_id"]])
        return checks
    add("no_expected_error", expected is None)
    if spec["api"] == "evaluate":
        add("same_problem", result.problem_signature == prepared.signature)
        add("true_evaluation_mode", result.mode == "TRUE_FROZEN_NDU")
        add("finite_closed_value", math.isfinite(result.value) and -9 <= result.value <= 0)
        if spec["case_id"] == "C02":
            add("pure_fee_gradient_sign", result.theta_gradient[0][0, 0, 0] < 0
                and result.theta_gradient[0][0, 1, 0] > 0)
            add("zero_utility_weight_gradient", bool((result.weight_gradient == 0).all()))
        return checks
    add("status", result["status"] == spec["expected_status"])
    add("accepted_updates", result["accepted_updates"] == spec["expected_accepted"])
    add("same_returned_problem", result["evaluation"].problem_signature == prepared.signature)
    add("returned_value_matches_evaluation", result["value"] == result["evaluation"].value)
    add("no_strict_gap_or_calibration_claim", result["exact_global_gap"] is None
        and result["true_law_calibration"] is None
        and result["incremental_training_cost"] is None
        and result["net_utility_improvement"] is None
        and result["execution_permission"] == "DENY_ALL"
        and result["full_stem_updates"] == 0)
    proxy = result["last_preupdate_gap_proxy"]
    add("proxy_is_not_outward_gap", proxy is None or
        (proxy["outward_roundoff_bound"] is None and proxy["exact_global_gap_proved"] is False))
    accepted = [e["payload"] for e in events if e["event"] == "proposal_accepted"]
    if spec["expected_accepted"] == 1:
        add("trial_zero_adopted_once", len(accepted) == 1
            and accepted[0]["iteration"] == 0 and accepted[0]["trial"] == 0)
        add("strict_observed_true_increase", len(accepted) == 1
            and accepted[0]["new_value"] > accepted[0]["old_value"])
        add("head_actually_changed", not _same_heads(result["theta"], initial_theta))
        add("true_readback_before_adoption", result["evaluation"].mode == "TRUE_FROZEN_NDU")
    if spec["mode"] == "fixed_mixture_minorizer":
        add("fixed_weights_original_bytes", result["weights"].tobytes() == initial_weights.tobytes())
    if spec["mode"] == "joint_minorizer" and spec["expected_accepted"] == 1:
        add("joint_weights_actually_changed", result["weights"].tobytes() != initial_weights.tobytes())
    if spec["case_id"] == "C07":
        add("unchanged_true_point_after_domain_and_budget",
            _same_heads(result["theta"], initial_theta)
            and result["weights"].tobytes() == initial_weights.tobytes())
        failures = [e["payload"] for e in events if e["event"] == "evaluation_failure"]
        add("real_domain_original_retained", len(failures) == 1
            and failures[0]["index"] == 2 and failures[0]["exception_type"] == "DomainViolation"
            and bool(failures[0].get("exception_traceback")))
        rejected = [e["payload"] for e in events if e["event"] == "proposal_rejected"]
        add("one_real_domain_rejection", len(rejected) == 1
            and rejected[0]["reason"] == "SURROGATE_DOMAIN")
    exact_norm = sum((Fraction.from_float(float(v)) ** 2
        for head in result["theta"] for v in head.flat), Fraction(0))
    add("actual_binary64_point_inside_radius", exact_norm <= Fraction(1, 16))
    gauge = max(abs(math.fsum(float(v) for v in head[model, :, feature]))
        for head in result["theta"] for model in range(head.shape[0])
        for feature in range(head.shape[2]))
    add("reported_gauge_diagnostic", gauge <= 2e-14)
    add("reported_weight_diagnostic",
        abs(math.fsum(float(x) for x in result["weights"]) - 1.0) <= 2e-14
        and bool((result["weights"] >= prepared.epsilon).all()))
    return checks
