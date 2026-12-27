"""Same GN update with forward or explicit batched reverse full Jacobians."""
import time
START = time.perf_counter_ns()
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(REPO / "tools/hcsn/forward_tangent_edit_20261227"))
import tangent
from meter import Monitor, BudgetExhausted

P = json.loads((HERE / "PROTOCOL.json").read_text())
OUT = HERE / "results"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tangent.json_value(value), indent=2, allow_nan=False) + "\n")


def verify_sources():
    for path, expected in P["upstream_source_sha256"].items():
        assert hashlib.sha256((REPO / path).read_bytes()).hexdigest() == expected, path
    assert hashlib.sha256((HERE.parent / "meter.py").read_bytes()).hexdigest() == P["meter_source_sha256"]
    assert hashlib.sha256((HERE.parent / "PROTOCOL.json").read_bytes()).hexdigest() == P["first_protocol_sha256"]
    assert hashlib.sha256((HERE.parent / "results/summary.json").read_bytes()).hexdigest() == P["first_summary_sha256"]


def setup():
    original = P["upstream_protocol"]
    operator = tangent.MovingImplicit()
    t = np.arange(1, 65, dtype=float)
    inputs = np.column_stack([np.sin(.13*t), np.cos(.07*t)])
    goals = np.column_stack([.45 + .06*np.sin(.13*t) - .025*np.cos(.07*t), .065 + .006*np.cos(.09*t)])
    task = tangent.problem(operator, inputs, original["initial_state"], original["head_rows"],
                           goals, retained_design=original["retained_design"])
    return task, np.asarray(original["initial_theta"], dtype=float)


def linearize(task, theta, method, meter, role):
    reverse = method == "reverse_jacobian_gn"
    trace = tangent.forward(task, theta, meter.work, role=role, linearize=not reverse)
    if reverse:
        assert trace.jacobian is None and trace.terminal_tangent is None
        columns = task.goals.size
        adjoint = np.zeros((3, columns))
        parameter = np.zeros((6, columns))
        minimum_slope = float("inf")
        meter.add(role, reverse_full_jacobian_sweeps=1, reverse_output_seed_columns=columns)
        for index in range(len(task.inputs)-1, -1, -1):
            row = np.r_[task.inputs[index], 1.0]
            a, b, observation, slope = tangent.local_jacobians(
                task.operator, trace.states[index+1], row @ theta)
            adjoint[:, 2*index:2*index+2] += observation.T @ task.head[:2]
            forcing = np.kron(row, np.eye(2))
            parameter += forcing.T @ (b.T @ adjoint)
            adjoint = a.T @ adjoint
            minimum_slope = min(minimum_slope, slope)
            meter.work.add(role, local_jacobians=1)
            meter.add(role, reverse_state_steps=1, reverse_propagated_seed_columns=columns,
                      reverse_matrix_multiply_calls=4)
        jacobian = tangent.frozen(parameter.T.reshape(*task.goals.shape, 6))
        if not np.isfinite(jacobian).all():
            raise ArithmeticError("nonfinite reverse Jacobian")
        # Public Trace content binding describes these actual arrays. This does
        # not authenticate a source, adopt weights or claim a forward tangent.
        trace = replace(trace, jacobian=jacobian, minimum_root_slope=minimum_slope, identity="")
        trace = replace(trace, identity=tangent.trace_identity(trace))
        record = meter.extra[role]
        workspace = adjoint.nbytes + parameter.nbytes + forcing.nbytes + a.nbytes + b.nbytes + observation.nbytes + row.nbytes
        record["maximum_named_reverse_workspace_bytes"] = max(record["maximum_named_reverse_workspace_bytes"], workspace)
    record = meter.extra[role]
    size = sum(x.nbytes for x in vars(trace).values() if isinstance(x, np.ndarray))
    record["maximum_returned_linearized_trace_array_bytes"] = max(record["maximum_returned_linearized_trace_array_bytes"], size)
    return trace


