"""Registered same-task comparison; original HCSN source remains untouched."""
import time
PROCESS_START = time.perf_counter_ns()
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools/hcsn/forward_tangent_edit_20261227"))
import tangent
from meter import Monitor
from methods import gradient, train

PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())
OUT = HERE / "results"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tangent.json_value(value), indent=2, allow_nan=False) + "\n")


def median_or_none(values):
    values = list(values)
    return statistics.median(values) if values else None


def verify_sources():
    for relative, expected in PROTOCOL["upstream_source_sha256"].items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"registered upstream source changed: {relative}")


def setup_task():
    original = PROTOCOL["upstream_protocol"]
    operator = tangent.MovingImplicit()
    index = np.arange(1, original["time_steps"] + 1, dtype=float)
    inputs = np.column_stack([np.sin(.13 * index), np.cos(.07 * index)])
    goals = np.column_stack([.45 + .06 * np.sin(.13 * index) - .025 * np.cos(.07 * index),
                            .065 + .006 * np.cos(.09 * index)])
    task = tangent.problem(operator, inputs, original["initial_state"], original["head_rows"],
                           goals, retained_design=original["retained_design"])
    return task, np.asarray(original["initial_theta"], dtype=float)


def checked_gradient(task, theta, meter, role, full):
    forward = tangent.forward(task, theta, meter.work, role=role + "/forward", linearize=True)
    reverse = tangent.forward(task, theta, meter.work, role=role + "/reverse")
    gf = gradient(task, theta, forward, "forward", meter, role + "/forward")
    gr = gradient(task, theta, reverse, "reverse", meter, role + "/reverse")
    scale = max(1.0, float(np.max(abs(gf))), float(np.max(abs(gr))))
    cross_error = float(np.max(abs(gf - gr))) / scale
    if full:
        directions = np.eye(6)
    else:
        direction = np.cos(np.arange(6) + .2)
        directions = [direction / np.linalg.norm(direction)]
    step = PROTOCOL["derivative_validation"]["finite_difference_step"]
    finite, exact = [], []
    for direction in directions:
        plus = tangent.forward(task, theta + step * direction.reshape(3, 2), meter.work,
                               role=role + "/finite_difference")
        minus = tangent.forward(task, theta - step * direction.reshape(3, 2), meter.work,
                                role=role + "/finite_difference")
        finite.append((plus.loss - minus.loss) / (2 * step))
        exact.append(float(gr @ direction))
    fd_error = float(np.max(abs(np.asarray(finite) - exact))) / max(1.0, float(np.max(np.abs(exact))))
    passed = bool(np.array_equal(forward.predictions, reverse.predictions)
                  and cross_error <= PROTOCOL["derivative_validation"]["forward_reverse_scaled_tolerance"]
                  and fd_error <= PROTOCOL["derivative_validation"]["finite_difference_scaled_tolerance"])
    return dict(passed=passed, forward_reverse_scaled_error=cross_error,
                finite_difference_scaled_error=fd_error, gradient_forward=gf,
                gradient_reverse=gr, finite_differences=finite, analytic_directional=exact)


def gradient_probe(repetition):
    start = time.perf_counter_ns()
    with Monitor(PROTOCOL["optimizer"]["maximum_training_rollouts"]) as meter:
        setup = time.perf_counter_ns()
        task, theta = setup_task()
        setup_ns = time.perf_counter_ns() - setup
        results = {}
        order = ("forward", "reverse") if repetition % 2 == 0 else ("reverse", "forward")
        for route in order:
            tick = time.perf_counter_ns()
            trace = tangent.forward(task, theta, meter.work, role="probe/" + route,
                                    linearize=route == "forward")
            value = gradient(task, theta, trace, route, meter, "probe/" + route)
            results[route] = dict(elapsed_ns=time.perf_counter_ns() - tick, loss=trace.loss,
                                  gradient=value)
        difference = float(np.max(abs(results["forward"]["gradient"] - results["reverse"]["gradient"])))
        record = dict(repetition=repetition, order=order, setup_ns=setup_ns,
                      total_ns=time.perf_counter_ns() - start, routes=results,
                      gradient_max_abs_difference=difference, work=meter.snapshot())
        scale = max(1.0, float(np.max(abs(results["forward"]["gradient"]))),
                    float(np.max(abs(results["reverse"]["gradient"]))))
        record["passed"] = bool(difference / scale <= 1e-10 and record["work"]["ledger_matches"])
        save(OUT / "probes" / f"{repetition}.json", record)
    return record


