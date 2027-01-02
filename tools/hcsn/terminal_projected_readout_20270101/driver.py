"""Actual owner/phase replay; labels and row IDs exist only in this evaluator."""
from dataclasses import replace
from fractions import Fraction
import json
import time
import traceback

import numpy as np

from projection import RADIUS, REASON
from consumer import PAIRS, write_json


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def counters(model):
    return dict(step_attempts=model.step_attempts, step_returns=model.step_returns,
                readout_attempts=model.readout_attempts, parent_seconds=model.parent_seconds,
                readout_seconds=model.readout_seconds)


def accuracy(parent, candidate, truth):
    before, after = np.where(parent > 0, 1, -1) == truth, np.where(candidate > 0, 1, -1) == truth
    return dict(parent_correct=int(before.sum()), candidate_correct=int(after.sum()), total=len(truth),
                retained_correct=int(np.sum(before & after)), still_wrong=int(np.sum(~before & ~after)),
                repaired_indices=np.flatnonzero(~before & after).tolist(),
                regression_indices=np.flatnonzero(before & ~after).tolist(),
                net_correct_change=int(after.sum() - before.sum()),
                mirror_seed_pair_count=len(truth) // 2,
                mirror_pair_delta_correct=(after.reshape(-1, 2).sum(axis=1)
                                           - before.reshape(-1, 2).sum(axis=1)).tolist())


