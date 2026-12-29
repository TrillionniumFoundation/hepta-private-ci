"""Fixed contraction examples, complete work accounting, and Emit fee timing."""
import numpy as np
import solver_kernel as kernel
from solver_problem import ETA, TerminalProblem, WorkPlan
from finite_solver import solve, settle_emit
from solver_reference import driver
from finite_qualification_support import fixture, source_id


def symmetric_problem(dimension, weight):
    return TerminalProblem(np.array([[.5, .5]]),
        np.stack((np.zeros(dimension), np.ones(dimension)))[None, :, :],
        np.full((1, 1, 2), .5), np.full(dimension, weight), ("single",),
        source_id("symmetric-contraction-input"), source_id("symmetric-contraction-law"))


def run_checks():
    problem = symmetric_problem(32, 1/128)
    initial = np.full((1, 1, 32), .2)
    optimum = kernel.evaluate(problem, np.full_like(initial, .5))
    contractions = []
    for mode, expected in (("plain", .5), ("damped", .2)):
        result = solve(problem, WorkPlan(12, 100000, (0,), price_per_unit=0, mode=mode), initial)
        bound = result.admission["contraction_real_bound"]
        if abs(bound-expected) > 2e-15:
            raise AssertionError("The declared contraction constant changed")
        errors = [float(np.sqrt(np.sum(problem.weights*(e.point-.5)**2))) for e in result.evaluations]
        for k, value in enumerate(errors):
            if value > bound**k*errors[0]+2e-15:
                raise AssertionError("Fixed symmetric iteration exceeded its numerical comparison bound")
        gap = float((result.final.value-optimum.value)[0, 0])
        residual_bound = float(result.residual_squared[0, 0])
        if gap < -3e-14 or gap > residual_bound+3e-14:
            raise AssertionError("The numerical residual diagnostic contradicted the real bound")
        contractions.append({"mode": mode, "alpha": result.admission["alpha"],
                             "q_real_bound": bound, "weighted_error_sequence": errors,
                             "computed_value_gap": gap, "computed_residual_bound": residual_bound})
    wide = symmetric_problem(1, 1.)
    point = np.full((1, 1, 1), .1)
    raw = [float(point[0, 0, 0])]
    for _ in range(41):
        point = kernel.evaluate(wide, point).target_mean
        raw.append(float(point[0, 0, 0]))
    if abs(raw[-1]-raw[-2]) <= .5 or abs(raw[-1]-raw[-3]) > 1e-10:
        raise AssertionError("The predetermined raw-T two-cycle was not exposed")
    damped = solve(wide, WorkPlan(40, 100000, (0,), price_per_unit=0), np.full((1, 1, 1), .1))
    if np.max(abs(damped.final.point-.5)) > 1e-10:
        raise AssertionError("The admitted damped two-point example failed to converge")
    endpoints = []
    for endpoint in (0., 1.):
        p = TerminalProblem(np.array([[.2, .5, .3]]), np.full((1, 3, 2), endpoint),
                            np.array([[[.15, .55, .95]]]), np.full(2, 1/128), ("one",),
                            source_id("endpoint-input"), source_id("endpoint-law"))
        e = solve(p, WorkPlan(1, 10000, (0,), price_per_unit=0, mode="plain"))
        if not np.array_equal(e.final.point, np.full((1, 1, 2), endpoint)):
            raise AssertionError("Stable support averaging failed at a unit-box endpoint")
        endpoints.append({"endpoint": endpoint, "exact_output_words": True})
    p, initial, plan = fixture()
    original = kernel.evaluate
    calls = []
    def counted(problem, point):
        calls.append(tuple(point.shape))
        return original(problem, point)
    kernel.evaluate = counted
    try:
        result = solve(p, plan, initial)
    finally:
        kernel.evaluate = original
    n, c, k, d = p.shape
    scans = sum(row.get("support_visits", 0) for row in result.ledger)
    updates = sum(row.get("coordinates", 0) for row in result.ledger if row["kind"] == "coordinate_update")
    residual_work = sum(row.get("coordinates", 0) for row in result.ledger if row["kind"] == "final_residual")
    expected_common = (plan.external_units+c*(plan.setup_units_per_candidate+plan.comparison_units_per_candidate)
                       + c*k*(plan.steps+1)+c*d*(plan.steps*plan.update_units_per_coordinate
                                              + plan.residual_units_per_coordinate))
    if (len(calls) != plan.steps+1 or any(shape != (n, c, d) for shape in calls)
            or scans != n*c*k*(plan.steps+1) or updates != n*c*d*plan.steps
            or residual_work != n*c*d or expected_common != result.admission["common_units_per_context"]):
        raise AssertionError("The whole candidate workload was not measured consistently")
    selected_only_common = (plan.external_units+plan.setup_units_per_candidate+plan.comparison_units_per_candidate
                            + k*(plan.steps+1)+d*(plan.steps*plan.update_units_per_coordinate
                                                + plan.residual_units_per_coordinate))
    omitted_fee = (expected_common-selected_only_common)*plan.price_per_unit
    if omitted_fee <= 0:
        raise AssertionError("The fixture did not expose the cost of rejected candidates")
    extra = np.array([.003, .005])
    settled = settle_emit(result, extra)
    selected_j = result.final.point[np.arange(n), result.selected]
    selected_a = p.coefficients[np.arange(n), result.selected]
    rewards = (selected_a-np.sum((selected_j[:, None, :]-p.support)**2*p.weights, axis=-1)
               - result.fee[:, None]-extra[:, None])
    literal_root_loss = float(np.log(np.mean(np.sum(p.probabilities*np.exp(-ETA*rewards), axis=1)))/ETA)
    error = abs(literal_root_loss-settled.root_loss)
    if error > 3e-14:
        raise AssertionError("The complete target-law settlement disagreed with its exact finite atoms")
    children = np.array([[.4, .6]])
    features = np.zeros((1, 8))
    fee = .01
    correctly_timed = driver.implicit_pair(children-fee, features).value
    root_subtraction = driver.implicit_pair(children, features).value-fee
    timing_difference = float(np.max(abs(correctly_timed-root_subtraction)))
    if timing_difference < 1e-5:
        raise AssertionError("The fixed nonlinear-parent fee timing negative control vanished")
    return {"contraction_examples": contractions, "unsafe_plain_T_two_cycle": raw,
            "wide_profile_damped_final": damped.final.point.tolist(), "endpoints": endpoints,
            "all_candidate_kernel_calls": len(calls), "all_candidate_support_visits": scans,
            "all_candidate_update_coordinates": updates, "all_candidate_residual_coordinates": residual_work,
            "common_units_per_context": expected_common, "actual_units": result.units.tolist(),
            "negative_selected_only_fee_undercharge": omitted_fee,
            "complete_joint_atom_settlement_error": error,
            "negative_moving_Emit_fee_outside_nonlinear_parent": timing_difference,
            "work_ledger": list(result.ledger), "actual_codec_calls": 0,
            "actual_posterior_estimator_calls": 0,
            "residual_numbers_are_diagnostics_not_certified_IEEE_intervals": True}, wide
