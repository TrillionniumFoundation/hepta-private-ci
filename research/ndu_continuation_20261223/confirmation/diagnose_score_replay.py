"""Read-only full replay diagnostics; never changes the original audit outcome."""

import argparse
import json
import platform
from pathlib import Path

import numpy as np

from check_confirmation_data import MASTER_SEED, ROUTES, SEEDS, read_json, read_npz
from check_confirmation_paths import load_frozen_core


def diagnose(root, output):
    root, output = Path(root), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    data, actual = read_npz(root / "confirmation_inputs.npz"), read_npz(root / "actual_paths.npz")
    choices = read_json(root / "v2_selection/policies.json")
    core = load_frozen_core(root)
    errors = np.zeros_like(actual["trace_scores"])
    image_errors = np.zeros_like(actual["wall_seconds"])
    radius = np.zeros_like(actual["trace_scores_count"], dtype=np.float64)
    names = ("route", "token", "macs", "forced_stop", "trace_length", "trace_token",
             "trace_action", "trace_spent_before", "trace_controller_macs")
    mismatch = {name: 0 for name in names}
    calls = strict_fail = robust = 0
    worst = []
    for si, seed in enumerate(SEEDS):
        weights = core.load_weights(root / f"old_bundle/run/training/seed_{seed}/joint.npz")
        policy = choices[str(seed)]["policies"]["100"]
        margin = policy["margin"]
        for mode in range(2):
            for row, x in enumerate(data["x"]):
                key = (si, mode, row)
                rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, seed, row, mode]))
                record = core.rollout(weights, x, policy, rng,
                                      static_route=None if mode == 0 else choices[str(seed)]["static_route"])
                for name, expected in (("route", ROUTES[int(actual["route_code"][key])]),
                                       ("token", int(actual["token"][key])), ("macs", int(actual["macs"][key])),
                                       ("forced_stop", bool(actual["forced_stop"][key]))):
                    mismatch[name] += int(record[name] != expected)
                mismatch["trace_length"] += int(len(record["trace"]) != actual["trace_length"][key])
                image_errors[key] = np.max(np.abs(record["image"].astype(np.float64) - actual["image"][key]))
                for step, trace in enumerate(record["trace"]):
                    loc = key + (step,)
                    for name, value in (("trace_token", trace["token"]),
                                        ("trace_action", {"STOP": 0, "T": 1, "I": 2}[trace["action"]]),
                                        ("trace_spent_before", trace["spent_before"]),
                                        ("trace_controller_macs", trace["controller_macs"])):
                        mismatch[name] += int(actual[name][loc] != value)
                    if trace["scores"] is None:
                        continue
                    old = actual["trace_scores"][loc][:len(trace["scores"])]
                    new = np.asarray(trace["scores"])
                    error = float(np.max(np.abs(new - old)))
                    errors[loc][:len(old)] = new - old
                    head_gap = float((old.max() - old.min()) / 2) if len(old) == 2 else np.inf
                    distance = (margin - float(old.max()) if old.max() <= margin
                                else min(float(old.max() - margin), head_gap))
                    radius[loc] = distance
                    calls += 1
                    strict_fail += int(error > 2e-7)
                    robust += int(error < distance or error == 0)
                    worst.append(dict(seed=seed, mode=mode, row=row, step=step, error=error,
                                      old_scores=old.tolist(), new_scores=new.tolist(), margin=margin,
                                      decision_radius=distance, action=trace["action"]))
        print(json.dumps(dict(seed=seed, stage="replay_diagnostic_completed")), flush=True)
    environment = read_json(root / "environment.json")
    summary = dict(producer_numpy=environment["numpy"], checker_numpy=np.__version__,
                   producer_python=environment["python"], checker_python=platform.python_version(),
                   replayed_paths=int(actual["token"].size), mismatch_counts=mismatch,
                   maximum_image_error=float(image_errors.max()), maximum_score_error=float(np.abs(errors).max()),
                   score_calls=calls, original_score_tolerance=2e-7,
                   score_calls_over_original_tolerance=strict_fail,
                   score_calls_with_error_below_recorded_decision_radius=robust,
                   worst_scores=sorted(worst, key=lambda value: value["error"], reverse=True)[:20],
                   scope="Observed full-cohort numerical differences; no universal forward-error bound or change to the frozen experiment")
    np.savez_compressed(output / "score_replay_diagnostics.npz", score_errors=errors,
                        image_errors=image_errors, recorded_decision_radius=radius)
    (output / "score_replay_diagnostics.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "worst_scores"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    diagnose(arguments.payload, arguments.output)
