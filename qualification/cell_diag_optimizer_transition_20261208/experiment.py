"""Single frozen lifecycle campaign. Preserve every executed state; no search."""
import copy
import hashlib
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

SOURCE = Path(__file__).resolve().parent
MANIFEST = json.loads((SOURCE / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
for name, meta in MANIFEST["files"].items():
    raw = (SOURCE / name).read_bytes()
    assert len(raw) == meta["bytes"] and hashlib.sha256(raw).hexdigest() == meta["sha256"]
PLAN = json.loads((SOURCE / "PLAN.json").read_text())
assert PLAN["status"] == "FROZEN before first Model import/construction and campaign"
sys.path.insert(0, str(SOURCE / "vendor"))
import numpy as np
import diag_trace as trace
from optimizer_transition import MAX_STEP, Model, ResearchCandidateTransition, transition_identity
from support import (OriginalModel, SourceCalls, compare_state, dump_state, fixture,
                     output_model, raw_state, session, teacher)
from version_boundary import BoundaryMode, ParameterBoundaryTrace

RESULTS = SOURCE / "results"
RESULTS.mkdir(exist_ok=False)
CALLS = SourceCalls(RESULTS)
FITS, REFUSALS, CANDIDATES = [], [], []
with np.load(SOURCE / "fixtures/inputs.npz", allow_pickle=False) as stored:
    HISTORY, ACTION, ALLOWED, WEIGHTS = [stored[k].copy() for k in ("history", "action", "allowed", "weights")]
ATOL, RTOL = PLAN["state_tolerance"]["atol"], PLAN["state_tolerance"]["rtol"]


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def fit(model, directory, label, history, allowed, cap):
    CALLS.label = label
    dump_state(directory / (label + "-before.npz"), model)
    before = model.steps
    result = {"label": label, "before": before, "attempted": True, "completed": False,
              "operator": "original" if type(model) is OriginalModel else "candidate"}
    FITS.append(result)
    try:
        value = model.fit_step(history, ACTION, allowed, lr=PLAN["learning_rate"],
                               clip=cap, sample_weights=WEIGHTS)
        result.update(completed=True, loss_hex=float(value).hex())
        return value
    finally:
        result["after"] = model.steps
        dump_state(directory / (label + "-after.npz"), model)
        write(directory / (label + "-fit.json"), result)


def refuse(name, code, operation, models):
    before = [trace.canonical(raw_state(model)) for model in models]
    count = CALLS.attempts()
    row = {"id": name, "expected": code, "completed": False}
    REFUSALS.append(row)
    try:
        operation()
    except trace.Refusal as error:
        row.update(code=str(error), completed=True)
        assert str(error) == code
    else:
        raise AssertionError("Expected refusal: " + name)
    row["unchanged"] = before == [trace.canonical(raw_state(model)) for model in models]
    row["source_calls"] = CALLS.attempts() - count
    assert row["unchanged"] and row["source_calls"] == 0


def stage(updater, raw, directory):
    CALLS.label = "proposal:" + str(directory.relative_to(RESULTS))
    body = updater.stage(raw, directory)
    CANDIDATES.append(str(directory.relative_to(RESULTS)))
    return json.loads(body)


def gradients(raw, model):
    proposal = json.loads(raw)
    return {key: trace.unpacked(proposal["gradients"][key], value.shape)
            for key, value in model.params.items()}


def ordinary(directory):
    original, factored, parent = fixture(OriginalModel, SOURCE), fixture(Model, SOURCE), fixture(Model, SOURCE)
    initial = raw_state(parent)
    stream, running, ticket, binding, target = teacher(parent, "ordinary", HISTORY, ACTION, ALLOWED, WEIGHTS)
    raw = stream.teach(ticket, target)
    (directory / "proposal.json").write_bytes(raw)
    (directory / "origin.snapshot").write_bytes(running)
    cap = PLAN["ordinary_gradient_cap"]
    old_loss = fit(original, directory, "original-signal", HISTORY, ALLOWED, cap)
    new_loss = fit(factored, directory, "factored-signal", HISTORY, ALLOWED, cap)
    assert old_loss.hex() == new_loss.hex()
    compare_state(original, factored, ATOL, RTOL, exact=True)
    updater = session(parent, raw, ticket, binding, HISTORY, PLAN["learning_rate"], cap)
    candidate = stage(updater, raw, directory / "candidate")
    child = output_model(parent, candidate)
    worst = compare_state(original, child, ATOL, RTOL)
    assert initial == raw_state(parent)
    norm = math.hypot(*(float(v) for g in gradients(raw, parent).values() for v in g.flat))
    assert norm > cap
    zero_before = [trace.canonical(raw_state(m)) for m in (original, factored)]
    zero_losses = [fit(m, directory, name, HISTORY, np.ones_like(ALLOWED), cap)
                   for m, name in ((original, "original-zero"), (factored, "factored-zero"))]
    assert zero_losses == [0.0, 0.0]
    assert zero_before == [trace.canonical(raw_state(m)) for m in (original, factored)]
    refuse("duplicate_proposal", "PROPOSAL_ALREADY_CONSUMED",
           lambda: updater.stage(raw, directory / "duplicate"), [parent])
    wrong_objective = dict(binding, evidence_id="wrong-recorded-target")
    refuse("wrong_target", "TARGET_IDENTITY",
           lambda: session(parent, raw, ticket, wrong_objective, HISTORY, PLAN["learning_rate"], cap).stage(raw, directory / "wrong-target"), [parent])
    refuse("wrong_ticket", "TICKET_DIGEST",
           lambda: session(parent, raw, "0" * 64, binding, HISTORY, PLAN["learning_rate"], cap).stage(raw, directory / "wrong-ticket"), [parent])
    bad_digest = session(parent, raw, ticket, binding, HISTORY, PLAN["learning_rate"], cap)
    bad_digest._proposal = "0" * 64
    refuse("wrong_proposal_commitment", "PROPOSAL_DIGEST",
           lambda: bad_digest.stage(raw, directory / "wrong-digest"), [parent])
    refuse("existing_candidate_path", "CANDIDATE_EXISTS",
           lambda: session(parent, raw, ticket, binding, HISTORY, PLAN["learning_rate"], cap).stage(raw, directory / "candidate"), [parent])
    refuse("boolean_learning_rate", "CONTROL_PROFILE",
           lambda: session(parent, raw, ticket, binding, HISTORY, True, cap), [parent])
    for name, value in (("boolean_steps", True), ("steps_outside_i64_profile", MAX_STEP + 1)):
        invalid = copy.deepcopy(parent); invalid.steps = value
        refuse(name, "STEP_PROFILE", lambda: transition_identity(invalid), [invalid])
    invalid = copy.deepcopy(parent); invalid.m["by"] = invalid.m["by"].astype(np.float32)
    refuse("moment_dtype", "ARRAY_LAYOUT", lambda: transition_identity(invalid), [invalid])
    invalid = copy.deepcopy(parent); invalid.v["by"][0] = -0.125
    refuse("negative_second_moment", "SECOND_MOMENT_PROFILE", lambda: transition_identity(invalid), [invalid])
    invalid_raw = json.loads(raw); invalid_raw["loss_hex"] = "nan"
    invalid_raw = trace.canonical(invalid_raw)
    refuse("nonfinite_proposal_loss", "LOSS_NONFINITE",
           lambda: session(parent, invalid_raw, ticket, binding, HISTORY, PLAN["learning_rate"], cap).stage(invalid_raw, directory / "bad-loss"), [parent])
    return {"fit_states_bitwise_equal": True, "trace_candidate_max_state_error": worst,
            "raw_gradient_norm": norm, "gradient_cap": cap, "zero_signal_preserved_all_state": True}


def delayed(directory):
    original_current, old = fixture(OriginalModel, SOURCE), fixture(Model, SOURCE)
    stream, running, old_ticket, binding, target = teacher(old, "delayed", HISTORY, ACTION, ALLOWED, WEIGHTS)
    (directory / "old-running.snapshot").write_bytes(running)
    pending_before = stream.snapshot(); before_calls = CALLS.attempts()
    assert stream.teach(old_ticket, None) is None
    assert pending_before == stream.snapshot() and CALLS.attempts() == before_calls
    (directory / "pending.snapshot").write_bytes(pending_before)
    fit(original_current, directory, "intervening-original", HISTORY[:, :1], ~ALLOWED, PLAN["gradient_cap"])
    current = fixture(Model, SOURCE)
    for group in ("params", "m", "v"):
        setattr(current, group, {k: v.copy() for k, v in getattr(original_current, group).items()})
    current.steps = original_current.steps
    dump_state(directory / "current.npz", current)
    raw_old = stream.teach(old_ticket, target)
    (directory / "old-proposal.json").write_bytes(raw_old)
    refuse("late_gradient_at_new_checkpoint", "GRADIENT_VERSION",
           lambda: session(current, raw_old, old_ticket, binding, HISTORY, PLAN["learning_rate"], PLAN["gradient_cap"]).stage(raw_old, directory / "late-refused"), [current, old])
    origin = trace.DiagonalDerivativeTrace.restore(old, trace.identity(old)[0], "delayed", ["delayed:row0"], running, trace.digest(running))
    boundary = ParameterBoundaryTrace.cutover(origin, current, trace.identity(current)[0],
        BoundaryMode.REPLAY, trace.digest(running), history=HISTORY,
        expected_history_digest=trace.digest(trace.canonical(trace.packed(HISTORY))))
    (directory / "rebased.snapshot").write_bytes(boundary.snapshot())
    new_ticket = boundary.freeze_terminal(binding, ACTION)
    wrapped = boundary.teach(new_ticket, target)
    (directory / "rebased-wrapper.json").write_bytes(wrapped)
    raw = bytes.fromhex(json.loads(wrapped)["raw_gradient_proposal_hex"])
    (directory / "rebased-proposal.json").write_bytes(raw)
    parent_state = raw_state(current)
    updater = session(current, raw, new_ticket, binding, HISTORY, PLAN["learning_rate"],
                      PLAN["gradient_cap"], mode="ReplayFromIndependentStart", parent_ticket=old_ticket)
    record = stage(updater, raw, directory / "candidate")
    correct = output_model(current, record)
    fit(original_current, directory, "current-target-original", HISTORY, ALLOWED, PLAN["gradient_cap"])
    worst = compare_state(original_current, correct, ATOL, RTOL)
    naive = copy.deepcopy(current)
    old_gradient = gradients(raw_old, naive)
    CALLS.label = "explicit-stale-comparator"
    Model._apply_gradients(naive, float.fromhex(json.loads(raw_old)["loss_hex"]), old_gradient,
                           PLAN["learning_rate"], PLAN["gradient_cap"])
    dump_state(directory / "explicit-stale-comparator.npz", naive)
    assert raw_state(naive) != raw_state(correct) and raw_state(current) == parent_state
    old_g, new_g = gradients(raw_old, current), gradients(raw, current)
    gradient_difference = max(float(np.max(np.abs(old_g[k] - new_g[k]))) for k in old_g)
    assert gradient_difference > 0
    losses = {}
    for name, model in (("rebased", correct), ("explicit_stale", naive)):
        losses[name] = Model._coarsened_loss_and_gradient(model.forward(HISTORY, ACTION), ALLOWED, WEIGHTS)[0]
    assert np.isfinite(list(losses.values())).all()
    changed = copy.deepcopy(current)
    expected = session(changed, raw, new_ticket, binding, HISTORY, PLAN["learning_rate"],
                       PLAN["gradient_cap"], mode="ReplayFromIndependentStart", parent_ticket=old_ticket)
    changed.m["by"][0] += 0.125
    refuse("moments_changed_after_intent", "OPTIMIZER_VERSION",
           lambda: expected.stage(raw, directory / "changed-parent"), [changed])
    return {"pending_without_source_calls": True, "same_target_evidence_id": binding["evidence_id"],
            "original_new_target_max_state_error": worst, "stale_gradient_max_difference": gradient_difference,
            "post_update_actual_target_losses": losses,
            "loss_order_gate": None, "scope": "Stale comparison is a distinct declared algorithm; no universal harm claim"}


def moments(directory):
    proto = fixture(Model, SOURCE)
    stream, running, ticket, binding, target = teacher(proto, "moment-identity", HISTORY, ACTION, ALLOWED, WEIGHTS)
    raw = stream.teach(ticket, target)
    (directory / "proposal.json").write_bytes(raw)
    (directory / "origin.snapshot").write_bytes(running)
    positive, negative = copy.deepcopy(proto), copy.deepcopy(proto)
    for model, momentum in ((positive, 0.25), (negative, -0.25)):
        model.m["by"][0], model.v["by"][0] = momentum, 0.125
    assert trace.identity(positive)[0] == trace.identity(negative)[0]
    positive_digest, _ = transition_identity(positive)
    negative_digest, _ = transition_identity(negative)
    assert positive_digest != negative_digest
    refuse("different_moments_same_derivative_identity", "OPTIMIZER_VERSION",
           lambda: session(negative, raw, ticket, binding, HISTORY, PLAN["learning_rate"], PLAN["gradient_cap"], expected_parent=positive_digest), [positive, negative])
    grads = gradients(raw, proto)
    norm = math.hypot(*(float(v) for g in grads.values() for v in g.flat))
    g = float(grads["by"][0])
    assert -1 < g < 0 and norm < PLAN["gradient_cap"]
    results = {}
    for name, model, momentum in (("positive", positive, 0.25), ("negative", negative, -0.25)):
        dump_state(directory / (name + "-before.npz"), model)
        record = stage(session(model, raw, ticket, binding, HISTORY, PLAN["learning_rate"], PLAN["gradient_cap"]), raw, directory / name)
        child = output_model(model, record)
        expected_m = 0.9 * momentum + 0.1 * g
        expected_v = 0.999 * 0.125 + 0.001 * g * g
        expected_p = float(model.params["by"][0]) - PLAN["learning_rate"] * (expected_m / (1 - 0.9**2)) / (math.sqrt(expected_v / (1 - 0.999**2)) + 1e-8)
        actual = [float(child.m["by"][0]), float(child.v["by"][0]), float(child.params["by"][0])]
        np.testing.assert_allclose(actual, [expected_m, expected_v, expected_p], atol=PLAN["scalar_tolerance"], rtol=PLAN["scalar_tolerance"])
        delta = float(child.params["by"][0] - model.params["by"][0])
        results[name] = {"actual_m_v_p": actual, "independent_m_v_p": [expected_m, expected_v, expected_p],
                         "parameter_delta": delta, "output_digest": record["output_digest"]}
    assert results["positive"]["parameter_delta"] < 0 < results["negative"]["parameter_delta"]
    return {"derivative_identity_equal": True, "optimizer_identity_equal": False,
            "source_gradient_by0": g, "unclipped_gradient_norm": norm, "updates": results}


def main():
    started = time.perf_counter()
    report = {"schema": "hepta.optimizer-transition.results.v1", "attempted_cases": 0,
              "completed_cases": 0, "passed_cases": 0, "cases": [],
              "plan_sha256": hashlib.sha256((SOURCE / "PLAN.json").read_bytes()).hexdigest(),
              "new_independent_tasks": 0}
    CALLS.start()
    try:
        for spec, function in zip(PLAN["cases"], (ordinary, delayed, moments), strict=True):
            directory = RESULTS / spec["id"]; directory.mkdir()
            row = {"id": spec["id"], "completed": False, "passed": False}
            report["attempted_cases"] += 1; report["cases"].append(row)
            try:
                row["result"] = function(directory)
                row.update(completed=True, passed=True)
                report["completed_cases"] += 1; report["passed_cases"] += 1
            except BaseException:
                row.update(completed=True, error=traceback.format_exc())
                report["completed_cases"] += 1
                break
            finally:
                write(directory / "case.json", row)
    finally:
        CALLS.stop()
    write(RESULTS / "fit-events.json", FITS)
    write(RESULTS / "refusal-events.json", REFUSALS)
    write(RESULTS / "source-gradient-events.json", CALLS.gradient_events)
    write(RESULTS / "source-exception-events.json", CALLS.exception_log)
    write(RESULTS / "optimizer-events.json", CALLS.optimizer_events)
    write(RESULTS / "candidate-roster.json", CANDIDATES)
    report["source_calls_main"] = CALLS.counts
    report["cold_attempted"] = False
    try:
        assert report["passed_cases"] == 3
        report["cold_attempted"] = True
        command = [sys.executable, str(SOURCE / "cold_readback.py"), str(RESULTS)]
        try:
            cold = subprocess.run(command, cwd=SOURCE, capture_output=True, timeout=PLAN["cold_timeout_s"])
        except subprocess.TimeoutExpired as error:
            (RESULTS / "cold.stdout").write_bytes(error.stdout or b"")
            (RESULTS / "cold.stderr").write_bytes(error.stderr or b"")
            report.update(cold_command=command, cold_timed_out=True)
            raise
        (RESULTS / "cold.stdout").write_bytes(cold.stdout); (RESULTS / "cold.stderr").write_bytes(cold.stderr)
        report["cold_command"], report["cold_returncode"] = command, cold.returncode
        assert cold.returncode == 0
        cold_report = json.loads((RESULTS / "cold-report.json").read_text())
        assert cold_report["passed"]
        counts = {}
        for key, value in CALLS.counts.items():
            counts[key] = {field: value[field] + cold_report["source_calls"][key][field] for field in value}
        report["source_calls_total"] = counts
        for key, expected in PLAN["budget"]["source_calls"].items():
            row = counts[key]
            assert row["attempted"] == row["returned"] == expected and row["exception_events"] == 0
            assert row["return_events"] == expected and row["returns_after_exception"] == 0
            assert row["nonnull_returned"] == (0 if key.endswith(".__init__") else expected)
        assert sorted(row["id"] for row in REFUSALS) == sorted(PLAN["refusal_cases"])
        assert all(row["completed"] and row["unchanged"] and row["source_calls"] == 0 for row in REFUSALS)
        assert len(FITS) == 6 and all(row["completed"] for row in FITS)
        assert sum(row["after"] - row["before"] for row in FITS) == 4
        assert len(CALLS.optimizer_events) == 7 and all(row["completed"] for row in CALLS.optimizer_events)
        steps = sum(row["after"] - row["before"] for row in FITS if row["operator"] == "original")
        steps += sum(row["after"] - row["before"] for row in CALLS.optimizer_events)
        report["physical_optimizer_steps"] = steps
        assert steps == PLAN["budget"]["physical_optimizer_steps"] == 9
        assert len(CANDIDATES) == 4
        report["all_checks_passed"] = True
    except BaseException:
        report.update(all_checks_passed=False, acceptance_error=traceback.format_exc())
    report["source_count_gate"] = report["all_checks_passed"]
    report["fit_attempts"], report["fit_completed"] = len(FITS), sum(row["completed"] for row in FITS)
    report.setdefault("physical_optimizer_steps", None)
    report["observed_step_counter_increments"] = {
        "original_inline": sum(row["after"] - row["before"] for row in FITS
                               if row["operator"] == "original" and "after" in row),
        "shared_tail": sum(row["after"] - row["before"] for row in CALLS.optimizer_events if "after" in row),
        "shared_tail_returns_observed": sum("after" in row for row in CALLS.optimizer_events),
        "scope": "Partial counter changes remain evidence on failure; not automatically successful full updates"}
    report["wall_s"] = time.perf_counter() - started
    report["environment"] = {"python": sys.version, "numpy": np.__version__}
    report["cpu_usage"] = {name: {"user_s": usage.ru_utime, "system_s": usage.ru_stime,
                                   "maxrss_KiB": usage.ru_maxrss}
                           for name, usage in (("main", resource.getrusage(resource.RUSAGE_SELF)),
                                               ("cold_child", resource.getrusage(resource.RUSAGE_CHILDREN)))}
    write(RESULTS / "report.json", report)
    artifacts = {str(p.relative_to(RESULTS)): {"bytes": p.stat().st_size,
                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(RESULTS.rglob("*")) if p.is_file()}
    write(RESULTS / "ARTIFACT_MANIFEST.json", artifacts)
    print(json.dumps(report, indent=2))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