def trial(method, repetition):
    start = time.perf_counter_ns()
    record = dict(method=method, repetition=repetition, status="started")
    with Monitor(PROTOCOL["optimizer"]["maximum_training_rollouts"]) as meter:
        try:
            setup = time.perf_counter_ns()
            task, initial = setup_task()
            record["setup_ns"] = time.perf_counter_ns() - setup
            tick = time.perf_counter_ns()
            fit = train(task, initial, method, meter, PROTOCOL)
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
            derivative = checked_gradient(task, fit["theta"], meter, "final_validation", full=False)
            record["derivative_validation_ns"] = time.perf_counter_ns() - tick
            record.update(final_loss=final.loss, final_theta=fit["theta"], derivative_check=derivative,
                          retained_state_drift=float(np.max(abs(before.states - after.states))),
                          fixed_intercepts_bitwise=bool(np.array_equal(initial[-1], fit["theta"][-1])))
            record["work"] = meter.snapshot()
            record["validation_passed"] = bool(
                derivative["passed"] and record["retained_state_drift"] == 0
                and record["fixed_intercepts_bitwise"] and record["work"]["ledger_matches"]
                and record["work"]["root_accounting"]["total_step_root_count_complete"])
            record["quality_met"] = bool(final.loss <= PROTOCOL["quality_gate"]["sum_squared_loss_at_most"]
                                          and record["validation_passed"])
            record["status"] = "quality_met" if record["quality_met"] else "budget_or_quality_failure"
            record["compute_ns"] = time.perf_counter_ns() - start
            record["setup_training_and_required_replays_ns"] = (
                record["setup_ns"] + record["training_ns"] + record["final_and_retention_ns"])
        except Exception as error:
            record.update(status="execution_failed", quality_met=False, validation_passed=False,
                          error=f"{type(error).__name__}: {error}", work=meter.snapshot(),
                          compute_ns=time.perf_counter_ns() - start)
        record["all_forward_events"] = meter.events
        save(OUT / "trials" / f"{repetition}_{method}.json", record)
    print(json.dumps({k: record.get(k) for k in (
        "method", "repetition", "status", "final_loss", "training_ns", "compute_ns")}), flush=True)
    return record


def main():
    if OUT.exists():
        raise FileExistsError("results already exist; preserve receipts before a new run")
    OUT.mkdir()
    verify_sources()
    with Monitor(PROTOCOL["optimizer"]["maximum_training_rollouts"]) as meter:
        start = time.perf_counter_ns()
        task, initial = setup_task()
        initial_check = checked_gradient(task, initial, meter, "initial_full_validation", full=True)
        initial_record = dict(check=initial_check, work=meter.snapshot(),
                              elapsed_ns=time.perf_counter_ns() - start,
                              all_forward_events=meter.events)
        save(OUT / "initial_derivative_validation.json", initial_record)
        if not initial_check["passed"] or not initial_record["work"]["ledger_matches"]:
            raise AssertionError("registered initial derivative validation failed")
    probes, trials = [], []
    methods = PROTOCOL["methods"]
    for repetition in range(PROTOCOL["repetitions"]["training_repetitions_per_method"]):
        verify_sources()
        probes.append(gradient_probe(repetition))
        order = methods[repetition % len(methods):] + methods[:repetition % len(methods)]
        for method in order:
            trials.append(trial(method, repetition))
    verify_sources()
    summaries = {}
    for method in methods:
        rows = [row for row in trials if row["method"] == method]
        successes = [row for row in rows if row["quality_met"]]
        summaries[method] = dict(
            repetitions=len(rows), successful_quality_runs=len(successes),
            validation_failures=sum(not row["validation_passed"] for row in rows),
            final_losses=[row.get("final_loss") for row in rows],
            accepted_updates=[row.get("fit", {}).get("accepted_updates") for row in rows],
            stopping_reasons=[row.get("fit", {}).get("stopping_reason") for row in rows],
            median_training_ns=median_or_none(row["training_ns"] for row in rows if "training_ns" in row),
            median_setup_training_and_required_replays_ns=median_or_none(
                row["setup_training_and_required_replays_ns"] for row in rows
                if "setup_training_and_required_replays_ns" in row),
            training_rollouts=[row.get("training_work", {}).get("training_rollouts") for row in rows],
            training_root_evaluations=[row.get("training_work", {}).get("totals", {}).get(
                "successful_step_root_evaluations") for row in rows])
    result = dict(
        schema="hepta.hcsn.gradient-cost-comparison.v1", protocol=PROTOCOL,
        protocol_sha256=hashlib.sha256((HERE / "PROTOCOL.json").read_bytes()).hexdigest(),
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob("*.py")},
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                         machine=platform.machine(), threads=1),
        initial_derivative_check=initial_check, summaries=summaries,
        paired_gradient_probe_medians_ns={route: statistics.median(
            row["routes"][route]["elapsed_ns"] for row in probes) for route in ("forward", "reverse")},
        protocol_valid=bool(all(row["validation_passed"] for row in trials) and all(row["passed"] for row in probes)),
        all_methods_met_quality=bool(all(row["quality_met"] for row in trials)),
        script_elapsed_ns_before_final_serialization=time.perf_counter_ns() - PROCESS_START,
        trial_receipts=[f"trials/{row['repetition']}_{row['method']}.json" for row in trials],
        scope="Synthetic 64-step HCSN, six stored/four free parameters. GN versus L-BFGS also changes optimizer; paired L-BFGS and initial probes compare differentiation routes.")
    save(OUT / "summary.json", result)
    print(json.dumps({"protocol_valid": result["protocol_valid"], "summaries": summaries}, indent=2), flush=True)
    if not result["protocol_valid"]:
        raise AssertionError("invalid comparison; retain all failure receipts")


if __name__ == "__main__":
    main()
