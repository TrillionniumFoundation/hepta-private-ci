"""Two independently bounded stages; source template and protocol frozen first."""
import gc
import json
import os
from pathlib import Path
import resource
import sys
import tarfile
import time
import traceback
from cloud_support import load_pinned, download_verified_bytes
from mask_fsa import require
from objectives import missing_accuracy, risk_surrogate
from policy import (PhaseBinding, canonical_features, committed_path_logq, frozen_parameter_digest,
                    frozen_versions, install_head, load_state, make_optimizer, rollout,
                    sha, state_cpu, teacher_path_logq, tensor_state_digest, update)

require(PHASE in ("train", "eval"), "fixed phase required")
OUT = Path("ndu_adapter_"+PHASE+"_v4")
OUT.mkdir(exist_ok=False)
started = time.perf_counter()
records, attempts, updates, feature_rows, checkpoints = [], [], [], [], {}
archive_times, bindings = [], []
stage, active_attempt, active_started = "initialization", None, None
journal_seconds = 0.
manifest = {"schema": "hepta.ndu.neural-adapter-run.v4", "phase": PHASE, "passed": False,
    "plan": PLAN, "module_identities": MODULE_IDENTITIES,
    "model_training": PHASE == "train", "base_transformer_training": False,
    "base_lm_head_training": False, "output_adapter_training": PHASE == "train",
    "train_labels_received": PHASE == "train", "calibration_or_sealed_targets_received": False,
    "reused_previously_scored_cohort": True}


def write(name, value):
    temporary = OUT/(name+".tmp")
    temporary.write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")
    os.replace(temporary, OUT/name)


def event(kind, **fields):
    global journal_seconds
    before = time.perf_counter()
    row = {"event": kind, "actor_elapsed_seconds": before-started, **fields}
    with (OUT/"EVENTS.jsonl").open("a") as stream:
        stream.write(json.dumps(row, sort_keys=True)+"\n"); stream.flush(); os.fsync(stream.fileno())
    journal_seconds += time.perf_counter()-before


def checkpoint(next_stage):
    global stage
    stage = next_stage
    manifest.update(stage=stage, attempts=attempts, verified_outputs=len(records), optimizer_updates=len(updates),
                    journal_wall_seconds_subset=journal_seconds, wall_seconds=time.perf_counter()-started)
    write("RUN_MANIFEST.json", manifest)
    write("OUTPUTS.json", {"phase": PHASE, "records": records, "complete": manifest["passed"],
                           "calibration_or_sealed_targets_included": False})
    write("TRAINING_LOG.json", {"updates": updates, "complete": manifest["passed"] and PHASE == "train"})
    write("FEATURE_PATHS.json", {"paths": feature_rows, "cached_feature_reuse_is_not_new_backbone_forward": True})
    write("CHECKPOINTS.json", {"phase": PHASE, "checkpoints": checkpoints, "complete": manifest["passed"],
                               "eval_arms": PLAN["arms"], "base_model": PLAN["model"]})
    write("BINDING_CHECKS.json", {"checks": bindings})


BINARY_NAMES = (["adapter_initial.safetensors", "adapter_last_observed.safetensors"]
                if PHASE == "train" else []) + ["adapter_"+arm+".safetensors" for arm in PLAN["arms"]]
ARTIFACT_NAMES = ["PLAN.json", "INPUTS.json", "TRAIN_LABELS.json", "CHECKPOINT_BINDING.json", "OUTPUTS.json",
    "RUN_MANIFEST.json", "TRAINING_LOG.json", "FEATURE_PATHS.json", "CHECKPOINTS.json", "BINDING_CHECKS.json",
    "TOKENIZER_ADMISSION.json", "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "OUTPUTS_FIXED.json",
    "EVENTS.jsonl", "dependencies.log"] + BINARY_NAMES


def refresh_archive():
    before = time.perf_counter()
    write("ORIGINAL_ARTIFACT_MANIFEST.json", {"files": [
        {"name": name, "bytes": (OUT/name).stat().st_size, "sha256": sha((OUT/name).read_bytes())}
        for name in ARTIFACT_NAMES]})
    temporary = OUT/"ORIGINAL_ARTIFACTS.tar.gz.tmp"
    with tarfile.open(temporary, "w:gz") as archive:
        for name in ARTIFACT_NAMES+["ORIGINAL_ARTIFACT_MANIFEST.json"]:
            archive.add(OUT/name, arcname=name, recursive=False)
    os.replace(temporary, OUT/"ORIGINAL_ARTIFACTS.tar.gz")
    archive_times.append(time.perf_counter()-before)


