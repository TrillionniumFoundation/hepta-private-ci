"""One declared T/C/S run. This module has no evaluation-seed execution path."""
import time
from pathlib import Path
import numpy as np

from original.gate import fit_affine
from original.observations import training_data
from v2.artifacts import ROOT, environment, identity, log_work, read_json, write_json
from v2.data import combined_world
from v2.evaluate import evaluate_actions
from v2.joint_observer import fit_observer, new_state, observer_step
from v2.policies import margin_name, rollout


def run_development():
    protocol = read_json(ROOT / "v2/protocol.json")
    out = ROOT / "v2/development"
    out.mkdir(exist_ok=False)  # prevent quiet replacement or an unrecorded repeat
    ledger = out / "work_ledger.jsonl"
    start, cpu_start = time.perf_counter(), time.process_time()
    write_json(out / "protocol_at_start.json", protocol)
    write_json(out / "environment.json", environment())
    log_work(ledger, "TCS_START", E_runs=0)
    try:
        t_cpu = time.process_time()
        train = training_data(protocol["training_seed"])
        np.savez_compressed(out / "T_data.npz", **train)
        head = fit_affine(train["obs_q24"], train["label"])
        model = fit_observer(train["obs_q24"], train["label"], protocol["nuisance_grid_count"])
        write_json(out / "T_parameters.json", {"affine_head": head, "observer_model": model})
        log_work(ledger, "T_COMPLETE", examples=1536, affine_fits=1, observer_fits=1,
                 cpu_seconds=time.process_time() - t_cpu)
        print("T complete: 1536 shared labeled examples; two declared fits", flush=True)
        c_cpu = time.process_time()
        calibration = []
        for seed in protocol["calibration_seeds"]:
            data = combined_world(seed, protocol["families"], protocol["calibration_episodes_per_family"],
                                  protocol["calibration_horizon"])
            np.savez_compressed(out / f"C_seed_{seed}.npz", **data)
            calibration.append(data)
        counts = sum(np.bincount(data["event"].ravel(), minlength=3) for data in calibration)
        model["event_prior"] = (counts + .5) / (counts.sum() + 1.5)
        calibration_scores = []
        for temperature in protocol["temperature_candidates"]:
            model["temperature"] = temperature
            nll, total = 0., 0
            for data in calibration:
                batch, horizon = data["payload_code"].shape
                state = new_state(batch, protocol["nuisance_grid_count"])
                for t in range(horizon):
                    state, output = observer_step(state, data["observation_q24"][:, t], data["payload_code"][:, t], model)
                    assigned = output["probability"][np.arange(batch), data["event"][:, t]]
                    if np.any(assigned <= 0):
                        raise ArithmeticError("calibration likelihood underflow; no silent clipping")
                    nll -= float(np.log(assigned).sum())
                    total += batch
            calibration_scores.append({"temperature": temperature, "mean_causal_event_nll": nll / total,
                                       "events": total})
        best_temperature_index = int(np.argmin([row["mean_causal_event_nll"] for row in calibration_scores]))
        model["temperature"] = calibration_scores[best_temperature_index]["temperature"]
        write_json(out / "C_results.json", {"event_counts": counts, "event_prior": model["event_prior"],
                                            "candidates": calibration_scores, "selected_temperature": model["temperature"]})
        log_work(ledger, "C_COMPLETE", probability_calibration_candidates=len(calibration_scores),
                 examples=int(counts.sum()), cpu_seconds=time.process_time() - c_cpu)
        print(f"C complete: {counts.sum()} events; temperature={model['temperature']}", flush=True)
        s_cpu = time.process_time()
        rows, profiles = [], []
        margins = protocol["hold_margin_candidates"]
        seeds = range(protocol["selection_seed_start"], protocol["selection_seed_start"] + protocol["selection_seed_count"])
        for seed in seeds:
            data = combined_world(seed, protocol["families"], protocol["selection_episodes_per_family"],
                                  protocol["selection_horizon"])
            prediction = rollout(data["observation_q24"], data["payload_code"], head, model, margins)
            evaluation = evaluate_actions(prediction["actions"], data["payload_code"], data["event"],
                                          prediction["projected_mem_calls"])
            np.savez_compressed(out / f"S_seed_{seed}.npz", **data, actions=prediction["actions"],
                                metrics=evaluation["metrics"], initial_event=evaluation["initial_event"],
                                first_step_event_error=evaluation["first_step_event_error"],
                                projected_mem_calls=prediction["projected_mem_calls"])
            rows.append(evaluation["metrics"].reshape(len(protocol["families"]),
                        protocol["selection_episodes_per_family"], len(prediction["arms"]), -1).mean(axis=1))
            profiles.append(prediction["profile"])
            log_work(ledger, "S_SEED_COMPLETE", seed=seed, **prediction["profile"])
            print(f"S seed {seed} complete; CPU={prediction['profile']['cpu_seconds']:.3f}s", flush=True)
        matrix = np.stack(rows)
        means = matrix.mean(axis=(0, 1))
        arms = prediction["arms"]
        selected_margin = min(margins, key=lambda margin: means[arms.index(margin_name(margin)), 0])
        baseline_names = ["affine_q24", "affine_margin_q24", "fixed_centroid", "always_hold", "iid_map", "joint_map", margin_name(selected_margin)]
        comparator = min(baseline_names, key=lambda name: means[arms.index(name), 0])
        stateful = min(["joint_map", margin_name(selected_margin)], key=lambda name: means[arms.index(name), 0])
        selection = {"arms": arms, "metric_names": evaluation["metric_names"], "means": means,
                     "family_means": matrix.mean(axis=0), "families": protocol["families"],
                     "selected_margin": selected_margin, "primary_comparator": comparator,
                     "strong_stateful_comparator": stateful, "profiles": profiles,
                     "scientific_E_runs": 0, "inference_status": "S selection only; no confirmation"}
        write_json(out / "S_results.json", selection)
        np.save(out / "S_seed_family_metrics.npy", matrix)
        write_json(ROOT / "v2/FROZEN_MODEL.json", {"affine_head": head, "observer_model": model,
                    "selected_margin": selected_margin, "primary_comparator": comparator,
                    "strong_stateful_comparator": stateful, "training_seed": protocol["training_seed"]})
        log_work(ledger, "S_COMPLETE", seeds=len(rows), selected_margin=selected_margin,
                 primary_comparator=comparator, cpu_seconds=time.process_time() - s_cpu)
        log_work(ledger, "TCS_COMPLETE", wall_seconds=time.perf_counter() - start,
                 cpu_seconds=time.process_time() - cpu_start, E_runs=0)
        identities = {str(path.relative_to(ROOT)): identity(path) for path in out.iterdir() if path.is_file()}
        write_json(out / "DATA_IDENTITIES.json", identities)
        print(f"T/C/S complete; strongest S baseline={comparator}; E remains 0", flush=True)
    except BaseException as error:
        log_work(ledger, "TCS_FAILED", error=repr(error), cpu_seconds=time.process_time() - cpu_start,
                 wall_seconds=time.perf_counter() - start, E_runs=0)
        raise


if __name__ == "__main__":
    run_development()