def validate(task, theta, meter, full):
    forward = linearize(task, theta, "forward_gn", meter, "validation/forward")
    reverse = linearize(task, theta, "reverse_jacobian_gn", meter, "validation/reverse")
    scale = max(1.0, float(np.max(abs(forward.jacobian))))
    difference = float(np.max(abs(forward.jacobian - reverse.jacobian))) / scale
    directions = np.eye(6) if full else [np.cos(np.arange(6) + .2)]
    if not full:
        directions[0] /= np.linalg.norm(directions[0])
    h = P["validation"]["finite_difference_step"]
    errors = []
    for d in directions:
        plus = tangent.forward(task, theta + h*d.reshape(3, 2), meter.work, role="validation/fd")
        minus = tangent.forward(task, theta - h*d.reshape(3, 2), meter.work, role="validation/fd")
        finite = (plus.predictions - minus.predictions) / (2*h)
        exact = reverse.jacobian @ d
        errors.append(float(np.max(abs(finite-exact))) / max(1.0, float(np.max(abs(exact)))))
    passed = bool(np.array_equal(forward.predictions, reverse.predictions)
                  and difference <= P["validation"]["forward_reverse_jacobian_scaled_tolerance"]
                  and max(errors) <= P["validation"]["finite_difference_scaled_tolerance"])
    return dict(passed=passed, jacobian_scaled_difference=difference,
                finite_difference_scaled_errors=errors)


def train(task, initial, method, meter):
    options = P["optimizer"]
    threshold = P["quality_gate"]["sum_squared_loss_at_most"]
    theta = initial.copy()
    history = []
    initial_loss = None
    reason = "update_budget"
    error_text = None
    meter.training = True
    try:
        for iteration in range(options["maximum_updates"]):
            trace = linearize(task, theta, method, meter, "training_linearization")
            if initial_loss is None:
                initial_loss = trace.loss
            if trace.loss <= threshold:
                reason = "quality_threshold"
                break
            decision = tangent.update(
                task, theta, trace, meter.work,
                damping=options["gn_damping"], trust_radius=options["trust_radius"],
                armijo=options["armijo"], max_halvings=options["maximum_halvings"],
                min_improvement=options["minimum_resolved_improvement"])
            decision["iteration"] = iteration
            history.append(decision)
            if not decision["accepted"]:
                reason = decision["reason"]
                break
            theta = decision["theta"]
            if decision["loss_after"] <= threshold:
                reason = "quality_threshold"
                break
    except (BudgetExhausted, ValueError, ArithmeticError) as error:
        reason = "rollout_budget" if isinstance(error, BudgetExhausted) else "numerical_failure"
        error_text = f"{type(error).__name__}: {error}"
    finally:
        meter.training = False
    return dict(theta=theta, history=history, initial_loss=initial_loss,
                stopping_reason=reason, error=error_text,
                accepted_updates=sum(x["accepted"] for x in history))


def trial(method, repetition):
    start = time.perf_counter_ns()
    record = dict(method=method, repetition=repetition, status="started")
    with Monitor(P["optimizer"]["maximum_training_rollouts"]) as meter:
        try:
            tick = time.perf_counter_ns()
            task, initial = setup()
            record["setup_ns"] = time.perf_counter_ns() - tick
            tick, cpu_tick = time.perf_counter_ns(), time.process_time_ns()
            fit = train(task, initial, method, meter)
            record["training_cpu_ns"] = time.process_time_ns() - cpu_tick
            record["training_ns"] = time.perf_counter_ns() - tick
            record["training_work"] = meter.snapshot()
            record["fit"] = fit
            tick = time.perf_counter_ns()
            final = tangent.forward(task, fit["theta"], meter.work, role="final_replay")
            retained = tangent.problem(task.operator, np.zeros((16, 2)), task.initial,
                                       task.head, np.zeros((16, 2)), retained_design=task.retained_design)
            before = tangent.forward(retained, initial, meter.work, role="retained_before")
            after = tangent.forward(retained, fit["theta"], meter.work, role="retained_after")
            record["final_and_retention_ns"] = time.perf_counter_ns() - tick
            tick = time.perf_counter_ns()
            check = validate(task, fit["theta"], meter, full=False)
            record["derivative_validation_ns"] = time.perf_counter_ns() - tick
            record.update(final_loss=final.loss, final_theta=fit["theta"], derivative_check=check,
                          retained_state_drift=float(np.max(abs(before.states-after.states))),
                          fixed_intercepts_bitwise=bool(np.array_equal(initial[-1], fit["theta"][-1])))
            record["work"] = meter.snapshot()
            record["validation_passed"] = bool(
                check["passed"] and record["retained_state_drift"] == 0
                and record["fixed_intercepts_bitwise"] and record["work"]["ledger_matches"]
                and record["work"]["root_accounting"]["total_step_root_count_complete"])
            record["quality_met"] = bool(final.loss <= P["quality_gate"]["sum_squared_loss_at_most"]
                                          and record["validation_passed"])
            record["status"] = "quality_met" if record["quality_met"] else "budget_or_quality_failure"
            record["setup_training_and_required_replays_ns"] = (
                record["setup_ns"] + record["training_ns"] + record["final_and_retention_ns"])
        except Exception as error:
            record.update(status="execution_failed", quality_met=False, validation_passed=False,
                          error=f"{type(error).__name__}: {error}", work=meter.snapshot())
        record["compute_ns"] = time.perf_counter_ns()-start
        record["all_forward_events"] = meter.events
        save(OUT / "trials" / f"{repetition}_{method}.json", record)
    print(json.dumps({k: record.get(k) for k in (
        "method", "repetition", "status", "final_loss", "training_ns", "training_cpu_ns")}), flush=True)
    return record


