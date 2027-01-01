"""Finite literal controls for the new event algebra; NOT run at authoring.

No model import, event locator, ODE, numerical differentiation, solver, network,
or old test suite. Expected values are the independent hand calculations in the
mathematical interface. Run once only after Root's separate admission.
"""
from copy import deepcopy
from fractions import Fraction
import json
import sys
import event_pullback as kernel
from phase_event_geometry import phase_parameter_columns, phase_reset_geometry

REPORT = {
    "schema": "hepta.hcsn.single-event-literal-controls.v1",
    "status": "started", "groups_attempted": 0, "groups_completed": 0,
    "checks_attempted": 0, "checks_passed": 0,
    "api_calls_attempted": 0, "api_calls_returned": 0,
    "expected_refusals": 0, "cases": [],
    "returned_records": [], "rejection_records": [],
    "model_calls": 0, "flow_calls": 0, "ode_solves": 0,
    "event_location_calls": 0, "old_suite_calls": 0,
}


def check(condition):
    REPORT["checks_attempted"] += 1
    if not condition:
        raise AssertionError("literal control comparison failed")
    REPORT["checks_passed"] += 1


def call(api, *args):
    REPORT["api_calls_attempted"] += 1
    trace = {}
    try:
        result = api(*args, trace=trace)
    except BaseException:
        REPORT["last_failed_api_trace"] = trace
        raise
    REPORT["api_calls_returned"] += 1
    REPORT["returned_records"].append(dict(
        group=REPORT["current_group"], api=api.__name__,
        result=kernel.json_ready(result)))
    check(trace["status"] == "completed")
    check(trace["arithmetic_attempted"] == trace["arithmetic_returned"]
          == trace["arithmetic_accepted"])
    check(trace["inputs_attempted"] == trace["inputs_accepted"])
    check(result["work"] == trace)
    return result


def base():
    return dict(
        segment_left=0, time=1, segment_right=2, guard_value=0,
        f_minus=[1], f_plus=[2], lambda_plus=[5],
        guard_q=[1], guard_t=0, reset_q=[[1]], reset_t=[0],
        running_minus=0, running_plus=0, junction_q=[0], junction_t=0,
        guard_theta=[], reset_theta=[[]], junction_theta=[])


def event_case(jet, expected):
    before = deepcopy(jet)
    result = call(kernel.event_pullback, jet)
    check(jet == before)
    check(result["hamiltonian_time_identity_residual"] == 0)
    check(result["actual_root_isolation_verified"] is False)
    check(result["brownian_first_passage_supported"] is False)
    for key, value in expected.items():
        check(result[key] == value)
    return result


def group(name, function):
    REPORT["groups_attempted"] += 1
    REPORT["current_group"] = name
    try:
        function()
    except BaseException as error:
        REPORT["cases"].append(dict(name=name, status="failed",
                                    error_type=type(error).__name__))
        raise
    REPORT["groups_completed"] += 1
    REPORT["cases"].append(dict(name=name, status="passed"))


def drift_jump():
    event_case(base(), dict(
        gamma=1, v=[1], saltation=[[2]], lambda_minus=[10],
        guard_multiplier_mu=-5))


def threshold_and_constant_reset():
    jet = base()
    jet.update(reset_q=[[0]], guard_theta=[-1, 0],
               reset_theta=[[0, 1]], junction_theta=[0, 0])
    event_case(jet, dict(
        gamma=1, v=[2], saltation=[[2]], lambda_minus=[10],
        guard_multiplier_mu=-10, event_theta_gradient=[-10, 5],
        event_state_theta=[[-2, 1]], event_time_theta=[1, 0],
        event_time_state=[-1]))


def time_dependent_reset():
    jet = base()
    jet.update(f_plus=[0], reset_q=[[0]], reset_t=[1], lambda_plus=[1])
    event_case(jet, dict(
        v=[-1], saltation=[[-1]], lambda_minus=[-1],
        guard_multiplier_mu=1))


def running_and_junction_cost():
    jet = base()
    jet.update(lambda_plus=[0], running_minus=2, running_plus=5,
               junction_q=[7], junction_t=4)
    event_case(jet, dict(
        b_junction=8, saltation=[[2]], lambda_minus=[-1],
        guard_multiplier_mu=8))


def moving_guard():
    jet = base()
    jet.update(f_plus=[1], lambda_plus=[0], guard_t=-0.5, junction_t=3)
    event_case(jet, dict(
        gamma=Fraction(1, 2), v=[0], saltation=[[1]],
        lambda_minus=[-6], guard_multiplier_mu=6))


def rectangular_reset():
    jet = base()
    jet.update(f_minus=[1, 2], f_plus=[5], lambda_plus=[3],
               guard_q=[1, -1], guard_t=2, reset_q=[[2, -1]],
               reset_t=[3], running_minus=7, running_plus=3,
               junction_q=[4, 1], junction_t=-2,
               guard_theta=[3, -2], reset_theta=[[6, -1]],
               junction_theta=[-2, 5])
    event_case(jet, dict(
        gamma=1, v=[2], b_junction=8, saltation=[[4, -3]],
        lambda_minus=[8, 0], guard_multiplier_mu=2,
        event_theta_gradient=[10, 6], event_state_theta=[[12, -5]],
        event_time_state=[-1, 1], event_time_theta=[-3, 2]))


