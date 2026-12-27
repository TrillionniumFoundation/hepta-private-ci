"""Sealed twelve-stream development run; projected MEM only, no training or E."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "cell_system_audit_20261222" / "state_risk_v1"


def identity(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def check_state(state, uniform, profile):
    log = state.log_weight
    density = state.mass[:, :, 0] if uniform else np.ones(log.shape)
    moment = state.mass[:, :, 1:].reshape(*density.shape, 2, 3) if uniform else state.moment
    if not np.isfinite(moment).all() or np.isnan(log).any() or np.isposinf(log).any():
        raise ArithmeticError("nonfinite observer state")
    v, m, s = (moment[..., k] for k in range(3))
    norm = float(np.max(np.abs(np.exp(log).sum(axis=-1) - 1)))
    if uniform:
        norm = max(norm, float(np.max(np.abs(density[np.isfinite(log)].sum(axis=1) - 1))))
    peak = max(0., norm, float(-density.min()), float(np.max(-v)),
               float(np.max(v - density[..., None])), float(np.max(-s)),
               float(np.max(s - v)), float(np.max(np.abs(m) - v)), float(np.max(m * m - v * s)))
    profile["maximum_invariant_violation"] = max(profile["maximum_invariant_violation"], peak)
    size = log.nbytes + (state.mass.nbytes if uniform else state.moment.nbytes)
    profile["state_array_bytes"] = max(profile.get("state_array_bytes", 0), size)
    if uniform:
        measured = invariants(state)  # Includes paired-presence and immutable-array checks.
        profile["maximum_invariant_violation"] = max(profile["maximum_invariant_violation"], measured)
    if peak >= 3e-12:
        raise ArithmeticError(f"observer invariant violation {peak}")


def rollout(observations, payloads, observer, model, destination, profile):
    """Observer updates receive only current words/payload; profile is reporting only."""
    wall, cpu = time.perf_counter(), time.process_time()
    uniform = observer is not None
    state = observer.initial_state() if uniform else new_state(1, len(model["nuisance_grid"]))
    values, flags = np.zeros((3, 2), dtype=np.int64), np.zeros((3, 2), dtype=bool)
    profile.update(observer_cpu_seconds=0., observer_updates=0, completed_policy_steps=0,
                   zero_evidence_rejects=0, maximum_invariant_violation=0.,
                   three_policy_state_array_bytes=values.nbytes + flags.nbytes)
    try:
        check_state(state, uniform, profile)
        for t, (words, payload) in enumerate(zip(observations, payloads)):
            code = int(payload)
            before = time.process_time()
            try:
                if uniform:
                    state, result = observer.step(state, words, code)
                    probability, moment = result["event_probability"], result["moments"]
                else:
                    state, result = observer_step(state, words[None, :], np.asarray([code]), model)
                    probability, moment = result["probability"][0], result["moment"][0]
            except ValueError as error:
                profile["zero_evidence_rejects"] += int(str(error) == "no representable evidence under declared approximation")
                raise
            finally:
                profile["observer_cpu_seconds"] += time.process_time() - before
            profile["observer_updates"] = t + 1
            check_state(state, uniform, profile)
            ordered = np.sort(probability)
            action = np.asarray([probability.argmax(), 0 if ordered[-1] - ordered[-2] <= .100 else probability.argmax(),
                                 risk_scores(moment[None, :, :], values[2:3], flags[2:3], np.asarray([code]))[0].argmin()])
            possible, valid, calls = action_views(values, flags, np.full(3, code, dtype=np.int64))
            rows = np.arange(3)
            values, flags = possible[rows, action], valid[rows, action]
            for key, value in (("actions", action), ("values", values), ("flags", flags), ("calls", calls[rows, action])):
                destination[key][t] = value
            destination["completed"][t] = True
            profile["completed_policy_steps"] = t + 1
    finally:
        profile.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)


def score(actions, values, flags, calls, payload, events):
    """Independent literal ideal first/latest state; called only after all actions."""
    previous_first = np.concatenate((np.zeros((1, actions.shape[1]), dtype=bool), flags[:-1, :, 0]), axis=0)
    expected_calls = 2 + 2 * (actions != 0) + ((actions == 1) & ~previous_first)
    if not np.array_equal(calls, expected_calls):
        raise ArithmeticError("projected call accounting differs from literal action costs")
    ideal, valid = [0, 0], [False, False]
    numeric, flag_error = np.zeros(actions.shape[1]), np.zeros(actions.shape[1])
    for t, (code, event) in enumerate(zip(payload, events)):
        if int(event) == 1:
            if not valid[0]:
                ideal[0] = int(code)
            ideal[1], valid[:] = int(code), [True, True]
        elif int(event) == 2:
            ideal[:], valid[:] = [0, 0], [False, False]
        elif int(event) != 0:
            raise ValueError("invalid evaluator event")
        numeric += np.sum((values[t].astype(float) / 2048 - np.asarray(ideal) / 2048) ** 2, axis=1)
        flag_error += np.sum((flags[t].astype(float) - np.asarray(valid, dtype=float)) ** 2, axis=1)
    memory = (numeric + flag_error) / (10 * len(payload))
    cost = (COST_Q24 / Q) * calls.mean(axis=0) / 5
    return [{"memory_error": float(memory[j]), "objective": float(memory[j] + cost[j]),
             "numeric_squared_error_per_step": float(numeric[j] / len(payload)),
             "flag_squared_error_per_step": float(flag_error[j] / len(payload)),
             "event_error_rate_secondary": float(np.mean(actions[:, j] != events)),
             "projected_mem_calls_total": int(calls[:, j].sum()),
             "projected_mem_calls_per_step": float(calls[:, j].mean())} for j in range(actions.shape[1])]


def main():
    global np, Q, COST_Q24, risk_scores, action_views, new_state, observer_step, invariants
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=False)
    wall, cpu, trace = time.perf_counter(), time.process_time(), {}
    report = {"schema": "hepta.bounded-uniform.development-result.v1", "status": "RUNNING",
              "scientific_E_runs": 0, "new_training_runs": 0, "native_calls": 0,
              "python": platform.python_version(), "platform": platform.platform(),
              "observer_profiles": [], "per_stream_policy": [],
              "trace_layout": "seed-major/family-order streams; arms are observer-major/policy-order. actions: 0 HOLD, 1 WRITE, 2 RESET; values/flags are post-action first/latest slots, integer values scaled by 2048. calls are per-step projected counts. Incomplete actions/calls=-1, completed=false.",
              "accounting": "Observer CPU is shared by three policies; rollout CPU/wall includes policy projection and invariant monitoring. State bytes count log weights plus all moment/mass arrays; exclude Python objects, shared constants, transient workspace and retained experiment traces. MEM calls are projected, never executed."}
    try:
        raw = (HERE / "PROTOCOL.json").read_bytes()
        (out / "PROTOCOL_AT_START.json").write_bytes(raw)
        protocol = json.loads(raw)
        expected = {"development_seeds": [2026122301, 2026122302], "horizon": 512,
                    "episodes_per_seed_family": 1, "development_bins": [2, 16, 64],
                    "candidate_policies": ["MAP", "HOLD-margin-0.100", "myopic-own-state-risk"],
                    "scientific_E_runs": 0, "native_calls": 0}
        if sys.flags.optimize or any(protocol.get(key) != value for key, value in expected.items()):
            raise ValueError("sealed protocol mismatch or disabled invariant assertions")
        paths = [HERE / name for name in ("development.py", "bounded_filter.py", "qualify.py", "PROTOCOL.json")]
        paths += [REFERENCE / name for name in ("belief_kernel.py", "original/observations.py", "v2/data.py",
                  "v2/joint_observer.py", "v2/FROZEN_MODEL.json", "uniform_mixture_v1/mixture_filter.py",
                  "uniform_filter_v1/quantized_filter.py")]
        report["sources"] = {str(path.relative_to(HERE.parents[1])): identity(path) for path in paths}
        report["source_reference"] = protocol["source_reference"]
        for key in ("information_caveat", "cost_caveat", "label_boundary"):
            report[key] = protocol[key]
        (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
        sys.path.insert(0, str(REFERENCE))
        import numpy as np
        import scipy
        from belief_kernel import Q, COST_Q24, risk_scores, action_views
        from v2.data import FAMILIES, world_data
        from v2.joint_observer import new_state, observer_step
        from uniform_mixture_v1.mixture_filter import declared_hypotheses
        from bounded_filter import BoundedUniformObserver
        from qualify import invariants
        report.update(numpy=np.__version__, scipy=scipy.__version__, Q=Q, COST_Q24=COST_Q24,
                      scoring="mean over steps of sum_slots((value/2048-ideal/2048)^2+(flag-ideal_flag)^2)/10 + (COST_Q24/Q)*projected_calls/5")
        if protocol["families"] != list(FAMILIES):
            raise ValueError("sealed family order")
        frozen = json.loads((REFERENCE / "v2/FROZEN_MODEL.json").read_text())
        if frozen["selected_margin"] != .100:
            raise ValueError("frozen selected margin changed")
        observers = [(f"uniform_bins_{b}", BoundedUniformObserver(declared_hypotheses(), b)) for b in protocol["development_bins"]]
        observers.append(("frozen_gaussian_joint", None))
        streams = [(seed, family) for seed in protocol["development_seeds"] for family in protocol["families"]]
        policies = protocol["candidate_policies"]
        arms = [f"{name}/{policy}" for name, _ in observers for policy in policies]
        data = [world_data(seed, family, 1, protocol["horizon"]) for seed, family in streams]
        trace = {key: np.stack([row[source][0] for row in data]) for key, source in
                 (("observation_q24", "observation_q24"), ("payload_code", "payload_code"), ("event", "event"))}
        shape = (len(streams), protocol["horizon"], len(arms))
        trace.update(actions=np.full(shape, -1, dtype=np.int8), values=np.zeros(shape + (2,), dtype=np.int64),
                     flags=np.zeros(shape + (2,), dtype=bool), calls=np.full(shape, -1, dtype=np.int8),
                     completed=np.zeros(shape, dtype=bool), arms=np.asarray(arms),
                     stream_seeds=np.asarray([s for s, _ in streams]), stream_families=np.asarray([f for _, f in streams]))
        for stream, (seed, family) in enumerate(streams):
            for observer_index, (name, observer) in enumerate(observers):
                profile = {"stream": stream, "seed": seed, "family": family, "observer": name}
                report["observer_profiles"].append(profile)
                slots = slice(3 * observer_index, 3 * observer_index + 3)
                destination = {key: trace[key][stream, :, slots] for key in ("actions", "values", "flags", "calls", "completed")}
                rollout(trace["observation_q24"][stream], trace["payload_code"][stream], observer,
                        frozen["observer_model"], destination, profile)
            if not trace["completed"][stream].all():
                raise RuntimeError("truth scoring before all stream actions are fixed")
            metrics = score(*(trace[key][stream] for key in ("actions", "values", "flags", "calls", "payload_code", "event")))
            for arm, metric in enumerate(metrics):
                report["per_stream_policy"].append(dict(stream=stream, seed=seed, family=family,
                    observer=observers[arm // 3][0], policy=policies[arm % 3], observer_profile_index=4 * stream + arm // 3, **metric))
            print(f"Completed stream {stream + 1}/{len(streams)}; no native MEM calls", flush=True)
        if report["sources"] != {str(path.relative_to(HERE.parents[1])): identity(path) for path in paths}:
            raise RuntimeError("source changed during run; retain this output")
        report.update(status="PASS", completed_streams=len(streams), arms=arms, stream_count=12, horizon=512)
    except BaseException as error:
        report.update(status="FAIL", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        if trace:
            try:
                np.savez_compressed(out / "TRACE.npz", **trace)
                report["trace"] = identity(out / "TRACE.npz")
            except Exception as error:
                report.update(status="FAIL", trace_write_error=repr(error))
        report.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        (out / "RESULT.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if report["status"] != "PASS":
        raise RuntimeError("artifact write failed; see RESULT.json")


if __name__ == "__main__":
    main()
