"""Audit logged train-only score estimators and costs without recomputing a model."""
from fractions import Fraction
import json
import math
from pathlib import Path
from score_common import ARMS, TRAIN_TARGET_SHA, close, identity, need, read, sha


def independently_centered(rewards, arm):
    weights = [math.exp(-2 * value) for value in rewards]
    if arm == "ndu_self_normalized":
        total = math.fsum(weights)
        values = [(value / total - 1 / 8) / 2 for value in weights]
    else:
        values = [(weights[i] - math.fsum(weights[j] for j in range(8) if j != i) / 7) / 8
                  for i in range(8)]
    if len(set(rewards)) == 1:
        values = [0.] * 8
    return values, weights


def audit_training(train, evaluation, plan, targets, packets):
    rows, updates, features = train["rows"], train["updates"], train["features"]
    need(len(rows) == 256 and len(updates) == 56 and len(features) == 32, "training work count differs")
    need(not evaluation["updates"] and not evaluation["features"], "evaluation changed weights")
    directory = Path(train["directory"])
    labels = read(directory / "TRAIN_LABELS.json")
    need(labels["source_sha256"] == TRAIN_TARGET_SHA and labels["experimental_split"] == "train"
         and labels["calibration_or_sealed_targets_included"] is False, "train label source/scope differs")
    need([row["packet_index"] for row in labels["packets"]] == list(range(32)), "train label order differs")
    for row in labels["packets"]:
        need(row["target_text"] == targets[row["packet_index"]]["target_text"]
             and row["target_sha256"] == sha(row["target_text"].encode("ascii")), "authorized train label differs")
    checkpoints = train["checkpoints"]
    for arm in ARMS:
        need(checkpoints[arm]["eligible_for_evaluation"] is True
             and checkpoints[arm]["total_training_updates"] == (8 if arm == "warm_frozen" else 24),
             "wrong last-step checkpoint")
        need(train["tensor_identities"][arm] == evaluation["tensor_identities"][arm], "evaluation adapter bytes changed")
    need([r["packet_index"] for r in features] == list(range(32)), "teacher feature coverage differs")
    for feature in features:
        need(feature["includes_eos"] is True and feature["canonical_ids"][-1] == 151645
             and feature["target_tokenization_is_canonical_not_byte_marginal"] is True,
             "canonical teacher path changed")
        need(feature["output_token_count"] == len(feature["canonical_ids"]) == feature["backbone_forward_calls"]
             and feature["backbone_input_tokens"] == feature["input_token_count"] + feature["output_token_count"] - 1,
             "teacher physical cost differs")
    reward_rows, update_rows = [], []
    for row in rows:
        index, text = row["packet_index"], row["raw_text"]
        target, mask = targets[index]["target_text"], packets[index]["damaged_text"]
        holes = [i for i, char in enumerate(mask) if char == "_"]
        reward = Fraction(sum(text[i] == target[i] for i in holes), len(holes))
        reward_rows.append({"logical_call_index": row["logical_call_index"], "arm": row["arm"],
                            "step_index": row["training_step"], "context_group": row["context_group"],
                            "replicate": row["replicate"], "packet_index": index,
                            "participant_id": targets[index]["participant_id"], "reward": str(reward),
                            "input_tokens": row["input_token_count"], "output_tokens": row["output_token_count"],
                            "generation_wall_seconds": row["generation_call_wall_seconds"]})
    for number, update in enumerate(updates):
        if number < 8:
            arm, step, schedule = "warmup", number, plan["training"]["warmup_schedule"]
        else:
            branch, step = divmod(number - 8, 16)
            arm, schedule = ARMS[1 + branch], plan["training"]["continuation_schedule"]
        contexts = schedule[step]
        need(update["arm"] == arm and update["step_index"] == step
             and update["context_indices"] == contexts and update["context_visits"] == 4, "optimizer schedule differs")
        need(update["optimizer_steps"] == {"A": float(step+1), "B": float(step+1)}, "fresh branch Adam step differs")
        expected = (checkpoints["initial" if arm == "warmup" else "warm_frozen"]["tensor_state_sha256"]
                    if step == 0 else updates[number-1]["parameter_sha256_after"])
        need(update["parameter_sha256_before"] == expected, "parameter trajectory lost its common warm start")
        endpoint = "warm_frozen" if arm == "warmup" else arm
        if step == len(schedule)-1:
            need(update["parameter_sha256_after"] == checkpoints[endpoint]["tensor_state_sha256"], "retained final checkpoint differs")
        for key in ("surrogate_value", "gradient_l2_before_clip", "gradient_l2_after_clip", "parameter_delta_l2",
                    "backward_and_update_wall_seconds", "step_wall_seconds"):
            need(math.isfinite(update[key]) and (key == "surrogate_value" or update[key] >= 0), "nonfinite update observation")
        norm = update["gradient_l2_before_clip"]
        need(update["clip_triggered"] == (norm > 1.) and update["gradient_l2_after_clip"] <= 1.000001,
             "clip observation differs")
        need(update["parameters_unchanged"] == (update["parameter_delta_l2"] == 0), "parameter delta declaration differs")
        if update["gradient_exactly_zero"]:
            need(norm == 0 and update["gradient_l2_after_clip"] == 0, "zero gradient record differs")
        if arm in ("warmup", "conditional_nll"):
            need(update["sampled_paths"] == 0 and update["new_backbone_forward_calls"] == 0
                 and update["uses_cached_frozen_features"] is True, "NLL cache charged as a rollout")
            need(update["adapter_forward_backward_token_exposure"] == sum(features[i]["output_token_count"] for i in contexts),
                 "cached adapter token exposure differs")
            coefficient_error, reward_variants = None, None
        else:
            start = (0 if arm == ARMS[2] else 128) + step*8
            sampled, audited = rows[start:start+8], reward_rows[start:start+8]
            rewards = [float(Fraction(r["reward"])) for r in audited]
            expected_coefficients, weights = independently_centered(rewards, arm)
            need(update["sampled_paths"] == update["path_count"] == 8 and update["context_group_count"] == 4
                 and update["logical_call_indices"] == list(range(start, start+8))
                 and update["new_on_policy_paths"] is True and update["parameters_constant_during_sampling"] is True,
                 "NDU step law differs")
            need(update["rewards"] == rewards, "training rewards disagree with train targets")
            coefficient_error = max(abs(a-b) for a,b in zip(update["coefficients"], expected_coefficients))
            need(len(update["coefficients"]) == len(update["exponential_rewards"]) == 8
                 and coefficient_error <= 2e-15, "score estimator coefficients differ")
            for actual, expected in zip(update["exponential_rewards"], weights):
                close(actual, expected, "exponential training reward differs", tolerance=2e-15)
            close(update["coefficient_sum"], math.fsum(expected_coefficients), "coefficient sum differs", tolerance=2e-15)
            need(update["all_rewards_equal"] == (len(set(rewards)) == 1), "constant-reward declaration differs")
            if len(set(rewards)) == 1:
                need(update["gradient_exactly_zero"] is True, "constant rewards produced a nonzero score gradient")
            for actual, row in zip(update["path_log_probabilities"], sampled):
                close(actual, row["sampled_path_log_probability"], "training score does not match sampled path")
            close(update["surrogate_value"], math.fsum(c*row["sampled_path_log_probability"]
                                                       for c,row in zip(expected_coefficients, sampled)),
                  "score surrogate reconstruction differs", tolerance=2e-9)
            need(update["maximum_sampling_score_logq_error"] <= 1e-12
                 and update["new_backbone_forward_calls"] == sum(r["backbone_forward_calls"] for r in sampled)
                 and update["adapter_forward_backward_token_exposure"] == sum(r["output_token_count"] for r in sampled),
                 "sampling graph or physical work differs")
            reward_variants = len(set(rewards))
        update_rows.append({"arm": arm, "step_index": step, "context_indices": contexts,
                           "surrogate_value": update["surrogate_value"], "sampled_paths": update["sampled_paths"],
                           "distinct_rewards": reward_variants, "coefficient_maximum_error": coefficient_error,
                           **{k: update[k] for k in ("gradient_l2_before_clip", "gradient_l2_after_clip", "clip_triggered",
                                                   "gradient_exactly_zero", "parameter_delta_l2", "parameters_unchanged",
                                                   "adapter_forward_backward_token_exposure", "backward_and_update_wall_seconds",
                                                   "step_wall_seconds", "parameter_sha256_before", "parameter_sha256_after")}})
    events = [json.loads(line) for line in (directory / "EVENTS.jsonl").read_text().splitlines()]
    need(len([r for r in events if r["event"] == "optimizer_update_completed"]) == 56, "optimizer journal count differs")
    created = [r for r in events if r["event"] == "optimizer_created"]
    need([r["arm"] for r in created] == ["warmup"] + list(ARMS[1:])
         and all(r["state_entries"] == 0 for r in created), "optimizer reset journal differs")
    need(all(r["starting_tensor_sha256"] == checkpoints["warm_frozen"]["tensor_state_sha256"] for r in created[1:]),
         "branch warm-start journal differs")
    return {"passed": True, "sampled_train_paths": 256, "optimizer_updates": 56,
            "teacher_feature_paths": 32, "reward_rows": reward_rows, "update_rows": update_rows,
            "raw_coefficients_independently_reconstructed": True,
            "full_neural_backward_reexecuted": False, "full_logit_normalizer_values_independently_recomputed": False,
            "scope": "Validate saved law/support, rewards, coefficients, score observations, parameter digests and costs; no model execution or convergence claim."}


