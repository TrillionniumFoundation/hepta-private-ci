"""Frozen no-fit task qualification for the authored phase-belief specialization."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

from .independent_oracle import Baselines, Oracle, paired_comparison, score
from .model import Model

GROUPS = {
    "frequent": ([.03, .07, .15, .30, .60], [.05, .20, .50], 2027010101),
    "irregular": ([.03, .15, .40, .90, 1.70, 3.00], [.05, .40, .80], 2027010102),
    "longer_horizon": ([.05, .10, .20, .40, .80], [.30, .70, 1.20], 2027010103),
}
ACCURACIES = {"coarse": .62, "medium": .78, "precise": .93}
RATE, EVENTS, MISSING, TOLERANCE = 1.0, 32, .25, 2e-11


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def simulate(rng, spacings, delays, rate, accuracies):
    """Independent Poisson clock; hidden phases never enter a model call."""
    phase, pending, observations = int(rng.integers(4)), 0., []
    sensors = tuple(sorted(accuracies))
    for _ in range(EVENTS):
        elapsed = float(rng.choice(spacings))
        phase = (phase + int(rng.poisson(rate * elapsed))) % 4
        pending += elapsed
        sensor = str(rng.choice(sensors))
        if rng.random() < MISSING:
            continue
        truth = 1 if phase < 2 else -1
        observation = truth if rng.random() < accuracies[sensor] else -truth
        observations.append((observation, sensor, pending))
        pending = 0.
    delay = float(rng.choice(delays))
    phase = (phase + int(rng.poisson(rate * delay))) % 4
    return observations, pending, delay, 1 if phase < 2 else -1


def state_error(state, reference):
    return float(np.max(np.abs(np.asarray(state.probabilities) - reference.probabilities)))


def run(output, episodes=2000, native=None, *, seed_offset=0):
    if type(seed_offset) is not int or not 0 <= seed_offset <= 10**9:
        raise ValueError("seed_offset must be an integer in [0,1000000000]")
    groups = {name: (spacings, delays, seed + seed_offset)
              for name, (spacings, delays, seed) in GROUPS.items()}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    parent = Model.authored(.5, ACCURACIES)
    model = parent.edit(rate=RATE)
    stored_rate = float(np.asarray(model.rate).reshape(-1)[0])
    accuracies = model.accuracy_by_sensor
    reversed_weights = Model(model.rate, model.sensors, model.emission[:, ::-1, :],
                             parent=model.identity)
    source = Path(__file__).parent
    manifest = {
        "schema": "hepta.hcsn.phase-belief-qualification.v1", "groups": groups,
        "seed_offset": seed_offset,
        "episodes_per_group": episodes, "events_per_episode": EVENTS,
        "missing_probability": MISSING, "stored_rate": stored_rate,
        "stored_sensor_accuracies": accuracies, "candidate_id": model.identity,
        "parent_id": parent.identity, "oracle_tolerance": TOLERANCE,
        "sources": {p.name: digest(p.read_bytes()) for p in sorted(source.iterdir())
                    if p.suffix in (".py", ".hepta", ".md")},
        "environment": {"python": sys.version, "numpy": np.__version__,
                        "scipy": scipy.__version__, "platform": platform.platform()},
        "native": native.receipt if native is not None else None,
        "parameter_construction": "explicit specification; no fitted parameters",
        "parent_is_seeded_defect_control": True,
        "method": {"backpropagation": False, "optimizer": False, "gpu": False},
    }
    (output / "PROTOCOL.json").write_bytes(encode(manifest))
    (output / "candidate.json").write_bytes(model.dumps())
    (output / "parent.json").write_bytes(parent.dumps())
    (output / "reversed_emission_control.json").write_bytes(reversed_weights.dumps())
    model = Model.loads((output / "candidate.json").read_bytes())
    oracle = Oracle(stored_rate, accuracies)
    oracle.transition = lru_cache(maxsize=8192)(oracle.transition)
    errors = dict(state=0., evidence=0., output=0., frozen_intervention=0., native=0.)
    aggregate, start = {}, time.perf_counter()
    with (output / "episodes.jsonl").open("wb") as records:
        for group, (spacings, delays, seed) in groups.items():
            rng = np.random.default_rng(seed)
            probabilities, labels = {}, []
            for episode in range(episodes):
                observations, pending, delay, label = simulate(
                    rng, spacings, delays, stored_rate, accuracies)
                state, frozen, reversed_state, parent_state = (
                    model.initial(), model.initial(), reversed_weights.initial(), parent.initial())
                native_state = model.initial()
                baselines = Baselines(stored_rate, accuracies)
                baselines.oracle = oracle
                reference = oracle.initial()
                for observation, sensor, elapsed in observations:
                    state, evidence = model.observe(state, observation, sensor, elapsed)
                    reference, ref_evidence = oracle.observe(reference, observation, sensor, elapsed)
                    errors["state"] = max(errors["state"], state_error(state, reference))
                    errors["evidence"] = max(errors["evidence"], abs(evidence - ref_evidence))
                    frozen, _ = model.observe(frozen, observation, sensor, 0.)
                    reversed_state, _ = reversed_weights.observe(
                        reversed_state, observation, sensor, elapsed)
                    parent_state, _ = parent.observe(parent_state, observation, sensor, elapsed)
                    baselines.observe(observation, sensor, elapsed)
                    if native is not None:
                        native_state, _ = model.observe(
                            native_state, observation, sensor, elapsed, kernel=native.advance)
                        errors["native"] = max(errors["native"], state_error(native_state, reference))
                candidate_probability = model.forecast(state, pending, delay).probability_plus
                results = baselines.forecast(pending, delay)
                results["authored_phase_cell"] = candidate_probability
                results["seeded_half_rate_parent"] = parent.forecast(
                    parent_state, pending, delay).probability_plus
                results["reversed_emission_weights"] = reversed_weights.forecast(
                    reversed_state, pending, delay).probability_plus
                frozen_p = model.forecast(frozen, 0., 0.).probability_plus
                errors["frozen_intervention"] = max(
                    errors["frozen_intervention"], abs(frozen_p - results["frozen_clock"]))
                errors["output"] = max(
                    errors["output"], abs(candidate_probability - results["exact_four_state_bayes"]))
                if native is not None:
                    native_p = model.forecast(native_state, pending, delay).probability_plus
                    errors["native"] = max(errors["native"], abs(native_p - candidate_probability))
                    results["hia_phase_cell"] = native_p
                for name, value in results.items():
                    probabilities.setdefault(name, []).append(value)
                labels.append(label)
                records.write(encode({"group": group, "episode": episode,
                                      "input_sha256": digest(encode(observations)),
                                      "observations": len(observations), "remaining_time": pending,
                                      "delay": delay, "target": label, "probabilities": results}) + b"\n")
            aggregate[group] = {
                "episodes": episodes, "metrics": {name: score(p, labels)
                                                    for name, p in probabilities.items()},
                "paired": {name: paired_comparison(probabilities["authored_phase_cell"], p, labels)
                           for name, p in probabilities.items() if name != "authored_phase_cell"},
            }
    result = {
        "schema": manifest["schema"], "candidate_id": model.identity,
        "protocol_sha256": digest((output / "PROTOCOL.json").read_bytes()),
        "records_sha256": digest((output / "episodes.jsonl").read_bytes()),
        "groups": aggregate, "numerical_max_errors": errors,
        "numerical_gate_passed": all(v <= TOLERANCE for v in errors.values()),
        "elapsed_seconds": time.perf_counter() - start,
        "independent_episodes": episodes * len(GROUPS),
        "specification_known": True, "open_world_tasks_tested": False,
        "production_adopted": False, "autonomous_rsi_demonstrated": False,
        "native_calls": native.calls if native is not None else 0,
        "edit": {"kind": "direct rate assignment from mean dwell 2 seconds",
                 "parent_rate": .5, "candidate_rate": stored_rate,
                 "parent_is_deliberately_misspecified_control": True},
    }
    (output / "RESULTS.json").write_bytes(encode(result))
    print(json.dumps({"output": str(output), "gate": result["numerical_gate_passed"],
                      "episodes": result["independent_episodes"], "errors": errors,
                      "seconds": result["elapsed_seconds"]}, indent=2))
    if not result["numerical_gate_passed"]:
        raise AssertionError("frozen numerical agreement threshold failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--episodes", type=int, default=2000)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.episodes <= 100000:
        parser.error("episodes must be in [1,100000]")
    if not 0 <= args.seed_offset <= 10**9:
        parser.error("seed-offset must be in [0,1000000000]")
    run(args.output, args.episodes, seed_offset=args.seed_offset)


if __name__ == "__main__":
    main()