def run_panel(model, directory, panel_name, inputs, truth, data=None, finite=None):
    directory.mkdir(exist_ok=False)
    started, cpu_started, before = time.perf_counter(), time.process_time(), counters(model)
    n, recorded, passed, error = len(inputs) * 65, 0, False, None
    state = prequery = None
    saved = dict(features=np.empty((n, 11)), outputs=np.empty((n, 28)), parent_outputs=np.empty((n, 28)),
                 boundary=np.empty((n, 1, 4)), ready=np.empty((n, 1, 4)), memory=np.empty((n, 4, 1)),
                 cursor=np.empty(n, dtype=np.int64), physical_time=np.empty(n),
                 query=np.zeros(n, dtype=np.bool_), proposal=np.zeros(n, dtype="<f4"),
                 reason=np.zeros(n, dtype=np.uint8))
    report = {}
    try:
        require(inputs.shape == (len(inputs), 65, 32), "fixed explicit 64-observation/one-query shape")
        if data is not None:
            p, retained = data["LP_INPUT_ARRAYS"], data["RETENTION_INPUTS"]
            ids = retained["retention_row_ids"]
            reference_h, reference_y = np.empty((49985, 11)), np.empty((49985, 2))
            reference_h[ids], reference_h[64] = retained["retention_h"], p["all_terminal_features"][0]
            reference_y[ids] = retained["actual_retention_teacher"]
        inactive = [i for i in range(28) if i not in (8, 9, 12, 13, 20, 21)]
        for episode, trajectory in enumerate(inputs):
            state = model.initial()
            events = [("observation", row) for row in trajectory[:64]]
            events.append(("terminal_query", trajectory[64]))
            for event, (phase, input_row) in enumerate(events):
                if phase == "terminal_query":
                    prequery = state
                y, state, h, old, receipt = model.step(
                    input_row, state, elapsed=1., phase=phase, clock_owner=model.contract.owner)
                values = dict(features=h, outputs=y, parent_outputs=old, boundary=state.core.boundary,
                              ready=state.core.ready, memory=state.core.memory, cursor=state.core.cursor,
                              physical_time=state.core.physical_time, query=phase == "terminal_query",
                              proposal=receipt["proposal"], reason=REASON[receipt["reason"]])
                for key, value in values.items():
                    saved[key][recorded] = value
                recorded += 1
                row_id = episode * 65 + event  # Reference lookup only; never passed to the policy.
                if data is not None:
                    require(h.tobytes() == reference_h[row_id].tobytes(), "old feature drift: " + str(row_id))
                    if row_id != 64:
                        require(old[8:10].tobytes() == reference_y[row_id].tobytes(),
                                "old parent teacher drift: " + str(row_id))
                    else:
                        require(old[9] - old[8] == p["all_terminal_native_margin"][0], "target native drift")
                if phase == "observation":
                    require(y.tobytes() == old.tobytes(), "observation output changed")
                else:
                    if finite is not None:
                        require(y[9] - y[8] == finite["projected"][episode], "live/frozen projection drift")
                    delta = Fraction(float(y[9] - y[8])) - Fraction(float(old[9] - old[8]))
                    require(abs(delta) <= Fraction(RADIUS), "exact residual radius exceeded")
                require(y[inactive].tobytes() == old[inactive].tobytes()
                        and all(np.array_equal(y[a:b+1], y[8:10]) for a, b in PAIRS),
                        "head/inactive-channel contract")
                require(state.core.cursor == event + 1 and state.core.physical_time == event + 1.,
                        "original owner clock drift")
            require(state.completed, "owner terminal phase missing")
            if episode % 128 == 0:
                print(json.dumps(dict(panel=panel_name, completed_receipts=recorded)), flush=True)
        after = counters(model)
        require(recorded == n and after["step_attempts"] - before["step_attempts"] == n
                and after["step_returns"] - before["step_returns"] == n
                and after["readout_attempts"] - before["readout_attempts"] == len(inputs), "call accounting")
        old_m = saved["parent_outputs"][:, 9] - saved["parent_outputs"][:, 8]
        new_m = saved["outputs"][:, 9] - saved["outputs"][:, 8]
        difference = new_m - old_m
        terminal = np.flatnonzero(saved["query"])
        exact_radius = max(abs(Fraction(float(new_m[i])) - Fraction(float(old_m[i]))) for i in terminal)
        if data is not None:
            groups = dict(cold=np.arange(49920, 49985), other767=np.arange(65, 49920),
                          target_nonterminal=np.arange(64))
            report["old768_accuracy"] = accuracy(old_m[terminal[:768]], new_m[terminal[:768]], truth[:768])
            report["cold_sign"] = bool(new_m[-1] > 0)
        else:
            groups = dict(all=np.arange(n), static=np.arange(64 * 65),
                          markov=np.arange(64 * 65, 128 * 65), forced_switch=np.arange(128 * 65, n))
            report["new192_accuracy"] = accuracy(old_m[terminal], new_m[terminal], truth)
            report["families"] = {name: accuracy(old_m[terminal[a:a+64]], new_m[terminal[a:a+64]], truth[a:a+64])
                                  for name, a in (("static", 0), ("markov", 64), ("forced_switch", 128))}
        report["event_margin_rmse"] = {name: float(np.sqrt(np.mean(difference[index]**2)))
                                        for name, index in groups.items()}
        report["nonquery_outputs_bitwise_unchanged"] = True
        report["max_exact_terminal_residual"] = dict(numerator=str(exact_radius.numerator),
                                                     denominator=str(exact_radius.denominator))
        passed = True
    except BaseException as exc:
        error = dict(type=type(exc).__name__, detail=str(exc), traceback=traceback.format_exc())
    finally:
        after = counters(model)
        loop_seconds, loop_cpu = time.perf_counter() - started, time.process_time() - cpu_started
        np.savez_compressed(directory / "ACTUAL_ARRAYS.npz", **{k: v[:recorded] for k, v in saved.items()})
        report.update(panel=panel_name, passed=passed, error=error, saved_receipts=recorded,
                      calls={k: after[k] - before[k] for k in ("step_attempts", "step_returns", "readout_attempts")},
                      instrumented_seconds={k: after[k] - before[k] for k in ("parent_seconds", "readout_seconds")},
                      loop_wall_seconds=loop_seconds, loop_cpu_seconds=loop_cpu,
                      seconds_including_arrays=time.perf_counter() - started,
                      whole_model_FP32=False, parent_reference="Same original producer call, not a second model run",
                      historical_state_array_comparison=False)
        write_json(directory / "PANEL_RESULT.json", report)
    return report, state, prequery


def owner_refusals(model, last_state, prequery):
    initial, old_counts, results = model.initial(), counters(model), []
    tests = [
        ("wrong_owner", initial, 1., "observation", "foreign-owner"),
        ("foreign_state", replace(initial, owner_identity="foreign-state"), 1., "observation", model.contract.owner),
        ("malformed_completed", replace(initial, completed=None), 1., "observation", model.contract.owner),
        ("unknown_phase", initial, 1., "implicit-zero-input", model.contract.owner),
        ("early_query", initial, 1., "terminal_query", model.contract.owner),
        ("late_observation", prequery, 1., "observation", model.contract.owner),
        ("wrong_query_time", prequery, .5, "terminal_query", model.contract.owner),
        ("repeated_query", last_state, 1., "terminal_query", model.contract.owner),
        ("negative_elapsed", initial, -1., "observation", model.contract.owner),
        ("nonfinite_elapsed", initial, float("nan"), "observation", model.contract.owner),
    ]
    for name, state, elapsed, phase, owner in tests:
        rejected = False
        try:
            model.step(np.zeros(32), state, elapsed=elapsed, phase=phase, clock_owner=owner)
        except ValueError:
            rejected = True
        results.append(dict(name=name, rejected=rejected))
    require(counters(model) == old_counts, "owner refusal invoked the producer/readout")
    return results
