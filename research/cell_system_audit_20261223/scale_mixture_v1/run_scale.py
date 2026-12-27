"""Paired new development streams for nominal and declared scale mixtures."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from scale_filter import HERE, ScaleMixtureObserver, state_array_bytes, state_peak
from estimate import T_SHA256, Q
from observer import MatchedObserver, hypotheses_from_parameters
from prepare import identity, source_identities as original_sources
from belief_kernel import COST_Q24, risk_scores
from v2.data import FAMILIES, world_data

POLICIES = ("MAP", "HOLD-margin-0.100", "myopic-own-state-risk")
MODELS = (("uniform", "nominal"), ("gaussian", "nominal"),
          ("uniform", "scale-mixture"), ("gaussian", "scale-mixture"))
SEEDS = (2026122305, 2026122306)


def source_identities():
    result = original_sources()
    for path in [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.json"]:
        result[str(path.relative_to(HERE.parents[1]))] = identity(path)
    return result


def rollout(observer, observations, payloads, destination, profile, deadline):
    start, cpu = time.perf_counter(), time.process_time()
    state = observer.initial_state()
    values, flags = np.zeros((3, 2), dtype=np.int64), np.zeros((3, 2), dtype=bool)
    profile.update(observer_updates=0, completed_policy_steps=0, observer_cpu_seconds=0.,
                   maximum_invariant_violation=state_peak(observer, state), state_array_bytes=state_array_bytes(observer, state),
                   three_policy_state_array_bytes=values.nbytes+flags.nbytes,
                   component_filters=len(observer.observers) if isinstance(observer, ScaleMixtureObserver) else 1)
    try:
        for t, (words, payload) in enumerate(zip(observations, payloads)):
            if time.perf_counter() > deadline:
                raise TimeoutError("fixed science wall budget exhausted")
            before, code = time.process_time(), int(payload)
            try:
                state, output = observer.step(state, words, code)
            finally:
                profile["observer_cpu_seconds"] += time.process_time()-before
            profile["observer_updates"] = t+1
            profile["maximum_invariant_violation"] = max(profile["maximum_invariant_violation"], state_peak(observer, state))
            if profile["maximum_invariant_violation"] >= 3e-12:
                raise ArithmeticError("persistent moment invariant")
            probability, moment = output["event_probability"], output["moments"]
            ordered, best = np.sort(probability), int(probability.argmax())
            actions = (best, 0 if ordered[-1]-ordered[-2] <= .100 else best,
                       int(risk_scores(moment[None, :, :], values[2:3], flags[2:3], np.asarray([code]))[0].argmin()))
            for policy, action in enumerate(actions):
                calls = 2 if action == 0 else 4
                if action == 1:
                    if not flags[policy, 0]:
                        values[policy, 0], calls = code, 5
                    values[policy, 1], flags[policy, :] = code, True
                elif action == 2:
                    values[policy, :], flags[policy, :] = 0, False
                destination["actions"][t, policy] = action
                destination["calls"][t, policy] = calls
            destination["values"][t], destination["flags"][t] = values, flags
            destination["outlier"][t] = output["outlier_responsibility"]
            destination["log_evidence"][t] = output["log_evidence"]
            destination["scale_probability"][t] = output.get("scale_probability", np.asarray([1., 0., 0.]))
            destination["completed"][t] = True
            profile["completed_policy_steps"] = t+1
    finally:
        profile.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-start)


def score(trace, stream):
    values, valid, numeric, flag_error = [0, 0], [False, False], [0]*12, [0]*12
    for t in range(512):
        event, code = int(trace["event"][stream, t]), int(trace["payload_code"][stream, t])
        if event == 1:
            if not valid[0]:
                values[0] = code
            values[1], valid[:] = code, [True, True]
        elif event == 2:
            values[:], valid[:] = [0, 0], [False, False]
        for arm in range(12):
            for slot in range(2):
                numeric[arm] += (int(trace["values"][stream, t, arm, slot])-values[slot])**2
                flag_error[arm] += int(bool(trace["flags"][stream, t, arm, slot]) != valid[slot])
    rows = []
    for arm in range(12):
        calls = int(trace["calls"][stream, :, arm].sum())
        memory = F(numeric[arm], 2048**2*512*10) + F(flag_error[arm], 512*10)
        rows.append({"core": MODELS[arm//3][0], "model": MODELS[arm//3][1], "policy": POLICIES[arm%3], "memory_error": float(memory),
                     "objective": float(memory+F(COST_Q24*calls, Q*5*512)),
                     "projected_mem_calls_total": calls, "projected_mem_calls_per_step": calls/512,
                     "event_error_rate_secondary": float(np.mean(trace["actions"][stream, :, arm] != trace["event"][stream]))})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fitted", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start, cpu, trace = time.perf_counter(), time.process_time(), {}
    report = {"status": "RUNNING", "schema": "hepta.scale-mixture.development.v1",
              "scientific_E_runs": 0, "new_training_runs": 0, "native_calls": 0,
              "reused_shared_fits": 1, "observer_profiles": [], "per_stream_policy": []}
    try:
        if sys.flags.optimize or COST_Q24 != 167772:
            raise ValueError("enabled invariant checks and fixed cost required")
        protocol = json.loads((HERE/"PROTOCOL.json").read_text())
        if (protocol["development_seeds"] != list(SEEDS) or protocol["families"] != list(FAMILIES)
                or protocol["bins"] != 16 or protocol["horizon"] != 512
                or protocol["scales"] != ["1", "2", "4"] or protocol["prior"] != ["1/3"]*3):
            raise ValueError("fixed development protocol")
        frozen = json.loads((args.fitted/"FIT.json").read_text())
        parameters = json.loads((args.fitted/"PARAMETERS.json").read_text())
        sources = source_identities()
        if (frozen["status"] != "PASS" or frozen["sources"] != original_sources()
                or frozen["training"]["sha256"] != T_SHA256
                or identity(args.fitted/"PARAMETERS.json") != frozen["parameters"]
                or identity(args.fitted/"FIT.json")["sha256"] != protocol["frozen_fit_sha256"]
                or frozen["parameters"]["sha256"] != protocol["frozen_parameters_sha256"]):
            raise ValueError("fit/source identity mismatch")
        eta = F(parameters["eta_declared"])
        if eta != F(1, 1537) or parameters["examples"] != 1536 or parameters["quantum"] != Q:
            raise ValueError("original T parameter declaration")
        for name, path in (("FIT_AT_START.json", args.fitted/"FIT.json"),
                           ("PARAMETERS_AT_START.json", args.fitted/"PARAMETERS.json"),
                           ("PROTOCOL_AT_START.json", HERE/"PROTOCOL.json")):
            (args.output/name).write_bytes(path.read_bytes())
        report.update(sources=sources, parameter_identity=frozen["parameters"], numpy=np.__version__,
                      scipy=sys.modules["scipy"].__version__, training_record="FIT_AT_START.json",
                      interpretation=protocol["interpretation"], hypothesis_counts={"nominal": 4, "scale-mixture": 12}, bins=16,
                      Q=Q, COST_Q24=COST_Q24)
        base = hypotheses_from_parameters(parameters)
        observers = [MatchedObserver(base, 16, core, eta) if model == "nominal"
                     else ScaleMixtureObserver(base, 16, core, eta) for core, model in MODELS]
        streams = [(seed, family) for seed in SEEDS for family in FAMILIES]
        data = [world_data(seed, family, 1, 512) for seed, family in streams]
        trace = {key: np.stack([row[key][0] for row in data]) for key in ("observation_q24", "payload_code", "event")}
        shape = (12, 512, 12)
        trace.update(actions=np.full(shape, -1, dtype=np.int8), calls=np.full(shape, -1, dtype=np.int8),
                     values=np.zeros(shape+(2,), dtype=np.int64), flags=np.zeros(shape+(2,), dtype=bool),
                     completed=np.zeros(shape, dtype=bool), outlier=np.full((12, 512, 4), np.nan),
                     log_evidence=np.full((12, 512, 4), np.nan), scale_probability=np.full((12, 512, 4, 3), np.nan),
                     arms=np.asarray([c+"/"+m+"/"+p for c, m in MODELS for p in POLICIES]),
                     stream_seeds=np.asarray([s for s, _ in streams]), stream_families=np.asarray([f for _, f in streams]))
        (args.output/"RESULT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        for stream, (seed, family) in enumerate(streams):
            for index, observer in enumerate(observers):
                profile = {"stream": stream, "seed": seed, "family": family, "core": MODELS[index][0], "model": MODELS[index][1]}
                report["observer_profiles"].append(profile)
                slots = slice(3*index, 3*index+3)
                destination = {key: trace[key][stream, :, slots] for key in ("actions", "calls", "values", "flags", "completed")}
                destination.update({key: trace[key][stream, :, index]
                                    for key in ("outlier", "log_evidence", "scale_probability")})
                rollout(observer, trace["observation_q24"][stream], trace["payload_code"][stream],
                        destination, profile, start+protocol["science_wall_budget_seconds"])
            if not trace["completed"][stream].all():
                raise RuntimeError("labels may only be scored after both cores' actions are complete")
            for row in score(trace, stream):
                report["per_stream_policy"].append(dict(stream=stream, seed=seed, family=family, **row))
            print("Completed fixed scale-mixture D stream", stream+1, "/ 12", flush=True)
        if source_identities() != sources:
            raise RuntimeError("source changed during fixed run")
        report.update(status="PASS", completed_streams=12, arms=trace["arms"].tolist(), horizon=512,
                      scoring="memory_error + (167772/2^24)*projected_calls_per_step/5",
                      accounting="Core pairs share information and state dimensions, but CPU differs. Nominal has four hypotheses; scale mixture has twelve and three outer weights, adding memory and computation. State bytes exclude step counters, Python objects, workspace and trace.")
    except BaseException as error:
        report.update(status="FAIL", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        if trace:
            try:
                np.savez_compressed(args.output/"TRACE.npz", **trace)
                report["trace"] = identity(args.output/"TRACE.npz")
            except Exception as error:
                report.update(status="FAIL", trace_write_error=repr(error))
        report.update(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu,
                      python=sys.version)
        (args.output/"RESULT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    if report["status"] != "PASS":
        raise RuntimeError("artifact write failed")


if __name__ == "__main__":
    main()