def summarize(rows):
    metrics = ("training_ns", "training_cpu_ns", "setup_training_and_required_replays_ns")
    result = dict(repetitions=len(rows), successful_quality_runs=sum(row["quality_met"] for row in rows),
                  validation_failures=sum(not row["validation_passed"] for row in rows),
                  final_losses=[row.get("final_loss") for row in rows],
                  accepted_updates=[row.get("fit", {}).get("accepted_updates") for row in rows],
                  stopping_reasons=[row.get("fit", {}).get("stopping_reason") for row in rows])
    for name in metrics:
        values = [row[name] for row in rows if name in row]
        result[name] = dict(values=values, median=statistics.median(values) if values else None,
                            minimum=min(values) if values else None, maximum=max(values) if values else None)
    for name in ("training_rollouts", "tangent_columns", "successful_step_root_evaluations",
                 "svd_calls", "least_squares_solves", "local_jacobians"):
        result[name] = [row.get("training_work", {}).get("training_rollouts") if name == "training_rollouts"
                        else row.get("training_work", {}).get("totals", {}).get(name, 0) for row in rows]
    result["linearization_extras"] = [row.get("training_work", {}).get("extra_roles", {}).get(
        "training_linearization", {}) for row in rows]
    return result


def main():
    if OUT.exists():
        raise FileExistsError("preserve all previous result receipts")
    verify_sources()
    OUT.mkdir()
    with Monitor(P["optimizer"]["maximum_training_rollouts"]) as meter:
        tick = time.perf_counter_ns()
        task, initial = setup()
        check = validate(task, initial, meter, full=True)
        record = dict(check=check, work=meter.snapshot(), elapsed_ns=time.perf_counter_ns()-tick,
                      all_forward_events=meter.events)
        save(OUT / "initial_derivative_validation.json", record)
        if not check["passed"] or not record["work"]["ledger_matches"]:
            raise AssertionError("registered initial derivative validation failed")
    trials = []
    for repetition in range(P["repetitions"]["per_method"]):
        verify_sources()
        order = P["methods"] if repetition % 2 == 0 else P["methods"][::-1]
        for method in order:
            trials.append(trial(method, repetition))
    verify_sources()
    result = dict(
        schema="hepta.hcsn.gn-direction-comparison.v1", protocol=P,
        protocol_sha256=hashlib.sha256((HERE / "PROTOCOL.json").read_bytes()).hexdigest(),
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob("*.py")},
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                         machine=platform.machine(), threads=1),
        initial_derivative_check=check,
        summaries={method: summarize([row for row in trials if row["method"] == method]) for method in P["methods"]},
        protocol_valid=bool(all(row["validation_passed"] for row in trials)),
        all_methods_met_quality=bool(all(row["quality_met"] for row in trials)),
        script_elapsed_ns_before_final_serialization=time.perf_counter_ns()-START,
        trial_receipts=[f"trials/{row['repetition']}_{row['method']}.json" for row in trials],
        scope=P["scope"])
    save(OUT / "summary.json", result)
    print(json.dumps({"protocol_valid": result["protocol_valid"], "summaries": result["summaries"]}, indent=2), flush=True)
    if not result["protocol_valid"]:
        raise AssertionError("invalid comparison; retain all failure receipts")


if __name__ == "__main__":
    main()
