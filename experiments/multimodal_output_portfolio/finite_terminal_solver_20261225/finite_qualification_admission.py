"""Invalid inputs fail before moment evaluation; numerical failures retain work."""
from dataclasses import replace as changed_plan
import numpy as np
import solver_kernel as kernel
from solver_problem import TerminalProblem, WorkPlan
from finite_solver import solve, cotangent, settle_emit, WorkFailure
from solver_adjoint import finite_pullback
from joint_law_adapter import from_joint_law
from solver_reference import model
from finite_qualification_support import fixture, source_id
from finite_qualification_bridge import fixtures


def run_checks(wide):
    problem, initial, plan = fixture()
    result = solve(problem, plan, initial)
    other_result = solve(problem, plan, initial)
    bars = cotangent(other_result, np.ones_like(result.final.value))
    _, observed, law = fixtures()
    bridge = from_joint_law(observed, law)
    bridge_other = from_joint_law(observed, law)
    zero = solve(bridge.problem, WorkPlan(0, 10000, (0,)*10))
    zero_gradient = finite_pullback(zero, cotangent(zero, np.ones((2, 10))))
    bridge_bars = bridge.pullback(zero_gradient)
    tied_problem = TerminalProblem(np.array([[.5, .5]]), np.array([[[.2], [.8]]]),
        np.full((1, 2, 2), .5), np.array([1/128]), ("tie_0", "tie_1"),
        source_id("tie-input"), source_id("tie-law"))
    tied = solve(tied_problem, WorkPlan(0, 10000, (0, 0)))
    def altered(**kwargs):
        fields = {name: getattr(problem, name) for name in
                  ("probabilities", "support", "coefficients", "weights", "candidate_ids",
                   "input_digest", "law_source_id")}
        fields.update(kwargs)
        return TerminalProblem(**fields)
    bad_probability = problem.probabilities.copy()
    bad_probability[0, 0] = 0
    nan_probability = problem.probabilities.copy()
    nan_probability[0, 0] = np.nan
    bad_support = problem.support.copy()
    bad_support[0, 0, 0] = 1.1
    nan_coefficients = problem.coefficients.copy()
    nan_coefficients[0, 0, 0] = np.nan
    bad_weights = problem.weights.copy()
    bad_weights[0] = 0
    hidden = observed.copy()
    hidden[:, model.MISSING] = .1
    cases = [
        ("unnormalized_probability", lambda: altered(probabilities=problem.probabilities*2)),
        ("zero_probability", lambda: altered(probabilities=bad_probability)),
        ("nonfinite_probability", lambda: altered(probabilities=nan_probability)),
        ("support_outside_box", lambda: altered(support=bad_support)),
        ("nonfinite_coefficients", lambda: altered(coefficients=nan_coefficients)),
        ("zero_weight", lambda: altered(weights=bad_weights)),
        ("duplicate_candidate_identity", lambda: altered(candidate_ids=("same",)*3)),
        ("invalid_input_identity", lambda: altered(input_digest="missing")),
        ("invalid_initial_shape", lambda: solve(problem, plan, initial[:, :, :1])),
        ("initial_outside_box", lambda: solve(problem, plan, np.full_like(initial, 1.1))),
        ("negative_iteration_count", lambda: solve(problem, changed_plan(plan, steps=-1), initial)),
        ("incomplete_whole_candidate_budget", lambda: solve(problem, changed_plan(plan,
            max_units_per_context=result.admission["upper_units_per_context"]-1), initial)),
        ("negative_tariff", lambda: solve(problem, changed_plan(plan, external_units=-1), initial)),
        ("unknown_iteration_mode", lambda: solve(problem, changed_plan(plan, mode="automatic"), initial)),
        ("realized_target_argument", lambda: solve(problem, plan, initial, realized_target=np.zeros(2))),
        ("different_execution_same_problem", lambda: finite_pullback(result, bars)),
        ("nonfinite_cotangent", lambda: cotangent(result, np.full_like(result.final.value, np.nan))),
        ("negative_Emit_fee", lambda: settle_emit(result, -.01)),
        ("tied_branch_gradient", lambda: settle_emit(tied)),
        ("plain_iteration_without_contraction", lambda: solve(wide, WorkPlan(2, 10000, (0,), mode="plain"))),
        ("unobserved_pixel_injection", lambda: from_joint_law(hidden, law)),
        ("other_bridge_cotangents", lambda: bridge_other.pullback(zero_gradient)),
        ("total_input_without_law_map", lambda: bridge.total_input(bridge_bars, None)),
        ("missing_complete_joint_law", lambda: from_joint_law(observed, None)),
    ]
    originals = kernel.evaluate, kernel.pullback
    calls = []
    def prohibited(*args, **kwargs):
        calls.append("moment_kernel")
        raise AssertionError("Invalid requests reached the moment kernel")
    kernel.evaluate = kernel.pullback = prohibited
    refused = []
    try:
        for name, call in cases:
            try:
                call()
            except (ValueError, TypeError) as exc:
                refused.append({"name": name, "exception": type(exc).__name__, "message": str(exc)})
            else:
                raise AssertionError("Invalid request was accepted: "+name)
    finally:
        kernel.evaluate, kernel.pullback = originals
    if len(refused) != 24 or calls:
        raise AssertionError("Pre-kernel refusal accounting changed")
    residual_problem = TerminalProblem(np.ones((1, 1)), np.full((1, 1, 1), 1e-200),
        np.zeros((1, 1, 1)), np.ones(1), ("single",),
        source_id("residual-underflow-input"), source_id("residual-underflow-law"))
    context_problem = TerminalProblem(np.ones((3, 1)), np.zeros((3, 1, 1)),
        np.zeros((3, 1, 1)), np.ones(1), ("single",),
        source_id("context-normalization-input"), source_id("context-normalization-law"))
    context_result = solve(context_problem, WorkPlan(0, 1000, (0,), price_per_unit=0),
                           np.zeros((3, 1, 1)))
    numeric = []
    for name, call in (("nonzero_credit_product_underflow", lambda: kernel.multiply(1e-200, 1e-200)),
                       ("nonzero_residual_square_underflow",
                        lambda: solve(residual_problem, WorkPlan(0, 1000, (0,)), np.zeros((1, 1, 1)))),
                       ("positive_normalized_context_underflow",
                        lambda: settle_emit(context_result, np.array([0., 186.25, 186.25])))):
        try:
            call()
        except (FloatingPointError, WorkFailure) as exc:
            cause = exc.cause if isinstance(exc, WorkFailure) else exc
            if not isinstance(cause, FloatingPointError):
                raise AssertionError("Numerical refusal lost its expected cause") from exc
            entry = {"name": name, "exception": type(cause).__name__, "message": str(cause)}
            if name == "nonzero_residual_square_underflow":
                if not isinstance(exc, WorkFailure) or not any(row["kind"] == "final_residual"
                        and row.get("status") == "failed_attempt" for row in exc.ledger):
                    raise AssertionError("Residual work was not recorded before its failure") from exc
                entry["original_partial_ledger"] = list(exc.ledger)
            if name == "positive_normalized_context_underflow" and "normalized context" not in str(cause):
                raise AssertionError("The fixed fixture did not reach post-normalization underflow") from exc
            numeric.append(entry)
        else:
            raise AssertionError("Numerical invalidity was silently accepted: "+name)
    underflow = TerminalProblem(np.array([[np.nextafter(0., 1.), 1.]]),
        np.array([[[0.], [1.]]]), np.array([[[2., -2.]]]), np.array([1.]), ("single",),
        source_id("underflow-input"), source_id("underflow-law"))
    try:
        solve(underflow, WorkPlan(0, 10000, (0,)))
    except WorkFailure as exc:
        if not isinstance(exc.cause, FloatingPointError) or not any(row.get("status") == "failed_attempt" for row in exc.ledger):
            raise AssertionError("The numerical work failure lost its cause or original attempt") from exc
        numeric.append({"name": "positive_posterior_underflow", "exception": type(exc.cause).__name__,
                        "message": str(exc.cause), "original_partial_ledger": list(exc.ledger)})
    else:
        raise AssertionError("A vanished support likelihood was silently accepted")
    return {"rejections": refused, "pre_kernel_rejections": len(refused),
            "moment_kernel_calls_during_rejections": len(calls), "numeric_rejections": numeric,
            "object_identity_guards_are_not_a_security_proof_against_arbitrary_object_mutation": True}