def save_adapter(head, name, **details):
    from safetensors.torch import save
    tensors = state_cpu(head)
    raw = save(tensors)
    filename = "adapter_"+name+".safetensors"
    temporary = OUT/(filename+".tmp"); temporary.write_bytes(raw); os.replace(temporary, OUT/filename)
    receipt = {"file": filename, "bytes": len(raw), "sha256": sha(raw),
               "tensor_state_sha256": tensor_state_digest(tensors),
               "shapes": {key: list(value.shape) for key,value in tensors.items()},
               "dtype": "float32", "produced": True, **details}
    checkpoints[name] = receipt
    event("adapter_checkpoint_retained", name=name, **receipt)
    return receipt


def bind_checkpoint(binding, label):
    before = time.perf_counter()
    receipt = binding.check()
    bindings.append(dict(receipt, label=label, wall_seconds=time.perf_counter()-before))


def sampled_path(model, head, binding, context, seed, arm, **coordinates):
    global active_attempt, active_started
    attempt = {"logical_call_index": len(attempts), "arm": arm, "packet_index": context.packet_index,
               "seed": seed, "maximum_new_tokens": context.machine.maximum_new_tokens,
               "dispatch_intent_recorded": True, "synchronized_completed": False,
               "verified_output_retained": False, "physical_cost_if_interrupted": "unknown, never zero",
               **coordinates}
    attempts.append(attempt)
    event("sample_dispatch_intent", **attempt)
    active_attempt, active_started = attempt, time.perf_counter()
    def progress(ids, step):
        event("sample_token_retained", logical_call_index=attempt["logical_call_index"],
              raw_token_ids=ids, step_observation=step)
    row, graph = rollout(model, head, binding, context, seed, PHASE == "train", progress)
    attempt.update(synchronized_completed=True, verified_output_retained=True,
                   generation_wall_seconds=row["generation_call_wall_seconds"],
                   raw_generated_ids=row["output_token_ids"])
    row.update(arm=arm, logical_call_index=attempt["logical_call_index"], **coordinates)
    records.append(row)
    event("sample_completion_retained", **row)
    active_attempt, active_started = None, None
    if len(records) % 32 == 0:
        checkpoint(stage); refresh_archive()
    return row, graph