def phase_cost(phase, stdout_path, stdout_sha):
    rows, updates, features, run = phase["rows"], phase["updates"], phase["features"], phase["run"]
    derived = {"sampled_generation_calls": len(rows),
        "sampled_input_tokens": sum(r["input_token_count"] for r in rows),
        "sampled_output_tokens": sum(r["output_token_count"] for r in rows),
        "sampled_backbone_forward_calls": sum(r["backbone_forward_calls"] for r in rows),
        "sampled_backbone_input_tokens": sum(r["backbone_input_tokens"] for r in rows),
        "sampled_generation_wall_seconds": math.fsum(r["generation_call_wall_seconds"] for r in rows),
        "sampled_completion_verification_seconds": math.fsum(r["completion_verification_wall_seconds"] for r in rows),
        "teacher_feature_paths": len(features),
        "teacher_feature_backbone_forward_calls": sum(r["backbone_forward_calls"] for r in features),
        "teacher_feature_input_tokens": sum(r["input_token_count"] for r in features),
        "teacher_feature_output_tokens": sum(r["output_token_count"] for r in features),
        "teacher_feature_backbone_input_tokens": sum(r["backbone_input_tokens"] for r in features),
        "teacher_feature_wall_seconds": math.fsum(r["wall_seconds"] for r in features),
        "adapter_forward_backward_token_exposure": sum(r["adapter_forward_backward_token_exposure"] for r in updates),
        "optimizer_updates": len(updates),
        "backward_and_update_seconds": math.fsum(r["backward_and_update_wall_seconds"] for r in updates),
        "full_binding_check_seconds": math.fsum(r["wall_seconds"] for r in phase["bindings"])}
    for key, value in derived.items():
        close(run["ledger"][key], value, "physical ledger mismatch: " + key)
    need(identity(stdout_path)["sha256"] == stdout_sha, "external final stdout identity differs")
    candidates = []
    for line in Path(stdout_path).read_text().splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("phase") == phase["phase"] and "final_archive_refresh_seconds" in event:
            candidates.append(event)
    need(len(candidates) == 1, "exactly one retained terminal actor event required")
    final = candidates[0]
    need(final["passed"] is True and final["attempted_calls"] == final["verified_outputs"] == len(rows)
         and final["updates"] == len(updates), "terminal event work counts differ")
    need(final["wall_seconds"] >= run["wall_seconds"] >= 0 and final["final_archive_refresh_seconds"] >= 0,
         "terminal actor time precedes manifest")
    shared = {key: value for key, value in run.items() if key.endswith("_seconds") and key not in ("wall_seconds",)}
    arms = []
    for arm in (("warmup",) + ARMS[1:] if phase["phase"] == "train" else ARMS):
        chosen = [r for r in rows if r["arm"] == arm]
        changed = [r for r in updates if r["arm"] == arm]
        arms.append({"arm": arm, "sampled_calls": len(chosen),
                     "sampled_input_tokens": sum(r["input_token_count"] for r in chosen),
                     "sampled_output_tokens": sum(r["output_token_count"] for r in chosen),
                     "generation_wall_seconds": math.fsum(r["generation_call_wall_seconds"] for r in chosen),
                     "optimizer_updates": len(changed),
                     "adapter_forward_backward_token_exposure": sum(r["adapter_forward_backward_token_exposure"] for r in changed),
                     "backward_and_update_wall_seconds": math.fsum(r["backward_and_update_wall_seconds"] for r in changed),
                     "gradient_zero_steps": sum(r["gradient_exactly_zero"] for r in changed),
                     "parameter_unchanged_steps": sum(r["parameters_unchanged"] for r in changed),
                     "clipped_steps": sum(r["clip_triggered"] for r in changed)})
    return {"phase": phase["phase"], "derived_ledger": derived, "recorded_ledger": run["ledger"],
            "by_arm": arms, "shared_observations": shared, "final_actor_event": final,
            "final_stdout_identity": identity(stdout_path), "manifest_capture_wall_seconds": run["wall_seconds"],
            "actor_final_wall_seconds": final["wall_seconds"],
            "final_archive_seconds_already_in_actor_wall": final["final_archive_refresh_seconds"],
            "process_cpu_seconds": None, "actual_currency_cost": None, "true_gpu_active_kernel_time": None,
            "release_or_allocation_wait_seconds": None,
            "cost_semantics": "Actor wall contains setup, hashing, feature preparation, samples, updates and IO. Listed subsets overlap and must not be summed again. Unknown unrecorded costs stay null."}
