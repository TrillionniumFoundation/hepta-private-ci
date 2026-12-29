"""Fit on critic_fit; select on validation. Never read confirmation.

Target labels/images occur only in offline physical-return construction.
Inference uses frozen VisibleMomentCritic objects and observable State fields.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import joint_model as model
from moment_profile import MomentProfile
from visible_moment_critic import VisibleMomentCritic, frozen_continuation_targets
from visible_state import ActionCost, VisibleState

DEPTHS = (0, 16, 32, 64)
RIDGES = (.1, 1., 10.)
PROFILE = MomentProfile(4., -.0355, 1.)
CHECKPOINT_SCHEMA = "hepta.visible-moment-policy.v1"
DYNAMIC_WORK = np.asarray([4+d+j for j, d in enumerate(DEPTHS)], dtype=np.float64)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def action_costs(depth):
    stage = DEPTHS.index(depth)
    result = [ActionCost("Emit", 2, 0)]
    if stage < 3:
        result.append(ActionCost("Continue", DEPTHS[stage+1]-depth, 3))
    return tuple(result)


def states_from_export(data):
    """Reconstruct whitelist objects and check cached feature provenance."""
    n = len(data["encoded"])
    stages = []
    for j, depth in enumerate(DEPTHS):
        states = []
        for i in range(n):
            flat = data["state"][i, j]
            states.append(VisibleState(flat[:8], flat[8:328].reshape(8, 40),
                                       flat[328:392].reshape(8, 8), flat[392:],
                                       data["readout"][i, j, :4]*depth,
                                       data["encoded"][i], depth, 71-(1+depth+j)))
        features = np.stack([s.features(64, 71) for s in states])
        if not np.allclose(features, data["visible_features"][:, j], rtol=0, atol=2e-12):
            raise ValueError("stored features differ from physical-state reconstruction")
        stages.append(states)
    return stages


def load_export(path, expected_sha, arm, expected_rows):
    if sha(path) != expected_sha:
        raise ValueError("export identity differs from frozen training receipt")
    with np.load(path, allow_pickle=False) as archive:
        data = {name: archive[name].copy() for name in archive.files}
    exits = 1 if arm == "direct" else 4
    shapes = {"outputs": (expected_rows, exits, 42), "encoded": (expected_rows, 5),
              "readout": (expected_rows, exits, 8), "labels": (expected_rows,),
              "targets": (expected_rows, 64), "observed": (expected_rows, 64),
              "indices": (expected_rows,)}
    if arm != "direct":
        shapes.update(state=(expected_rows, 4, 400), visible_features=(expected_rows, 4, 415))
    for name, shape in shapes.items():
        if name not in data or data[name].shape != shape or not np.isfinite(data[name]).all():
            raise ValueError(f"invalid exported {name}")
    if (data["labels"].dtype.kind not in "iu" or np.any(data["labels"] < 0)
            or np.any(data["labels"] >= 10) or len(np.unique(data["indices"])) != expected_rows):
        raise ValueError("invalid target/index contract")
    if (np.any(data["targets"] < 0) or np.any(data["targets"] > 1)
            or not np.array_equal(data["observed"][:, model.VISIBLE], data["targets"][:, model.VISIBLE])
            or np.any(data["observed"][:, model.MISSING] != 0)):
        raise ValueError("input mask or target range differs from protocol")
    return data


def physical_law(data, work):
    return model.exact_output_law(data["outputs"], data["labels"], data["targets"],
                                  data["observed"], work, eta=4., quantize=True)


def route(critics, states):
    """No rewards/targets: route solely by visible-state predictions."""
    n = len(states[0])
    chosen_exit = np.full(n, -1, dtype=np.int64)
    alive = list(range(n))
    for stage, depth in enumerate(DEPTHS):
        next_alive = []
        for i in alive:
            decision = critics[depth].choose(states[stage][i], action_costs(depth), 1)
            if decision.action == "Emit":
                chosen_exit[i] = stage
                if decision.remaining_after != 71-DYNAMIC_WORK[stage]:
                    raise AssertionError("terminal work disagrees with decision ledger")
            else:
                if decision.remaining_after != states[stage+1][i].remaining_budget:
                    raise AssertionError("continuation ledger differs from next state")
                next_alive.append(i)
        alive = next_alive
    if alive or np.any(chosen_exit < 0):
        raise AssertionError("policy failed to terminate under hard budget")
    return chosen_exit


def critic_identity(critic):
    digest = hashlib.sha256()
    digest.update(critic.target_policy_id.encode())
    for value in (critic.center, critic.scale, critic.coefficients):
        digest.update(np.asarray(value, dtype="<f8").tobytes())
    return digest.hexdigest()


def fit_backward(states, net_moments, ridge, model_sha):
    """Child action is frozen BEFORE selecting label-dependent path targets."""
    scaled = np.asarray(net_moments) * np.exp(PROFILE.eta*PROFILE.reward_low)
    PROFILE.values(scaled)
    critics, diagnostics = {}, []
    child_selected_targets = None
    child_identity = "terminal-Emit"
    for stage in range(3, -1, -1):
        depth = DEPTHS[stage]
        stop = scaled[:, stage]
        if stage == 3:
            targets = stop[:, None]
        else:
            # The one child column already represents its frozen visible policy.
            targets = frozen_continuation_targets(
                stop, child_selected_targets[:, None], np.zeros(len(stop), dtype=np.int64))
        names = tuple(cost.name for cost in action_costs(depth))
        policy_id = f"model:{model_sha};depth:{depth};ridge:{ridge};child:{child_identity}"
        critic = VisibleMomentCritic.fit(states[stage], targets, PROFILE, 64, 71,
                                        names, policy_id, ridge=ridge)
        predicted, value = critic.predict(states[stage])
        choices = np.asarray([critic.choose(s, action_costs(depth), 1).action_index
                              for s in states[stage]], dtype=np.int64)
        # Neither min(targets) nor a ground-truth best future exit appears here.
        child_selected_targets = targets[np.arange(len(targets)), choices]
        child_identity = critic_identity(critic)
        critics[depth] = critic
        residual = predicted-targets
        value_residual = value-PROFILE.values(targets)
        diagnostics.append({"depth": depth, "actions": list(names),
                            "sample_target_moment_rmse": float(np.sqrt(np.mean(residual**2))),
                            "sample_target_moment_max_abs": float(np.max(np.abs(residual))),
                            "sample_target_ce_rmse": float(np.sqrt(np.mean(value_residual**2))),
                            "sample_target_ce_max_abs": float(np.max(np.abs(value_residual))),
                            "uniform_error_certified": False,
                            "chosen_counts": np.bincount(choices, minlength=len(names)).tolist(),
                            "critic_identity": child_identity,
                            "target_policy_id": policy_id})
    return critics, diagnostics


def save_policy(path, critics, ridge, model_sha):
    if path.exists():
        raise FileExistsError(path)
    arrays = {"schema": np.asarray(CHECKPOINT_SCHEMA), "depths": np.asarray(DEPTHS),
              "eta": np.asarray(4.), "reward_low": np.asarray(-.0355),
              "reward_high": np.asarray(1.), "ridge": np.asarray(ridge),
              "budget_cap": np.asarray(71), "maximum_steps": np.asarray(64),
              "model_checkpoint_sha256": np.asarray(model_sha)}
    for depth, critic in critics.items():
        arrays[f"center_d{depth}"] = critic.center
        arrays[f"scale_d{depth}"] = critic.scale
        arrays[f"coefficients_d{depth}"] = critic.coefficients
        arrays[f"target_policy_id_d{depth}"] = np.asarray(critic.target_policy_id)
        arrays[f"action_names_d{depth}"] = np.asarray(critic.action_names)
    np.savez_compressed(path, **arrays)
    return sha(path)


def candidate_law(law, exits, work):
    rows = np.arange(len(exits))
    return {"exits": exits.copy(), "work": np.asarray(work)[exits],
            "probabilities": law["probabilities"][rows, exits],
            "reward_atoms": law["reward_atoms"][rows, exits],
            "exp_moment": law["exp_moment"][rows, exits],
            "image_quality": law["image_quality"][rows, exits]}


def metrics(law, labels):
    p, rewards, moment = (law[k] for k in ("probabilities", "reward_atoms", "exp_moment"))
    if (not all(np.isfinite(value).all() for value in law.values())
            or np.any(moment <= 0) or np.any(law["work"] > 71)):
        raise ValueError("invalid physical candidate law")
    correct = p[np.arange(len(labels)), labels]
    return {"rows": len(labels), "root_ce_eta4": float(-np.log(moment.mean())/4),
            "mean_conditional_ce_eta4": float(np.mean(-np.log(moment)/4)),
            "mean_net_reward": float(np.mean(np.sum(p*rewards, axis=1))),
            "mean_correct_token_probability": float(correct.mean()),
            "greedy_token_accuracy_diagnostic": float(np.mean(np.argmax(p, axis=1) == labels)),
            "mean_image_mse": float(np.mean(1-law["image_quality"])),
            "mean_work": float(law["work"].mean()), "maximum_work": float(law["work"].max()),
            "exit_counts": np.bincount(law["exits"], minlength=4).tolist()}


def fit_run(run_directory, output_directory):
    """This real-data entry point runs only after its source is published."""
    if output_directory.exists():
        raise FileExistsError(output_directory)
    start = time.perf_counter()
    summary_path = run_directory/"run_summary.json"
    summary = json.loads(summary_path.read_text())
    if (summary["profile"] != "full-law-qvi-inpainting-token-study-v1"
            or summary["confirmation_forward_examples"] != 0
            or summary["confirmation_metrics_computed"]):
        raise ValueError("training receipt violates the confirmation boundary")
    arm, model_sha = summary["arm"], summary["checkpoint_sha256"]
    if arm not in ("fixed", "conditioned", "direct"):
        raise ValueError("unknown trained arm")
    if sha(run_directory/"checkpoint.npz") != model_sha:
        raise ValueError("model identity changed after training receipt")
    validation = load_export(run_directory/"validation.npz",
                             summary["exports"]["validation"]["artifact_sha256"], arm, 256)
    work_static = model.static_work(arm)
    static_law = physical_law(validation, work_static)
    candidates, retained_laws, diagnostics = [], [], []
    output_directory.mkdir(parents=True)
    count = 1 if arm == "direct" else 4
    for index in range(count):
        chosen = np.full(len(validation["labels"]), index, dtype=np.int64)
        law = candidate_law(static_law, chosen, work_static)
        retained_laws.append(law)
        candidates.append({"candidate_id": "direct" if arm == "direct" else f"static_d{DEPTHS[index]}",
                           "candidate_index": index, "kind": "direct" if arm == "direct" else "static",
                           "static_depth": None if arm == "direct" else DEPTHS[index],
                           "policy_path": None, "policy_sha256": None,
                           "validation": metrics(law, validation["labels"])})
    fitting_seconds = 0.
    if arm != "direct":
        fit_data = load_export(run_directory/"critic_fit.npz",
                               summary["exports"]["critic_fit"]["artifact_sha256"], arm, 512)
        if np.intersect1d(fit_data["indices"], validation["indices"]).size:
            raise ValueError("critic_fit and validation overlap")
        fit_states, validation_states = states_from_export(fit_data), states_from_export(validation)
        fit_moments = physical_law(fit_data, DYNAMIC_WORK)["exp_moment"]
        dynamic_law = physical_law(validation, DYNAMIC_WORK)
        for ridge, label in zip(RIDGES, ("0p1", "1", "10")):
            fit_start = time.perf_counter()
            critics, residuals = fit_backward(fit_states, fit_moments, ridge, model_sha)
            seconds = time.perf_counter()-fit_start
            fitting_seconds += seconds
            path = output_directory/f"policy_ridge_{label}.npz"
            policy_sha = save_policy(path, critics, ridge, model_sha)
            exits = route(critics, validation_states)
            law = candidate_law(dynamic_law, exits, DYNAMIC_WORK)
            retained_laws.append(law)
            candidate_id = f"dynamic_ridge_{label}"
            candidates.append({"candidate_id": candidate_id, "candidate_index": len(candidates),
                               "kind": "dynamic", "static_depth": None, "ridge": ridge,
                               "policy_path": path.name, "policy_sha256": policy_sha,
                               "validation": metrics(law, validation["labels"])})
            diagnostics.append({"candidate_id": candidate_id, "fit_seconds": seconds,
                                "stages": residuals, "uniform_error_certified": False})
    key = lambda c: (-c["validation"]["root_ce_eta4"], c["validation"]["mean_work"],
                     c["candidate_index"])
    selected = min(candidates, key=key)
    best_static = min(candidates[:count], key=key)
    law_path = output_directory/"validation_candidate_laws.npz"
    law_arrays = {name: np.stack([law[name] for law in retained_laws])
                  for name in retained_laws[0]}
    np.savez_compressed(law_path, **law_arrays,
                        candidate_ids=np.asarray([c["candidate_id"] for c in candidates]),
                        validation_indices=validation["indices"],
                        images_by_exit_uint8=np.rint(static_law["image"]*255).astype(np.uint8))
    source_names = ("fit_visible_policy.py", "visible_state.py", "moment_profile.py",
                    "visible_moment_critic.py", "joint_model.py", "TRAINING_PROTOCOL.json")
    result = {"schema": "hepta.visible-policy.selection.v1", "arm": arm,
              "training_eta": summary["eta"], "seed": summary["seed"],
              "model_checkpoint_sha256": model_sha,
              "model_run_summary_sha256": sha(summary_path),
              "input_export_sha256": {name: summary["exports"][name]["artifact_sha256"]
                                      for name in ("critic_fit", "validation")},
              "candidates": candidates, "selected_candidate_id": selected["candidate_id"],
              "best_static_candidate_id": best_static["candidate_id"],
              "validation_union_gain_over_selected_static":
                  selected["validation"]["root_ce_eta4"]-best_static["validation"]["root_ce_eta4"],
              "selection_rule": "highest validation quantized joint root CE; exact ties lower mean work, then fixed index",
              "candidate_order": [c["candidate_id"] for c in candidates],
              "critic_fit_diagnostics": diagnostics,
              "validation_laws_path": law_path.name, "validation_laws_sha256": sha(law_path),
              "all_candidate_laws_retained": True, "image_codec_scope": "uint8 quantization; PNG roundtrip evaluated separately",
              "confirmation_read": False, "confirmation_metrics_computed": False,
              "generalization_or_uniform_error_guarantee": False,
              "fitting_seconds": fitting_seconds, "wall_seconds": time.perf_counter()-start,
              "source_sha256": {name: sha(Path(__file__).with_name(name)) for name in source_names}}
    (output_directory/"selection.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = fit_run(args.run, args.output)
    print(json.dumps({"arm": result["arm"], "seed": result["seed"],
                      "selected_candidate_id": result["selected_candidate_id"],
                      "candidates": result["candidates"], "wall_seconds": result["wall_seconds"],
                      "confirmation_read": False}, allow_nan=False))


if __name__ == "__main__":
    main()