def negative_crossing():
    jet = base()
    jet.update(f_minus=[-2], f_plus=[-4], lambda_plus=[3],
               guard_theta=[-1], reset_theta=[[0]], junction_theta=[0])
    event_case(jet, dict(
        gamma=-2, v=[-2], saltation=[[2]], lambda_minus=[6],
        guard_multiplier_mu=-3, event_theta_gradient=[-3],
        event_state_theta=[[-1]]))

def phase_geometry_and_columns():
    geometry = call(phase_reset_geometry, [1, 2, 3, 4], 1, 0)
    check(geometry["state_plus"] == [0, 2, 3, 4])
    check(geometry["guard_value"] == 0)
    check(geometry["existing_financial_default_semantics"] is False)
    row = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
    columns = call(phase_parameter_columns, [row, row, row, row])
    wanted = [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15, 0, 0]
    check(columns["f_theta"] == [wanted, wanted, wanted, wanted])
    jet = base()
    jet.update(f_minus=[1, 2, 3, 4], f_plus=[2, 2, 3, 4],
               lambda_plus=[2, 3, 5, 7], junction_q=[0, 0, 0, 0],
               junction_theta=[0] * 16)
    for name in ("guard_value", "guard_q", "guard_t", "reset_q", "reset_t",
                 "guard_theta", "reset_theta"):
        jet[name] = geometry[name]
    event_case(jet, dict(
        gamma=1, v=[2, 0, 0, 0],
        saltation=[[2, 0, 0, 0], [0, 1, 0, 0],
                   [0, 0, 1, 0], [0, 0, 0, 1]],
        lambda_minus=[4, 3, 5, 7],
        event_theta_gradient=[0] * 14 + [-4, 2]))


def continuous_density():
    result = call(kernel.continuous_parameter_density,
                  [[1, 2], [3, 4]], [5, 7], [11, 13])
    check(result["gradient_density"] == [37, 51])
    check(result["integration_performed"] is False)


def total_gradient():
    result = call(kernel.total_static_gradient,
                  [[1, 2], [3, 4]], [5, 6], [7, 8],
                  [[1, 0], [0, 2]], [9, 10])
    check(result["gradient"] == [25, 40])
    check(result["segment_count"] == 2)
    check(result["event_count"] == 1)


def refuse(updates):
    jet = base()
    jet.update(updates)
    trace = {}
    REPORT["api_calls_attempted"] += 1
    try:
        kernel.event_pullback(jet, trace=trace)
    except ValueError:
        REPORT["expected_refusals"] += 1
        REPORT["rejection_records"].append(dict(
            group=REPORT["current_group"], api="event_pullback",
            trace=dict(trace)))
    except BaseException:
        REPORT["last_failed_api_trace"] = trace
        raise
    else:
        raise AssertionError("invalid event jet was accepted")
    check(trace["status"] == "failed")
    check(trace["error_type"] == "ValueError")
    check(trace["arithmetic_attempted"] >= trace["arithmetic_returned"]
          >= trace["arithmetic_accepted"])
    check(trace["inputs_attempted"] >= trace["inputs_accepted"])


def main():
    try:
        positives = (
            ("drift_jump", drift_jump),
            ("threshold_and_constant_reset", threshold_and_constant_reset),
            ("time_dependent_reset", time_dependent_reset),
            ("running_and_junction_cost", running_and_junction_cost),
            ("moving_guard", moving_guard),
            ("rectangular_reset", rectangular_reset),
            ("negative_crossing", negative_crossing),
            ("phase_geometry_and_columns", phase_geometry_and_columns),
            ("continuous_density", continuous_density),
            ("total_gradient", total_gradient),
        )
        for name, function in positives:
            group(name, function)
        negatives = (
            ("grazing", {"f_minus": [0]}),
            ("off_guard", {"guard_value": 1}),
            ("segment_boundary", {"time": 0}),
            ("reset_shape", {"reset_q": []}),
            ("parameter_shape", {"guard_theta": [-1]}),
            ("nonfinite", {"f_plus": [float("inf")]}),
            ("boolean_scalar", {"guard_t": False}),
            ("input_bit_cap", {"guard_t": 1 << 8192}),
        )
        for name, updates in negatives:
            group(name, lambda updates=updates: refuse(updates))
        check(REPORT["groups_completed"] == 18)
        check(REPORT["api_calls_attempted"] == 20)
        check(REPORT["api_calls_returned"] == 12)
        check(REPORT["expected_refusals"] == 8)
        REPORT["status"] = "passed"
    except BaseException as error:
        REPORT["status"] = "failed"
        REPORT["error_type"] = type(error).__name__
        raise
    finally:
        wire = json.dumps(REPORT, sort_keys=True, allow_nan=False) + "\n"
        if len(wire.encode("utf-8")) > 262144:
            fallback = dict(schema=REPORT["schema"], status="failed",
                            error_type="OutputLimitExceeded",
                            groups_completed=REPORT["groups_completed"],
                            numerical_records_retained=False)
            sys.stdout.write(json.dumps(fallback, sort_keys=True) + "\n")
            sys.stdout.flush()
            raise ValueError("literal control output exceeds 262144 bytes")
        sys.stdout.write(wire)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