write("PLAN.json", PLAN); write("INPUTS.json", INPUTS)
write("TRAIN_LABELS.json", TRAIN_LABELS if PHASE == "train" else {"included": False})
write("CHECKPOINT_BINDING.json", CHECKPOINT_BINDING)
for name in ("TOKENIZER_ADMISSION.json", "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "OUTPUTS_FIXED.json"):
    write(name, {"complete": False, "passed": False, "status": "not_attempted"})
for name in BINARY_NAMES:
    (OUT/name).write_bytes(b"checkpoint_not_produced\n")
(OUT/"EVENTS.jsonl").write_bytes(b""); (OUT/"dependencies.log").write_bytes(b"")
checkpoint("initialization"); refresh_archive()

try:
    require(INPUTS["target_content_included"] is False, "public mask inputs must be target-free")
    require(len(INPUTS["packets"]) == (32 if PHASE == "train" else 96), "wrong phase packet count")
    require([p["packet_index"] for p in INPUTS["packets"]] == list(range(len(INPUTS["packets"]))),
            "phase input order differs")
    if PHASE == "train":
        require(TRAIN_LABELS["experimental_split"] == "train" and len(TRAIN_LABELS["packets"]) == 32,
                "only exactly 32 authorized train labels may enter training")
        require(not TRAIN_LABELS["calibration_or_sealed_targets_included"], "nontrain target leakage")
        require(CHECKPOINT_BINDING is None, "training cannot select a later checkpoint")
    else:
        require(TRAIN_LABELS == {} and CHECKPOINT_BINDING is not None, "evaluation must be target-free and bound")
        require(CHECKPOINT_BINDING["complete_four_arm_binding"] and
                set(CHECKPOINT_BINDING["arms"]) == set(PLAN["arms"]) and
                len(CHECKPOINT_BINDING["arms"]) == len(PLAN["arms"]) and
                CHECKPOINT_BINDING["arm_order"] == PLAN["arms"], "evaluation checkpoint set/order differs")
    model, tokenizer, admission = load_pinned(PLAN, OUT, manifest, checkpoint, write)
    import torch
    head = install_head(model, PLAN["adapter"]["rank"], PLAN["adapter"]["initialization_seed"],
                        PLAN["adapter"]["A_std"])
    manifest["trainable_parameters"] = [{"name": name, "shape": list(p.shape), "numel": p.numel(),
                                          "dtype": str(p.dtype)} for name,p in model.named_parameters() if p.requires_grad]
    require([p["name"] for p in manifest["trainable_parameters"]] == PLAN["adapter"]["only_trainable_names"],
            "trainable parameter set differs")
    immutable_versions = frozen_versions(model)
    before = time.perf_counter()
    manifest["frozen_parameter_identity_before"] = frozen_parameter_digest(model)
    manifest["frozen_parameter_hash_before_seconds"] = time.perf_counter()-before
    checkpoint("prepare_public_contexts")
    before = time.perf_counter(); binding = PhaseBinding(tokenizer, admission, INPUTS["packets"])
    manifest["shared_context_preparation_seconds"] = time.perf_counter()-before
    bind_checkpoint(binding, "after_shared_preparation")

    def assert_frozen():
        require(frozen_versions(model) == immutable_versions, "frozen parameter object/version changed")
        require(not model.model.training and all(p.grad is None for name,p in model.named_parameters()
                if name not in ("lm_head.A", "lm_head.B")), "backbone received training effects")

    def retain_update(arm, step_index, contexts, loss, extra, update_started):
        before_update = time.perf_counter()
        item = update(head, optimizer, loss, PLAN["optimizer"]["global_gradient_clip_norm"])
        item.update(arm=arm, step_index=step_index, context_indices=list(contexts), context_visits=4,
                    backward_and_update_wall_seconds=time.perf_counter()-before_update,
                    step_wall_seconds=time.perf_counter()-update_started, **extra)
        assert_frozen()
        updates.append(item)
        event("optimizer_update_completed", **item)
        save_adapter(head, "last_observed", eligible_for_evaluation=False, arm=arm, step_index=step_index)
        checkpoint("training_"+arm)
        print(json.dumps({"event": "training_step_retained", "arm": arm, "step": step_index,
                          "zero_gradient": item["gradient_exactly_zero"],
                          "parameter_delta_l2": item["parameter_delta_l2"]}), flush=True)

    if PHASE == "train":
        targets = {p["packet_index"]: p["target_text"] for p in TRAIN_LABELS["packets"]}
        require(set(targets) == set(range(32)), "train target order/set differs")
        for item in TRAIN_LABELS["packets"]:
            require(sha(item["target_text"].encode("ascii")) == item["target_sha256"], "train label identity differs")
        save_adapter(head, "initial", eligible_for_evaluation=False, total_training_updates=0)
        checkpoint("canonical_teacher_feature_paths")
        features = {}
        feature_stage_started = time.perf_counter()
        for index in range(32):
            context = binding.contexts[index]
            active_attempt = {"kind": "teacher_feature_path", "packet_index": index,
                              "physical_cost_if_interrupted": "unknown, never zero"}
            active_started = time.perf_counter()
            event("teacher_feature_dispatch_intent", **active_attempt)
            features[index], row = canonical_features(model, head, binding, context, targets[index])
            torch.cuda.synchronize()
            row["wall_seconds"] = time.perf_counter()-active_started
            feature_rows.append(row); event("teacher_feature_path_retained", **row)
            active_attempt, active_started = None, None
            checkpoint("canonical_teacher_feature_paths")
        manifest["teacher_feature_stage_wall_seconds"] = time.perf_counter()-feature_stage_started
        optimizer = make_optimizer(head, PLAN["optimizer"])
        event("optimizer_created", arm="warmup", state_entries=0)
        bind_checkpoint(binding, "before_warmup")
        for step_index, contexts in enumerate(PLAN["training"]["warmup_schedule"]):
            before = time.perf_counter()
            event("optimizer_update_intent", arm="warmup", step_index=step_index, context_indices=contexts)
            loss = -torch.stack([teacher_path_logq(head, features[i]) for i in contexts]).mean()
            retain_update("warmup", step_index, contexts, loss,
                {"sampled_paths": 0, "new_backbone_forward_calls": 0,
                 "adapter_forward_backward_token_exposure": sum(len(features[i]) for i in contexts),
                 "uses_cached_frozen_features": True}, before)
            del loss
        bind_checkpoint(binding, "after_warmup")
        warm_receipt = save_adapter(head, "warm_frozen", eligible_for_evaluation=True, total_training_updates=8)
        warm_state = state_cpu(head)
        del optimizer
        checkpoint("shared_warm_checkpoint_fixed"); refresh_archive()
        for arm in PLAN["training"]["continuation_arms"]:
            load_state(head, warm_state)
            require(tensor_state_digest(state_cpu(head)) == warm_receipt["tensor_state_sha256"],
                    "continuation did not start from the identical warm checkpoint")
            optimizer = make_optimizer(head, PLAN["optimizer"])
            event("optimizer_created", arm=arm, state_entries=0,
                  starting_tensor_sha256=warm_receipt["tensor_state_sha256"])
            bind_checkpoint(binding, "before_"+arm)
            for step_index, contexts in enumerate(PLAN["training"]["continuation_schedule"]):
                before = time.perf_counter()
                event("optimizer_update_intent", arm=arm, step_index=step_index, context_indices=contexts)
                if arm == "conditional_nll":
                    loss = -torch.stack([teacher_path_logq(head, features[i]) for i in contexts]).mean()
                    extra = {"sampled_paths": 0, "new_backbone_forward_calls": 0,
                        "adapter_forward_backward_token_exposure": sum(len(features[i]) for i in contexts),
                        "uses_cached_frozen_features": True}
                else:
                    step_version = (head.A._version, head.B._version)
                    graphs, rewards, step_rows = [], [], []
                    for group, index in enumerate(contexts):
                        for replicate in range(2):
                            seed = PLAN["training"]["rollout_seed_base"]+step_index*8+group*2+replicate
                            row, graph = sampled_path(model, head, binding, binding.contexts[index], seed, arm,
                                training_step=step_index, context_group=group, replicate=replicate)
                            step_rows.append(row); graphs.append(graph)
                            rewards.append(missing_accuracy(binding.contexts[index].damaged, row["raw_text"], targets[index]))
                    require(step_version == (head.A._version, head.B._version), "parameters changed within eight-path step")
                    scored = [committed_path_logq(graph) for graph in graphs]
                    loss, extra = risk_surrogate([value[0] for value in scored], rewards, arm)
                    extra.update(rewards=rewards, sampled_paths=8,
                        logical_call_indices=[row["logical_call_index"] for row in step_rows],
                        path_log_probabilities=[float(value[0].detach().item()) for value in scored],
                        maximum_sampling_score_logq_error=max(value[1] for value in scored),
                        new_backbone_forward_calls=sum(row["backbone_forward_calls"] for row in step_rows),
                        adapter_forward_backward_token_exposure=sum(row["output_token_count"] for row in step_rows),
                        new_on_policy_paths=True, parameters_constant_during_sampling=True)
                retain_update(arm, step_index, contexts, loss, extra, before)
                del loss
                if arm != "conditional_nll":
                    del graphs, scored, step_rows
            bind_checkpoint(binding, "after_"+arm)
            save_adapter(head, arm, eligible_for_evaluation=True, total_training_updates=24,
                         shared_warm_tensor_sha256=warm_receipt["tensor_state_sha256"])
            del optimizer
            checkpoint("branch_complete_"+arm); refresh_archive()
        require(len(records) == 256 and len(updates) == 56 and len(feature_rows) == 32,
                "training protocol did not complete its exact work counts")
    else:
        import requests
        from safetensors.torch import load as load_adapter_bytes
        checkpoint("download_published_adapter_checkpoints")
        loaded_states = {}
        before = time.perf_counter()
        for arm in PLAN["arms"]:
            identity = CHECKPOINT_BINDING["arms"][arm]
            prefix = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+CHECKPOINT_BINDING["commit"]+"/"
            require(identity["url"].startswith(prefix), "checkpoint URL must use retained immutable commit")
            raw = download_verified_bytes(identity["url"], identity, requests, 60)
            (OUT/("adapter_"+arm+".safetensors")).write_bytes(raw)
            state = load_adapter_bytes(raw)
            require(tensor_state_digest(state) == identity["tensor_state_sha256"], "checkpoint tensor identity differs")
            loaded_states[arm] = state
            checkpoints[arm] = dict(identity, produced=False, loaded_published_original=True)
        manifest["adapter_checkpoint_download_seconds"] = time.perf_counter()-before
        checkpoint("evaluate_fixed_four_checkpoints")
        for packet in INPUTS["packets"]:
            index = packet["packet_index"]
            for arm in PLAN["arms"]:
                before = time.perf_counter()
                load_state(head, loaded_states[arm])
                copy_seconds = time.perf_counter()-before
                require(tensor_state_digest(state_cpu(head)) == CHECKPOINT_BINDING["arms"][arm]["tensor_state_sha256"],
                        "loaded evaluation checkpoint changed")
                seed = PLAN["evaluation"]["seed_base"]+index
                row, graph = sampled_path(model, head, binding, binding.contexts[index], seed, arm,
                    checkpoint_sha256=CHECKPOINT_BINDING["arms"][arm]["sha256"],
                    checkpoint_copy_wall_seconds=copy_seconds)
                require(all(not logits.requires_grad for logits, _, _ in graph), "evaluation retained gradients")
                assert_frozen(); del graph
            if (index+1) % 8 == 0:
                bind_checkpoint(binding, "after_eval_packet_"+str(index))
        require(len(records) == 384 and not updates and not feature_rows, "evaluation work count differs")
    bind_checkpoint(binding, "end_phase")
    assert_frozen()
    before = time.perf_counter()
    manifest["frozen_parameter_identity_after"] = frozen_parameter_digest(model)
    manifest["frozen_parameter_hash_after_seconds"] = time.perf_counter()-before
    require(manifest["frozen_parameter_identity_before"] == manifest["frozen_parameter_identity_after"],
            "frozen parameter bytes changed")
    manifest["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated()
    manifest["max_rss_native_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    manifest["ledger"] = {
        "sampled_generation_calls": len(records),
        "sampled_input_tokens": sum(r["input_token_count"] for r in records),
        "sampled_output_tokens": sum(r["output_token_count"] for r in records),
        "sampled_backbone_forward_calls": sum(r["backbone_forward_calls"] for r in records),
        "sampled_backbone_input_tokens": sum(r["backbone_input_tokens"] for r in records),
        "sampled_generation_wall_seconds": sum(r["generation_call_wall_seconds"] for r in records),
        "sampled_completion_verification_seconds": sum(r["completion_verification_wall_seconds"] for r in records),
        "teacher_feature_paths": len(feature_rows),
        "teacher_feature_backbone_forward_calls": sum(r["backbone_forward_calls"] for r in feature_rows),
        "teacher_feature_input_tokens": sum(r["input_token_count"] for r in feature_rows),
        "teacher_feature_output_tokens": sum(r["output_token_count"] for r in feature_rows),
        "teacher_feature_backbone_input_tokens": sum(r["backbone_input_tokens"] for r in feature_rows),
        "teacher_feature_wall_seconds": sum(r["wall_seconds"] for r in feature_rows),
        "adapter_forward_backward_token_exposure": sum(r["adapter_forward_backward_token_exposure"] for r in updates),
        "optimizer_updates": len(updates),
        "backward_and_update_seconds": sum(r["backward_and_update_wall_seconds"] for r in updates),
        "full_binding_check_seconds": sum(r["wall_seconds"] for r in bindings),
        "journal_seconds_subset": journal_seconds, "completed_archive_refresh_seconds": archive_times,
        "subsets_must_not_be_added_twice": True, "actual_currency_cost": None, "true_gpu_active_kernel_time": None}
    manifest["passed"] = True
    checkpoint("complete")
    write("OUTPUTS_FIXED.json", {"outputs_fixed": True, "phase": PHASE,
        "outputs_sha256": sha((OUT/"OUTPUTS.json").read_bytes()),
        "checkpoints_sha256": sha((OUT/"CHECKPOINTS.json").read_bytes()),
        "plan_sha256": sha((OUT/"PLAN.json").read_bytes()),
        "input_sha256": sha((OUT/"INPUTS.json").read_bytes()), "model_calls": len(records),
        "no_checkpoint_selection": True, "reused_previously_scored_cohort": True})
except BaseException as exc:
    manifest["error"] = {"class": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    if active_attempt is not None:
        active_attempt.update(interrupted=True, observed_wall_seconds=time.perf_counter()-active_started,
                              physical_gpu_effects="unknown; retained token journal supplies lower-bound observation")
        manifest["interrupted_attempt"] = active_attempt
        event("attempt_interrupted", **active_attempt)
    checkpoint(stage)
    raise
finally:
    manifest["completed_archive_refresh_seconds"] = list(archive_times)
    manifest["final_archive_refresh_after_manifest_capture"] = True
    checkpoint(stage)
    refresh_archive()
    print(json.dumps({"passed": manifest["passed"], "phase": PHASE, "stage": stage,
        "attempted_calls": len(attempts), "verified_outputs": len(records), "updates": len(updates),
        "wall_seconds": time.perf_counter()-started, "final_archive_refresh_seconds": archive_times[-1]}), flush=True)
