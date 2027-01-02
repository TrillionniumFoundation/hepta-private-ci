"""Frozen deterministic real-Model controls for the two-cell context gate.

No random generator, teacher artifact, task panel, or terminal target is read.
The independent reference propagates an unnormalized eight-state belief with
SciPy's matrix exponential, not the component transition implementation.
"""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.linalg import block_diag, expm


EXPECTED = {
    "model_source": "ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd",
    "parent": "e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b",
    "candidate": "de3f46c59f5470dfb73da3d2428a394981cf5e7011fcfdedcf1bdc5a0a27c45e",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, document):
    with path.open("x") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def freeze(args):
    sources = {name: {"path": str(getattr(args, name).resolve()),
                      "sha256": sha(getattr(args, name).read_bytes())} for name in EXPECTED}
    if any(sources[name]["sha256"] != expected for name, expected in EXPECTED.items()):
        raise ValueError("the declared existing source or cell artifact differs")
    sources["gate"] = {"path": str(Path(__file__).with_name("phase_context_gate.py")),
                       "sha256": sha(Path(__file__).with_name("phase_context_gate.py").read_bytes())}
    sources["runner"] = {"path": str(Path(__file__).resolve()), "sha256": sha(Path(__file__).read_bytes())}
    protocol = {"schema": "hepta.phase4.two-cell-gate.deterministic-controls.v1",
                "frozen_utc": datetime.now(timezone.utc).isoformat(), "sources": sources,
                "prior": [0.5, 0.5], "tolerance": 2e-11,
                "events": [
                    {"kind": "observe", "observation": 1, "sensor": "coarse", "elapsed": 0.0},
                    {"kind": "observe", "observation": -1, "sensor": "medium", "elapsed": 0.125},
                    {"kind": "advance", "elapsed": 0.375},
                    {"kind": "observe", "observation": 1, "sensor": "precise", "elapsed": 0.25},
                    {"kind": "observe_many", "observations": {"coarse": -1, "precise": 1}, "elapsed": 0.0}],
                "terminal_forecast": {"elapsed": 0.125, "delay": 0.5},
                "controls": ["independent eight-state filtering", "joint evidence product",
                             "same-event simultaneous sensors", "missing interval keeps cell odds",
                             "composite identity and cold checkpoint", "reordered-cell rejection",
                             "changed-prior rejection", "clock mismatch rejection",
                             "invalid evidence rejection", "underflowed context rejection",
                             "full-sequence regret and posterior terminal dominance",
                             "initial weight/evidence/phase consistency",
                             "nonzero-time zero-observation advance remains valid",
                             "nonzero-history cumulative evidence consistency"],
                "revision_note": "Checkpoint invariant hardening; the original fixed event sequence is unchanged.",
                "new_random_draws": 0, "new_task_episodes": 0, "task_labels_accessed": False,
                "teacher_artifact_accessed": False, "old_quality_decision": "NoUpdate unchanged",
                "claim": "Finite deterministic API correctness for a new composite predictor; no task-quality or all-history floating-point certificate"}
    put(args.protocol, protocol)
    print(json.dumps({"protocol_sha256": sha(args.protocol.read_bytes())}))


def run(args):
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    raws = {entry["path"]: Path(entry["path"]).read_bytes() for entry in protocol["sources"].values()}
    if any(sha(raws[entry["path"]]) != entry["sha256"] for entry in protocol["sources"].values()):
        raise ValueError("frozen input changed")
    args.output.mkdir(parents=True, exist_ok=False)
    put(args.output/"EXECUTION_FREEZE.json", {"protocol_sha256": sha(protocol_raw),
        "source_sha256": {path: sha(raw) for path, raw in raws.items()}})
    checks = []

    def check(name, passed):
        checks.append({"name": name, "passed": bool(passed)})
        if not passed:
            put(args.output/"FAILURE.json", {"checks": checks})
            raise AssertionError(name)

    def rejects(name, command):
        try:
            command()
        except (ValueError, ArithmeticError):
            check(name, True)
        else:
            check(name, False)

    entries = protocol["sources"]
    model = load("two_cell_control_actual_model", Path(entries["model_source"]["path"]))
    gate_module = load("two_cell_control_actual_gate", Path(entries["gate"]["path"]))
    cells = tuple(model.Model.loads(raws[entries[name]["path"]]) for name in ("parent", "candidate"))
    gate = gate_module.PhaseContextGate(model, cells, protocol["prior"])
    state = gate.initial()
    initial = gate.checkpoint(state)
    alpha = np.repeat(np.asarray(protocol["prior"])/4, 4)
    clocks = 0.0
    generators = []
    for cell in cells:
        generator = -float(cell.rate[0])*np.eye(4)
        for i in range(4):
            generator[i, (i+1)%4] = float(cell.rate[0])
        generators.append(generator)
    joint_generator = block_diag(*generators)
    maximum = {"joint_posterior": 0.0, "evidence": 0.0, "forecast": 0.0, "log_likelihood": 0.0}
    single_events, simultaneous_events, advances = 0, 0, 0
    old_weights = state.log_weights
    for index, event in enumerate(protocol["events"]):
        before_mass = float(alpha.sum())
        alpha = alpha @ expm(joint_generator*event["elapsed"])
        clocks += event["elapsed"]
        if event["kind"] == "advance":
            before = state.log_weights, state.log_evidence, state.cursor
            state = gate.advance(state, event["elapsed"])
            advances += 1
            check("missing_interval_keeps_context_and_cursor", before == (state.log_weights, state.log_evidence, state.cursor))
        else:
            observations = event.get("observations", {event.get("sensor"): event.get("observation")})
            likelihood = []
            for cell in cells:
                vector = np.ones(4)
                for sensor, value in observations.items():
                    vector *= cell.emission[cell.sensors.index(sensor), (value+1)//2].astype(np.float64)
                likelihood.extend(vector)
            alpha *= np.asarray(likelihood)
            if event["kind"] == "observe":
                state, evidence = gate.observe(state, event["observation"], event["sensor"], event["elapsed"])
                single_events += 1
            else:
                state, evidence = gate.observe_many(state, event["observations"], event["elapsed"])
                simultaneous_events += 1
            difference = abs(evidence-float(alpha.sum())/before_mass)
            maximum["evidence"] = max(maximum["evidence"], difference)
            check("conditional_evidence/"+str(index), difference <= protocol["tolerance"])
        reference = alpha/alpha.sum()
        difference = float(np.max(np.abs(np.asarray(gate.joint_posterior(state))-reference)))
        maximum["joint_posterior"] = max(maximum["joint_posterior"], difference)
        check("eight_state_posterior/"+str(index), difference <= protocol["tolerance"] and state.physical_time == clocks)
        reference_logs = [math.log(float(alpha[4*k:4*k+4].sum())/protocol["prior"][k]) for k in range(2)]
        differences = [abs(a-b) for a, b in zip(state.component_log_evidence, reference_logs)]
        differences.append(abs(state.log_evidence-math.log(float(alpha.sum()))))
        maximum["log_likelihood"] = max(maximum["log_likelihood"], *differences)
        check("component_and_mixture_history_likelihood/"+str(index), max(differences) <= protocol["tolerance"])
    check("ordinary_history_changes_context", state.log_weights != old_weights)
    forecast = protocol["terminal_forecast"]
    checkpoint = gate.checkpoint(state)
    prediction = gate.forecast(state, forecast["elapsed"], forecast["delay"])
    future = alpha @ expm(joint_generator*(forecast["elapsed"]+forecast["delay"]))
    reference = float(future[[0, 1, 4, 5]].sum()/future.sum())
    maximum["forecast"] = abs(prediction.probability_plus-reference)
    check("independent_mixture_forecast", maximum["forecast"] <= protocol["tolerance"]
          and prediction.physical_time == clocks+forecast["elapsed"]+forecast["delay"])
    check("forecast_does_not_change_state", gate.checkpoint(state) == checkpoint)
    check("checkpoint_roundtrip_exact", gate.checkpoint(gate.restore(checkpoint)) == checkpoint)
    check("initial_checkpoint_unchanged", gate.checkpoint(gate.restore(initial)) == initial)
    empty_advanced = gate.advance(gate.restore(initial), 0.5)
    advances += 1
    check("zero_observations_can_have_positive_time", empty_advanced.cursor == 0
          and empty_advanced.physical_time == 0.5 and empty_advanced.log_weights == gate.log_prior
          and gate.checkpoint(gate.restore(gate.checkpoint(empty_advanced))) == gate.checkpoint(empty_advanced))
    for control in ("initial_weights_9_to_1", "initial_coherent_fake_evidence", "initial_biased_phase"):
        document = json.loads(initial)
        if control != "initial_biased_phase":
            document["log_weights"] = [math.log(0.9), math.log(0.1)]
        if control == "initial_coherent_fake_evidence":
            document["component_log_evidence"] = [math.log(0.9), math.log(0.1)]
            document["log_evidence"] = math.log(0.5)
        if control == "initial_biased_phase":
            document["components"][0]["probabilities"] = [0.7, 0.1, 0.1, 0.1]
        encoded = json.dumps(document, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode("ascii")
        rejects(control+"_rejected", lambda raw=encoded: gate.restore(raw))
    rejects("nonzero_history_log_evidence_mismatch_rejected",
            lambda: gate.validate(replace(state, log_evidence=state.log_evidence-0.1)))
    alternate_order = gate_module.PhaseContextGate(model, cells[::-1], protocol["prior"])
    alternate_prior = gate_module.PhaseContextGate(model, cells, (0.25, 0.75))
    rejects("reordered_cells_reject_old_state", lambda: alternate_order.restore(checkpoint))
    rejects("changed_prior_rejects_old_state", lambda: alternate_prior.restore(checkpoint))
    moved = replace(state.components[1], physical_time=state.physical_time+1)
    rejects("mismatched_clocks_rejected", lambda: gate.validate(replace(state, components=(state.components[0], moved))))
    rejects("underflowed_context_rejected", lambda: gate.validate(replace(state, log_weights=(0.0, -800.0))))
    rejects("nonfinite_context_rejected", lambda: gate.validate(replace(state, log_weights=(0.0, float("nan")))))
    rejects("invalid_evidence_rejected", lambda: gate._finish_update(state, ((state.components[0], 0.0), (state.components[1], 0.5))))
    rejects("source_runtime_mismatch_rejected", lambda: gate_module.PhaseContextGate(model, cells, expected_model_runtime="0"*64))
    for k in range(2):
        for plus in (False, True):
            columns = [4*k, 4*k+1] if plus else [4*k+2, 4*k+3]
            total_columns = [0, 1, 4, 5] if plus else [2, 3, 6, 7]
            component_joint = float(future[columns].sum())/protocol["prior"][k]
            mixture_joint = float(future[total_columns].sum())
            sequence_excess = math.log(component_joint/mixture_joint)
            component_probability = prediction.component_probabilities[k]
            mixture_probability = prediction.probability_plus
            if not plus:
                component_probability, mixture_probability = 1-component_probability, 1-mixture_probability
            terminal_excess = math.log(component_probability/mixture_probability)
            history_excess = state.component_log_evidence[k]-state.log_evidence
            check(f"joint_sequence_regret/{k}/{plus}", sequence_excess <= -math.log(protocol["prior"][k])+1e-12)
            check(f"terminal_chain_identity/{k}/{plus}", abs(terminal_excess-(sequence_excess-history_excess)) <= 1e-12
                  and terminal_excess <= -state.log_weights[k]+1e-12)
    check("component_artifacts_and_sources_unchanged", all(Path(path).read_bytes() == raw for path, raw in raws.items())
          and all(cell.dumps() == raws[entries[name]["path"]] for cell, name in zip(cells, ("parent", "candidate"))))
    result = {"schema": protocol["schema"], "protocol_sha256": sha(protocol_raw),
              "checks": checks, "all_pass": all(x["passed"] for x in checks),
              "maximum_absolute_error": maximum, "gate_id": gate.gate_id,
              "composite_artifact": json.loads(gate.composite_artifact()),
              "final_context_probabilities": list(prediction.context_probabilities),
              "component_final_probabilities": list(prediction.component_probabilities),
              "final_mixture_probability": prediction.probability_plus,
              "actual_component_api_calls": {"loads": 2, "initial": 2,
                  "observe": 2*single_events, "observe_many_direct": 2*simultaneous_events,
                  "advance": 2*advances, "forecast_direct": 2,
                  "forecast_inside_advance": 2*advances},
              "numpy": np.__version__, "scipy": scipy.__version__,
              "new_random_draws": 0, "new_task_episodes": 0, "task_labels_accessed": False,
              "teacher_artifact_accessed": False, "new_model_weight_edits": 0,
              "task_quality_claimed": False, "old_quality_decision": "NoUpdate unchanged",
              "source_sha256": {path: sha(raw) for path, raw in raws.items()}}
    put(args.output/"GATE_CONTROL_RESULTS.json", result)
    print(json.dumps({"all_pass": result["all_pass"], "checks": len(checks),
                      "maximum_absolute_error": maximum, "gate_id": gate.gate_id}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "run"))
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--model-source", type=Path)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.stage == "freeze":
        if any(getattr(arguments, name) is None for name in EXPECTED):
            parser.error("freeze requires the fixed model source and both existing artifacts")
        freeze(arguments)
    else:
        if arguments.output is None:
            parser.error("run requires a new output directory")
        run(arguments)
