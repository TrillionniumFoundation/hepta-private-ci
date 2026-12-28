"""Eight fixed published-patch subsets and one same-support Adam arm.

This main runs the pinned real Qwen checkpoint only after a reviewed launch.
Preparation does not execute it. There is no hyperparameter search or dev choice.
"""
import hashlib
import json
import math
from pathlib import Path
import resource
import sys
import time
import traceback

from icl_replay_base import Replay, ForwardLog
from public_support import encoded, module_manifest, require, sha_file
from sparse_support import materialize_selected, qualify_sparse_autograd

ARMS = tuple(f"subset_{mask:03b}" for mask in range(8)) + ("adam32_lr001",)
FORMATS = ("train", "qa", "arrow", "word_answer")
TARGET_FORWARDS_MAX = 1548
TARGET_SEQUENCE_ROWS_MAX = 41688
TARGET_INPUT_SLOTS_MAX = 437958
TARGET_ATTENTION_SLOTS_MAX = 2807064
GENERATION_SEQUENCES = 5130
GENERATION_BATCHES = 180
TRAINING_STEPS = 32
TEACHER_FORWARDS = 36


class ComparisonForwardLog(ForwardLog):
    def __init__(self, owner):
        self.owner = owner
        super().__init__(owner.model, owner.torch, owner.files, owner.limits)

    def pre(self, module, args, kwargs):
        self.limits.check()
        self.owner.memory_check()
        require(self.phase is not None and self.pending is None, "unaccounted_model_forward")
        ids = kwargs.get("input_ids")
        if ids is None and args:
            ids = args[0]
        require(isinstance(ids, self.torch.Tensor) and ids.ndim == 2, "model_forward_input_ids")
        rows, length = map(int, ids.shape)
        require(1 <= rows <= 32 and 1 <= length <= 512, "model_forward_shape_bound")
        if "/wikitext/" in self.phase:
            require(rows == 1 and length == 512, "fixed_ppl_forward_shape")
        elif self.phase.startswith("teacher/"):
            require(rows == 16 and length <= 64, "fixed_teacher_forward_shape")
        else:
            require(length <= 64, "zero_shot_generation_width")
        mask = kwargs.get("attention_mask")
        mask_slots = int(mask.numel()) if isinstance(mask, self.torch.Tensor) else 0
        require(self.started < TARGET_FORWARDS_MAX, "model_forward_count_bound")
        require(self.rows + rows <= TARGET_SEQUENCE_ROWS_MAX, "model_sequence_row_bound")
        require(self.input_token_slots + rows * length <= TARGET_INPUT_SLOTS_MAX,
                "model_input_token_slot_bound")
        require(self.attention_token_slots + mask_slots <= TARGET_ATTENTION_SLOTS_MAX,
                "model_attention_slot_bound")
        self.started += 1
        self.rows += rows
        self.input_token_slots += rows * length
        self.attention_token_slots += mask_slots
        row = {"event": "BEGIN", "ordinal": self.started, "phase": self.phase,
               "batch_rows": rows, "input_token_slots": rows * length,
               "input_shape": [rows, length], "attention_mask_slots": mask_slots,
               "cache_present": kwargs.get("past_key_values") is not None,
               "grad_enabled": self.torch.is_grad_enabled(),
               "monotonic": time.monotonic(), "process_cpu": time.process_time()}
        self.pending = row
        self.files.append("FORWARDS.jsonl", row)

    def post(self, module, args, kwargs, output):
        super().post(module, args, kwargs, output)
        self.owner.memory_check()


class SparseComparison(Replay):
    def __init__(self, config, output, work):
        super().__init__(config, output, work)
        self.allowed_names = set()
        self.identity_stage = "initial"
        self.active_arm = None
        self.full_hash_passes_started = self.full_hash_passes_returned = 0
        self.buffer_reference = None
        self.arm_restorations = []
        self.arms_completed = []
        self.all_generations = {}
        self.baseline_train_rows = None
        self.teacher = None
        self.teacher_forwards_started = self.teacher_forwards_returned = 0
        self.backward_started = self.backward_returned = 0
        self.optimizer_started = self.optimizer_returned = 0
        self.training_state_bytes = 0
        self.training_steps = []
        self.toy_probe = None
        self.toy_counts = {"toy_cpu_model_forward_started": 0, "toy_cpu_model_forward_returned": 0,
                           "toy_cpu_backward_started": 0, "toy_cpu_backward_returned": 0,
                           "toy_optimizer_steps": 0, "target_model_calls": 0}
        self.training_tokenizer_calls = 0
        self.edit_record["layout"] = "ordered named stages; gate/up/down, each 896 little-endian F32 words"
        self.edit_record["effective_model_parameter_count_changed"] = False
        self.edit_record["temporary_training_leaf_coordinates"] = 2688
        self.restoration = {"attempted": False, "slices_restored": False,
                            "full_parameter_identity_passed": False,
                            "baseline_generation_recheck_passed": False, "arms": self.arm_restorations}

    def memory_check(self, force=False):
        # Cooperative observations, not cgroup/RLIMIT_AS or instantaneous caps.
        # A failed memory gate must not block best-effort original-byte restoration.
        if self.limits.restoring and not force:
            return
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 <= 12 * 1024**3,
                "observed_host_peak_rss_over_12gib")
        if self.torch is not None and self.torch.cuda.is_initialized():
            require(self.torch.cuda.max_memory_allocated(0) <= 10 * 1024**3,
                    "observed_gpu_peak_allocated_over_10gib")
            require(self.torch.cuda.max_memory_reserved(0) <= 12 * 1024**3,
                    "observed_gpu_peak_reserved_over_12gib")

    def parameters(self, name, restored_slices=False):
        self.limits.check()
        require(self.full_hash_passes_started < 22, "full_parameter_hash_pass_bound")
        self.full_hash_passes_started += 1
        records, total = [], 0
        prior = {} if self.before_identity is None else {
            row["name"]: row for row in self.before_identity["parameters"]}
        for n, p in self.model.named_parameters():
            self.limits.check()
            require(p.dtype == self.torch.float32 and not p.requires_grad and p.grad is None,
                    "model_parameter_dtype_or_unexpected_trainable_leaf")
            cpu = p.detach().contiguous().cpu()
            raw = memoryview(cpu.numpy()).cast("B")
            row = {"name": n, "shape": list(p.shape), "dtype": str(p.dtype),
                   "numel": p.numel(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            total += p.numel()
            if prior:
                require(n in prior and row["shape"] == prior[n]["shape"] and
                        row["dtype"] == prior[n]["dtype"], "parameter_structure_changed")
                if restored_slices and n in self.allowed_names:
                    require(n in self.indices, "unsupported_edit_tensor")
                    copy = cpu.clone()
                    copy.view(-1)[self.indices[n]] = self.original[n]
                    row["non_edit_bytes_sha256"] = hashlib.sha256(memoryview(copy.numpy()).cast("B")).hexdigest()
                    require(row["non_edit_bytes_sha256"] == prior[n]["sha256"],
                            "outside_declared_support_changed:" + n)
                else:
                    require(row["sha256"] == prior[n]["sha256"], "undeclared_parameter_change:" + n)
            records.append(row)
        require(total == 494032768 and (not prior or set(prior) == {x["name"] for x in records}),
                "full_parameter_set_or_count")
        aliases = {}
        for n, p in self.model.named_parameters(remove_duplicate=False):
            aliases.setdefault(id(p), []).append(n)
        aliases = sorted(sorted(v) for v in aliases.values())
        if self.before_identity is not None:
            require(aliases == self.before_identity["aliases"], "model_alias_structure_changed")
        buffers = []
        for n, b in self.model.named_buffers():
            raw = b.detach().contiguous().cpu().numpy().tobytes(order="C")
            buffers.append({"name": n, "dtype": str(b.dtype), "shape": list(b.shape),
                            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        if self.buffer_reference is None:
            self.buffer_reference = buffers
        require(buffers == self.buffer_reference, "model_buffer_bytes_or_structure_changed")
        value = {"parameters": records, "unique_numel": total, "unique_raw_bytes": total * 4,
                 "aliases": aliases, "buffers": buffers,
                 "canonical_parameter_manifest_sha256": hashlib.sha256(encoded(records)).hexdigest()}
        if name == "MODEL_STATES.jsonl":
            self.files.append(name, {"event": "FULL_PARAMETER_MANIFEST", "arm": self.active_arm,
                                     "stage": self.identity_stage, "identity": value}, max_line=131072)
        else:
            self.files.json(name, value)
        self.full_hash_passes_returned += 1
        self.memory_check()
        return value

    def load(self):
        super().load()
        require(self.runtime["torch"] == "2.14.1+cu130" and self.runtime["cuda"] == "13.0"
                and self.runtime["numpy"] == "2.4.6", "frozen_v2_actual_numerical_runtime")
        require(self.max_new == 8, "frozen_v2_actual_decode_length")
        require(self.before_identity["canonical_parameter_manifest_sha256"] ==
                "391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1",
                "frozen_v2_initial_f32_parameter_identity")
        require(self.hook.started == self.hook.returned == 0, "no_forward_before_budget_observer")
        self.hook.pre_handle.remove()
        self.hook.post_handle.remove()
        self.hook = ComparisonForwardLog(self)
        self.phase("small_cpu_sparse_autograd_identity_probe")
        self.files.append("TRAINING.jsonl", {"event": "TOY_PROBE_BEGIN",
            "declared_maximum": {"CPU_model_forwards": 3, "CPU_backwards": 2, "optimizer_steps": 0},
            "target_model_calls": 0})
        def record_probe_event(row):
            self.toy_counts = dict(row["counts"])
            self.files.append("TRAINING.jsonl", row)
        self.toy_probe = qualify_sparse_autograd(self.torch, record_probe_event)
        self.files.append("TRAINING.jsonl", {"event": "TOY_PROBE_RETURN", **self.toy_probe})
        self.prepare_teacher_batch()

    def prepare_teacher_batch(self):
        torch = self.torch
        self.author["set_template"]("train")
        rows, lengths = [], []
        for ordinal, (x, answers) in enumerate(self.split["train"]):
            prompt = self.author["make_prompt"](x, None)
            answer = answers[0]
            prompt_ids = self.tok(prompt, add_special_tokens=False)["input_ids"]
            full_ids = self.tok(prompt + " " + answer, add_special_tokens=False)["input_ids"]
            self.training_tokenizer_calls += 2
            require(full_ids[:len(prompt_ids)] == prompt_ids and len(full_ids) > len(prompt_ids),
                    "teacher_prompt_token_boundary")
            require(1 <= len(prompt_ids) < len(full_ids) <= 64, "teacher_sequence_length_bound")
            labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids):]
            rows.append({"row": ordinal, "input": x, "canonical_answer": answer,
                         "all_accepted_answers_not_used_as_additional_targets": answers,
                         "prompt": prompt, "completion": " " + answer,
                         "input_ids_unpadded": full_ids, "labels_unpadded": labels,
                         "prompt_tokens": len(prompt_ids), "supervised_tokens": len(full_ids) - len(prompt_ids)})
            lengths.append(len(full_ids))
        require(len(rows) == 16 and self.training_tokenizer_calls == 32, "teacher_training_rows")
        width = max(lengths)
        ids = [row["input_ids_unpadded"] + [self.tok.pad_token_id] * (width - lengths[i])
               for i, row in enumerate(rows)]
        masks = [[1] * length + [0] * (width - length) for length in lengths]
        labels = [row["labels_unpadded"] + [-100] * (width - lengths[i])
                  for i, row in enumerate(rows)]
        self.teacher = {"input_ids": torch.tensor(ids, dtype=torch.int64, device="cuda:0"),
                        "attention_mask": torch.tensor(masks, dtype=torch.int64, device="cuda:0"),
                        "labels": torch.tensor(labels, dtype=torch.int64, device="cuda:0"),
                        "use_cache": False}
        self.teacher_tokens = sum(row["supervised_tokens"] for row in rows)
        require(self.teacher_tokens == int((self.teacher["labels"] != -100).sum()), "teacher_target_count")
        self.files.append("TRAINING.jsonl", {"event": "FROZEN_TEACHER_BATCH", "rows": rows,
            "padded_input_ids": ids, "attention_masks": masks, "padded_labels": labels,
            "shape": [16, width], "padding_side": "right", "pad_label": -100,
            "supervised_tokens_per_step": self.teacher_tokens,
            "objective": "native causal-LM mean CE over canonical first-answer tokens only; prompt/pad ignored",
            "EOS_or_newline_target_added": False, "train_examples_only": True,
            "dev_or_test_used_for_training_or_selection": False}, max_line=65536)

    def base_binding_snapshot(self):
        return {"parameters": {n: (id(p), p._version) for n, p in self.model.named_parameters()},
                "buffers": {n: (id(b), b._version) for n, b in self.model.named_buffers()}}

    def require_base_bindings(self, snapshot):
        require(snapshot == self.base_binding_snapshot(), "functional_training_changed_base_binding_or_version")
        require(all(not p.requires_grad and p.grad is None for p in self.model.parameters()),
                "full_model_parameter_received_gradient")
        require(all(not m.training for m in self.model.modules()), "dropout_or_training_mode_changed")

    def teacher_forward(self, tag, leaves=None, gradient=False, logits_identity=False):
        self.limits.check()
        self.memory_check()
        require(self.teacher_forwards_started < TEACHER_FORWARDS, "teacher_forward_count_bound")
        snapshot = self.base_binding_snapshot()
        self.teacher_forwards_started += 1
        self.hook.phase = "teacher/" + tag
        ordinal = self.hook.started
        started_wall, started_cpu = time.monotonic(), time.process_time()
        try:
            with self.torch.set_grad_enabled(gradient):
                if leaves is None:
                    output = self.model(**self.teacher)
                else:
                    params = dict(self.model.named_parameters())
                    base = {name: params[name] for name in self.names}
                    indices = {name: self.indices[name].to("cuda:0") for name in self.names}
                    mapped = materialize_selected(base, indices, leaves)
                    output = self.torch.func.functional_call(self.model, mapped, args=(),
                                                            kwargs=self.teacher, tie_weights=True, strict=False)
            self.torch.cuda.synchronize()
            require(self.hook.started == ordinal + 1 and self.hook.returned == self.hook.started,
                    "teacher_forward_observer_exactly_one")
            require(output.loss.dtype == self.torch.float32 and bool(self.torch.isfinite(output.loss)),
                    "finite_teacher_f32_loss")
            require(output.loss.requires_grad is gradient, "teacher_gradient_mode_contract")
            self.require_base_bindings(snapshot)
            identity = None
            if logits_identity:
                raw = self.raw_tensor(output.logits)
                identity = {"logits_shape": list(output.logits.shape), "logits_bytes": len(raw),
                            "logits_sha256": hashlib.sha256(raw).hexdigest(),
                            "loss_f32_hex": self.raw_tensor(output.loss).hex()}
            self.teacher_forwards_returned += 1
            self.files.append("TRAINING.jsonl", {"event": "TEACHER_FORWARD_RETURN", "tag": tag,
                "forward_ordinal": ordinal + 1, "loss": float(output.loss),
                "loss_f32_hex": self.raw_tensor(output.loss).hex(), "gradient_enabled": gradient,
                "supervised_tokens": self.teacher_tokens, "functional_weights": leaves is not None,
                "identity": identity, "wall_seconds_synchronized": time.monotonic() - started_wall,
                "process_cpu_seconds": time.process_time() - started_cpu})
            self.memory_check()
            return output, identity
        finally:
            self.hook.phase = None

    def save_training_state(self, step, stage, tensors):
        require(set(tensors) == set(self.names), "training_state_support_names")
        records = []
        for name in self.names:
            tensor = tensors[name]
            require(tuple(tensor.shape) == (896,) and tensor.dtype == self.torch.float32
                    and bool(self.torch.isfinite(tensor).all()), "training_state_finite_f32_vector")
            raw = self.raw_tensor(tensor)
            require(len(raw) == 3584, "training_state_word_count")
            offset = self.files.append_bytes("TRAINING_STATE.bin", raw)
            require(offset == self.training_state_bytes, "training_state_stream_offset")
            self.training_state_bytes += len(raw)
            records.append({"name": name, "offset": offset, "bytes": len(raw),
                            "sha256": hashlib.sha256(raw).hexdigest()})
        self.files.append("TRAINING.jsonl", {"event": "RAW_TRAINING_STATE", "step": step,
                                             "stage": stage, "slices": records})

    def train_same_support(self):
        torch = self.torch
        self.phase("adam32_from_original_same_2688_support")
        params = dict(self.model.named_parameters())
        leaves = {name: self.original[name].to("cuda:0").detach().clone().requires_grad_(True)
                  for name in self.names}
        require(sum(x.numel() for x in leaves.values()) == 2688 and
                all(x.is_leaf and x.requires_grad and x.dtype == torch.float32 for x in leaves.values()),
                "exact_2688_sparse_optimizer_leaf_coordinates")
        self.require_base_bindings(self.base_binding_snapshot())
        optimizer = torch.optim.Adam([leaves[name] for name in self.names], lr=0.01,
            betas=(0.9, 0.999), eps=1e-8, weight_decay=0, amsgrad=False,
            foreach=False, maximize=False, capturable=False, differentiable=False,
            fused=False, decoupled_weight_decay=False)
        require(len(optimizer.param_groups) == 1 and
                [id(x) for x in optimizer.param_groups[0]["params"]] == [id(leaves[n]) for n in self.names],
                "optimizer_only_declared_vector_parameters")
        self.files.append("TRAINING.jsonl", {"event": "FIXED_OPTIMIZER_CREATED",
            "name": "torch.optim.Adam", "steps": 32, "lr": 0.01, "betas": [0.9, 0.999],
            "eps": 1e-8, "weight_decay": 0, "amsgrad": False, "foreach": False, "fused": False,
            "maximize": False, "capturable": False, "differentiable": False,
            "decoupled_weight_decay": False, "clip_global_l2_norm": 1.0,
            "trainable_leaf_tensors": 3, "trainable_leaf_scalar_coordinates": 2688,
            "dense_base_model_trainable_parameters": 0,
            "temporary_materialized_weights_and_full_activation_backward_costs_are_real": True,
            "learning_rate_selection_or_early_stopping": False})
        initial, initial_identity = self.teacher_forward("functional_initial", leaves=leaves,
                                                         logits_identity=True)
        del initial
        require(initial_identity == self.baseline_teacher_identity,
                "functional_original_weights_do_not_match_actual_base_forward")
        for step in range(1, TRAINING_STEPS + 1):
            self.limits.check()
            self.memory_check()
            before_snapshot = self.base_binding_snapshot()
            optimizer.zero_grad(set_to_none=True)
            self.save_training_state(step, "parameters_before", leaves)
            started_wall, started_cpu = time.monotonic(), time.process_time()
            output, _ = self.teacher_forward(f"adam_step_{step:02d}", leaves=leaves, gradient=True)
            loss = float(output.loss)
            loss_bits = self.raw_tensor(output.loss).hex()
            self.backward_started += 1
            require(self.backward_started <= TRAINING_STEPS, "backward_count_bound")
            self.files.append("TRAINING.jsonl", {"event": "BACKWARD_BEGIN", "step": step,
                                                 "ordinal": self.backward_started})
            backward_wall, backward_cpu = time.monotonic(), time.process_time()
            output.loss.backward()
            torch.cuda.synchronize()
            self.backward_returned += 1
            self.files.append("TRAINING.jsonl", {"event": "BACKWARD_RETURN", "step": step,
                "ordinal": self.backward_returned, "wall_seconds_synchronized": time.monotonic() - backward_wall,
                "process_cpu_seconds": time.process_time() - backward_cpu})
            self.require_base_bindings(before_snapshot)
            grads = {name: leaves[name].grad for name in self.names}
            require(all(g is not None and tuple(g.shape) == (896,) and g.dtype == torch.float32
                        and bool(torch.isfinite(g).all()) for g in grads.values()),
                    "sparse_gradient_vectors_finite")
            self.save_training_state(step, "gradient_before_clip", grads)
            norm = torch.nn.utils.clip_grad_norm_([leaves[name] for name in self.names],
                                                 max_norm=1.0, norm_type=2.0,
                                                 error_if_nonfinite=True, foreach=False)
            norm_value = float(norm)
            norm_bits = self.raw_tensor(norm).hex()
            self.save_training_state(step, "gradient_used", {n: leaves[n].grad for n in self.names})
            self.memory_check()
            self.optimizer_started += 1
            require(self.optimizer_started <= TRAINING_STEPS, "optimizer_step_bound")
            self.files.append("TRAINING.jsonl", {"event": "OPTIMIZER_BEGIN", "step": step,
                                                 "ordinal": self.optimizer_started})
            optimizer_wall, optimizer_cpu = time.monotonic(), time.process_time()
            optimizer.step()
            torch.cuda.synchronize()
            self.optimizer_returned += 1
            self.files.append("TRAINING.jsonl", {"event": "OPTIMIZER_RETURN", "step": step,
                "ordinal": self.optimizer_returned, "wall_seconds_synchronized": time.monotonic() - optimizer_wall,
                "process_cpu_seconds": time.process_time() - optimizer_cpu})
            self.require_base_bindings(before_snapshot)
            require(set(optimizer.state) == set(leaves.values()), "optimizer_state_has_other_coordinates")
            for value in leaves.values():
                state = optimizer.state[value]
                require(set(state) == {"step", "exp_avg", "exp_avg_sq"}
                        and float(state["step"]) == step, "fixed_adam_state_schema_step")
            self.save_training_state(step, "parameters_after", leaves)
            self.save_training_state(step, "adam_first_moment", {
                name: optimizer.state[leaves[name]]["exp_avg"] for name in self.names})
            self.save_training_state(step, "adam_second_moment", {
                name: optimizer.state[leaves[name]]["exp_avg_sq"] for name in self.names})
            record = {"step": step, "loss_before_update": loss, "loss_f32_hex": loss_bits,
                      "gradient_global_l2_before_clip": norm_value, "gradient_norm_f32_hex": norm_bits,
                      "teacher_examples": 16, "teacher_supervised_tokens": self.teacher_tokens,
                      "trainable_scalar_coordinates": 2688,
                      "wall_seconds_synchronized_including_state_evidence": time.monotonic() - started_wall,
                      "process_cpu_seconds": time.process_time() - started_cpu,
                      "gpu_allocated_bytes": torch.cuda.memory_allocated(0),
                      "gpu_reserved_bytes": torch.cuda.memory_reserved(0),
                      "gpu_peak_allocated_bytes": torch.cuda.max_memory_allocated(0),
                      "gpu_peak_reserved_bytes": torch.cuda.max_memory_reserved(0)}
            self.training_steps.append(record)
            self.files.append("TRAINING.jsonl", {"event": "STEP_COMPLETE", **record})
            del output, grads, norm
            self.memory_check()
        final, final_identity = self.teacher_forward("functional_final", leaves=leaves, logits_identity=True)
        final_loss = float(final.loss)
        del final
        self.edit_attempted = True
        with torch.no_grad():
            for name in self.names:
                params[name].view(-1)[self.indices[name].to("cuda:0")] = leaves[name].detach()
        torch.cuda.synchronize()
        committed, committed_identity = self.teacher_forward("committed_final", logits_identity=True)
        del committed
        require(final_identity == committed_identity, "trained_functional_and_committed_model_differ")
        self.files.append("TRAINING.jsonl", {"event": "TRAINING_COMPLETE",
            "steps": 32, "final_loss": final_loss, "functional_original_matches_base": True,
            "functional_final_matches_committed": True, "final_forward_identity": final_identity,
            "trained_support": list(self.names), "trainable_scalar_coordinates": 2688,
            "original_model_parameter_count_unchanged": True,
            "raw_training_state_bytes": self.training_state_bytes})
        require(self.training_state_bytes == 32 * 6 * 3 * 896 * 4, "training_state_complete_count")
        self.metrics["training"] = {"steps": 32, "lr": 0.01, "final_loss": final_loss,
                                    "initial_loss": self.training_steps[0]["loss_before_update"],
                                    "supervised_tokens_per_step": self.teacher_tokens,
                                    "training_examples_presented": 512,
                                    "hyperparameter_searches": 0, "dev_selection": False}
        optimizer.zero_grad(set_to_none=True)
        del optimizer, leaves

    def evaluate(self, condition, template, split_name, demos=None):
        require(split_name == "test" and demos is None and template in FORMATS, "frozen_zero_shot_test_only")
        self.limits.check()
        torch, tok = self.torch, self.tok
        self.author["set_template"](template)
        rows = self.split[split_name]
        prompts = [self.author["make_prompt"](x, demos) for x, answers in rows]
        require(all(len(p.encode()) <= 4096 for p in prompts), "prompt_utf8_bound")
        returned = []
        tag = condition + "/" + template + "/" + split_name
        for start in range(0, len(prompts), 32):
            self.limits.check()
            batch = prompts[start:start + 32]
            enc = tok(batch, return_tensors="pt", padding=True)
            require(set(enc) == {"input_ids", "attention_mask"}, "tokenizer_model_inputs")
            ids_cpu, mask_cpu = enc["input_ids"], enc["attention_mask"]
            require(ids_cpu.ndim == mask_cpu.ndim == 2 and ids_cpu.shape == mask_cpu.shape and
                    ids_cpu.shape[0] == len(batch) and ids_cpu.shape[1] <= 64, "generation_input_shape")
            require(bool(((mask_cpu == 0) | (mask_cpu == 1)).all()), "generation_binary_mask")
            input_ids, masks = ids_cpu.tolist(), mask_cpu.tolist()
            enc = enc.to("cuda:0")
            self.hook.phase = tag + "/batch" + str(start // 32)
            self.generate_calls_started += 1
            require(self.generate_calls_started <= GENERATION_BATCHES, "generate_call_bound")
            before = self.hook.started
            try:
                with torch.no_grad():
                    generated = self.model.generate(**enc, max_new_tokens=self.max_new, do_sample=False,
                                                    pad_token_id=tok.pad_token_id)
                torch.cuda.synchronize()
            finally:
                self.hook.phase = None
            self.generate_calls_returned += 1
            width = ids_cpu.shape[1]
            require(generated.ndim == 2 and generated.shape[0] == len(batch) and
                    width < generated.shape[1] <= width + self.max_new, "generated_shape")
            require(torch.equal(generated[:, :width], enc["input_ids"]), "generated_prompt_prefix")
            suffix = generated[:, width:].cpu()
            decoded = tok.batch_decode(suffix, skip_special_tokens=True)
            newids = suffix.tolist()
            for j, generation in enumerate(decoded):
                x, answers = rows[start + j]
                norm = self.author["normalize"](generation)
                correct = self.author["is_correct"](generation, answers)
                row = {"condition": condition, "template": template, "split": split_name,
                       "row": start + j, "input": x, "answers": answers, "prompt": batch[j],
                       "input_ids": input_ids[j], "attention_mask": masks[j],
                       "generated_suffix_ids": newids[j], "decoded_raw": generation,
                       "normalized": norm, "correct": correct, "batch_start": start,
                       "forward_first_ordinal": before + 1, "forward_last_ordinal": self.hook.started}
                self.generation_record(row)
                returned.append(row)
        summary = {"rows": len(returned), "correct": sum(x["correct"] for x in returned),
                   "accuracy": sum(x["correct"] for x in returned) / len(returned)}
        self.metrics[tag] = summary
        return returned

    def generation_record(self, record):
        require(self.generation_rows < GENERATION_SEQUENCES, "generation_sequence_bound")
        return super().generation_record(record)

    def current_slices(self):
        params = dict(self.model.named_parameters())
        return {name: params[name].detach().view(-1)[self.indices[name].to("cuda:0")].clone().cpu()
                for name in self.names}

    def apply_subset(self, arm):
        mask = arm.removeprefix("subset_")
        require(len(mask) == 3 and set(mask) <= {"0", "1"}, "fixed_subset_bits")
        self.allowed_names = {name for name, bit in zip(self.names, mask) if bit == "1"}
        params = dict(self.model.named_parameters())
        self.files.append("EDIT.jsonl", {"event": "SUBSET_APPLY_BEGIN", "arm": arm,
            "ordered_bits_gate_up_down": mask, "selected_tensors": sorted(self.allowed_names),
            "declared_scalar_support": 896 * len(self.allowed_names)})
        for name in self.names:
            if name in self.allowed_names:
                self.limits.check()
                self.edit_attempted = True
                # Identical selected-coordinate update syntax to the fixed author patch.
                params[name].data.view(-1)[self.indices[name].to("cuda:0")] += self.delta[name].to("cuda:0")
        self.torch.cuda.synchronize()
        now = self.current_slices()
        for name in self.names:
            expected = self.original[name] + self.delta[name] if name in self.allowed_names else self.original[name]
            require(self.raw_tensor(now[name]) == self.raw_tensor(expected), "subset_actual_f32_words")
        self.files.append("EDIT.jsonl", {"event": "SUBSET_APPLY_RETURN", "arm": arm,
                                         "selected_slice_word_identity_passed": True})

    def record_active_slices(self):
        now = self.current_slices()
        self.save_slices(self.active_arm + "/active", now)
        records = []
        for name in self.names:
            raw, old = self.raw_tensor(now[name]), self.raw_tensor(self.original[name])
            require(bool(self.torch.isfinite(now[name]).all()), "finite_active_slice")
            changed = sum(raw[i:i+4] != old[i:i+4] for i in range(0, len(raw), 4))
            if name not in self.allowed_names:
                require(changed == 0, "unselected_slice_changed")
            delta = now[name].double() - self.original[name].double()
            records.append({"name": name, "allowed": name in self.allowed_names,
                            "changed_stored_f32_words": changed,
                            "actual_delta_l2_f64_diagnostic": float(delta.norm()),
                            "actual_delta_max_abs_f64_diagnostic": float(delta.abs().max())})
        self.metrics[self.active_arm + "/support"] = {
            "declared_scalar_support": 896 * len(self.allowed_names),
            "actual_changed_stored_words": sum(x["changed_stored_f32_words"] for x in records),
            "slices": records, "parameter_count_unchanged": True,
            "delta_norm_is_descriptive_not_a_matching_constraint": True}

    def restore_one_arm(self):
        previous_flag = self.limits.restoring
        self.limits.restoring = True
        record = {"arm": self.active_arm, "attempted": True, "slices_restored": False,
                  "full_parameter_identity_passed": False, "baseline_generation_recheck_passed": False}
        self.arm_restorations.append(record)
        try:
            self.phase(self.active_arm + "/restore_original_words")
            self.files.append("EDIT.jsonl", {"event": "ARM_RESTORE_BEGIN", "arm": self.active_arm})
            params = dict(self.model.named_parameters())
            require(set(self.original) == set(self.names), "complete_original_slice_capture")
            with self.torch.no_grad():
                for name in self.names:
                    params[name].view(-1)[self.indices[name].to("cuda:0")] = self.original[name].to("cuda:0")
            self.torch.cuda.synchronize()
            restored = self.current_slices()
            require(all(self.raw_tensor(restored[n]) == self.raw_tensor(self.original[n]) for n in self.names),
                    "arm_original_slice_byte_mismatch")
            self.save_slices(self.active_arm + "/restored", restored)
            record["slices_restored"] = True
            self.allowed_names = set()
            self.identity_stage = "restored_before_generation_recheck"
            identity = self.parameters("MODEL_STATES.jsonl")
            require(identity == self.before_identity, "arm_full_original_identity")
            record["full_parameter_identity_passed"] = True
            if self.baseline_train_rows is not None:
                rows = self.evaluate("restored_after_" + self.active_arm, "train", "test")
                fields = ["input", "answers", "prompt", "input_ids", "attention_mask",
                          "generated_suffix_ids", "decoded_raw", "normalized", "correct"]
                differences = [{"row": i, "fields": [k for k in fields if a[k] != b[k]]}
                               for i, (a, b) in enumerate(zip(self.baseline_train_rows, rows))
                               if any(a[k] != b[k] for k in fields)]
                record["generation_differences"] = differences
                record["recheck_rows"] = len(rows)
                require(len(rows) == 114 and not differences, "arm_restored_generation_mismatch")
                record["baseline_generation_recheck_passed"] = True
            else:
                record["recheck_not_attempted_reason"] = "complete first baseline was not produced"
            self.files.append("EDIT.jsonl", {"event": "ARM_RESTORE_RETURN", **record})
        except BaseException as error:
            record["exception_type"] = type(error).__name__
            record["exception"] = str(error)
            raise
        finally:
            self.limits.restoring = previous_flag

    def run_measurements(self):
        for arm in ARMS:
            self.limits.check()
            self.memory_check()
            self.active_arm = arm
            self.phase(arm + "/from_original")
            current = self.current_slices()
            require(all(self.raw_tensor(current[n]) == self.raw_tensor(self.original[n]) for n in self.names),
                    "arm_must_start_from_original_slice_words")
            completed = False
            try:
                if arm.startswith("subset_"):
                    self.apply_subset(arm)
                else:
                    self.allowed_names = set(self.names)
                    self.train_same_support()
                self.record_active_slices()
                self.identity_stage = "active_before_quality_measurements"
                self.parameters("MODEL_STATES.jsonl", restored_slices=True)
                if arm == "subset_000":
                    output, self.baseline_teacher_identity = self.teacher_forward("actual_original_baseline",
                                                                                 logits_identity=True)
                    del output
                self.phase(arm + "/four_fixed_formats")
                self.all_generations[arm] = {}
                for template in FORMATS:
                    rows = self.evaluate(arm, template, "test")
                    self.all_generations[arm][template] = rows
                    if arm == "subset_000" and template == "train":
                        self.baseline_train_rows = rows
                if arm in ("subset_000", "subset_111", "adam32_lr001"):
                    self.phase(arm + "/wikitext24")
                    self.perplexity(arm)
                completed = True
            except BaseException as error:
                self.initial_scientific_failure = {"arm": arm, "phase": self.limits.phase,
                    "exception_type": type(error).__name__, "exception": str(error),
                    "traceback": traceback.format_exc()}
                raise
            finally:
                self.restore_one_arm()
            if completed:
                self.arms_completed.append(arm)
            self.active_arm = None
        self.edit_complete = True
        self.build_comparisons()

    def build_comparisons(self):
        comparisons, factorial = {}, {}
        for template in FORMATS:
            base = self.all_generations["subset_000"][template]
            per_arm = {}
            for arm in ARMS:
                rows = self.all_generations[arm][template]
                require(len(rows) == 114 and all(a["input"] == b["input"] and a["answers"] == b["answers"]
                                               for a, b in zip(base, rows)), "paired_evaluation_rows")
                per_arm[arm] = {"correct": sum(r["correct"] for r in rows), "rows": 114,
                    "gain_vs_base_rows": [i for i, (a, b) in enumerate(zip(base, rows)) if not a["correct"] and b["correct"]],
                    "regression_vs_base_rows": [i for i, (a, b) in enumerate(zip(base, rows)) if a["correct"] and not b["correct"]],
                    "normalized_output_agreement_with_base": sum(a["normalized"] == b["normalized"] for a, b in zip(base, rows))}
            comparisons[template] = per_arm
            row_values = [[int(self.all_generations[f"subset_{mask:03b}"][template][i]["correct"])
                           for mask in range(8)] for i in range(114)]
            differences = {}
            for mask in range(1, 8):
                selected = [subset for subset in range(8) if subset & mask == subset]
                values = [sum((-1)**(mask.bit_count() - subset.bit_count()) * row[subset]
                              for subset in selected) for row in row_values]
                differences[f"{mask:03b}"] = {"per_row_integer_difference": values,
                    "count_numerator": sum(values), "accuracy_denominator": 114}
            require(per_arm["subset_000"]["correct"] + sum(d["count_numerator"] for d in differences.values())
                    == per_arm["subset_111"]["correct"], "factorial_reconstruction")
            factorial[template] = {"ordered_bits": "gate,up,down",
                "definition": "sum_{T subset S} (-1)^(|S|-|T|) correctness(T)",
                "scope": "fixed exposed sample finite differences, not a population causal effect or circuit proof",
                "differences": differences}
        self.metrics["paired_formats"] = comparisons
        self.metrics["eight_subset_finite_differences"] = factorial
        self.metrics["original_editor_cost_not_replayed"] = {k: self.run_record[k] for k in
            ("editor_model", "passes_budget", "passes_used", "turns", "seconds", "usage", "cost_estimate_usd")}
        self.metrics["total_discovery_cost_matched"] = False

    def restore(self):
        self.limits.restoring = True
        self.phase("final_original_identity_and_evidence")
        if self.model is None or self.before_identity is None:
            self.restoration["not_applicable_reason"] = "model or initial identity did not complete"
            return
        self.restoration["attempted"] = True
        if self.original and set(self.original) == set(getattr(self, "names", [])):
            current = self.current_slices()
            if not all(self.raw_tensor(current[n]) == self.raw_tensor(self.original[n]) for n in self.names):
                params = dict(self.model.named_parameters())
                with self.torch.no_grad():
                    for name in self.names:
                        params[name].view(-1)[self.indices[name].to("cuda:0")] = self.original[name].to("cuda:0")
                self.torch.cuda.synchronize()
                current = self.current_slices()
                self.save_slices("final_emergency_original_putback", current)
                self.restoration["additional_final_putback_needed"] = True
            require(all(self.raw_tensor(current[n]) == self.raw_tensor(self.original[n]) for n in self.names),
                    "final_original_slice_words")
            self.restoration["slices_restored"] = True
        else:
            require(not self.edit_attempted, "mutation_without_complete_original_capture")
            self.restoration["slice_restore_not_applicable_reason"] = "no edit attempted before complete capture"
        self.allowed_names = set()
        final = self.parameters("MODEL_FINAL.json")
        require(final == self.before_identity, "final_full_parameter_identity")
        self.restoration["full_parameter_identity_passed"] = True
        self.restoration["baseline_generation_recheck_passed"] = bool(
            len(self.arm_restorations) == 9 and
            all(r["slices_restored"] and r["full_parameter_identity_passed"] and
                r["baseline_generation_recheck_passed"] for r in self.arm_restorations))

    def validate_frozen_contract(self):
        protocol = self.config["protocol"]
        require(protocol["schema"] == "same-support-eight-subset-one-fixed-gradient-v1",
                "comparison_protocol_schema")
        require(protocol["schedule"]["arms"] == list(ARMS) and
                protocol["templates"] == list(FORMATS), "fixed_comparison_schedule")
        require(protocol["counts"]["target_root_forward_upper_bound"] == TARGET_FORWARDS_MAX and
                protocol["counts"]["generation_sequences"] == GENERATION_SEQUENCES and
                protocol["counts"]["generate_batches"] == GENERATION_BATCHES and
                protocol["counts"]["teacher_root_forwards"] == TEACHER_FORWARDS,
                "explicit_new_budget_must_match_source")
        require(protocol["training"]["steps"] == 32 and protocol["training"]["lr"] == 0.01 and
                protocol["training"]["clip_global_l2_norm"] == 1.0 and
                protocol["training"]["trainable_scalar_coordinates"] == 2688,
                "frozen_training_recipe")
        require(len(self.config["artifacts"]) == len(set(self.config["artifacts"])) == 32,
                "fixed_32_artifact_interface")

    def execute(self):
        success = False
        self.files.json("PROTOCOL.json", self.config["protocol"])
        try:
            self.validate_frozen_contract()
            self.prepare()
            self.load()
            self.run_measurements()
            success = True
        except BaseException as error:
            self.failure = {"phase": self.limits.phase, "exception_type": type(error).__name__,
                            "exception": str(error), "traceback": traceback.format_exc(),
                            "before_arm_restoration": getattr(self, "initial_scientific_failure", None)}
        finally:
            try:
                self.restore()
            except BaseException as error:
                success = False
                self.restoration["exception_type"] = type(error).__name__
                self.restoration["exception"] = str(error)
                self.restoration["traceback"] = traceback.format_exc()
            try:
                if self.model is not None:
                    prior_paths = [r["path"] for r in getattr(self, "modules_before", {}).get("files", [])]
                    after = module_manifest(self.limits, prior_paths=prior_paths)
                    if hasattr(self, "modules_before"):
                        old = {x["path"]: x for x in self.modules_before["files"]}
                        new = {x["path"]: x for x in after["files"]}
                        require(all(path in new and new[path] == value for path, value in old.items()),
                                "loaded_runtime_file_changed")
                    self.files.json("MODULES_AFTER.json", after)
                if self.hook is not None:
                    self.hook.pre_handle.remove()
                    self.hook.post_handle.remove()
            except BaseException as error:
                success = False
                if self.failure is None:
                    self.failure = {"phase": "ending_runtime_identity", "exception_type": type(error).__name__,
                                    "exception": str(error)}
            success = bool(success and self.failure is None and self.restoration["slices_restored"] and
                           self.restoration["full_parameter_identity_passed"] and
                           self.restoration["baseline_generation_recheck_passed"])
            if success:
                try:
                    self.memory_check(force=True)
                    require(self.arms_completed == list(ARMS), "all_nine_fixed_arms_completed")
                    require(self.generation_rows == 5130 and
                            self.generate_calls_started == self.generate_calls_returned == 180,
                            "complete_generation_counts")
                    require(self.ppl_calls == 72 and
                            self.teacher_forwards_started == self.teacher_forwards_returned == 36,
                            "complete_ppl_teacher_counts")
                    require(self.backward_started == self.backward_returned ==
                            self.optimizer_started == self.optimizer_returned == 32,
                            "complete_fixed_training_counts")
                    require(self.hook.started == self.hook.returned and self.hook.no_output == 0 and
                            self.hook.pending is None and self.hook.started <= 180 * 8 + 72 + 36,
                            "complete_target_forward_counts")
                    require(self.full_hash_passes_started == self.full_hash_passes_returned == 20,
                            "complete_full_parameter_hash_passes")
                    require(len(self.raw_edit) == 20 * 3 * 896 * 4 and
                            self.training_state_bytes == 32 * 6 * 3 * 896 * 4,
                            "complete_raw_state_word_counts")
                except BaseException as error:
                    success = False
                    self.failure = {"phase": "ending_count_gate", "exception_type": type(error).__name__,
                                    "exception": str(error)}
            if self.phase_active is not None:
                row = self.phase_active
                row["wall_seconds"] = time.monotonic() - row.pop("start_wall")
                row["cpu_seconds"] = time.process_time() - row.pop("start_cpu")
                self.phase_times.append(row)
                self.phase_active = None
            operations = {} if self.hook is None else self.hook.counts()
            operations.update({"generate_calls_started": self.generate_calls_started,
                "generate_calls_returned": self.generate_calls_returned,
                "generation_sequences_durably_saved": self.generation_rows,
                "ppl_windows_returned": self.ppl_calls,
                "teacher_forwards_started": self.teacher_forwards_started,
                "teacher_forwards_returned": self.teacher_forwards_returned,
                "target_backward_started": self.backward_started,
                "target_backward_returned": self.backward_returned,
                "target_optimizer_started": self.optimizer_started,
                "target_optimizer_returned": self.optimizer_returned,
                "full_parameter_hash_passes_started": self.full_hash_passes_started,
                "full_parameter_hash_passes_returned": self.full_hash_passes_returned,
                "training_additional_tokenizer_calls": self.training_tokenizer_calls,
                "toy_probe": self.toy_probe, "toy_operation_counts": self.toy_counts, **self.load_counts,
                "new_editor_calls": 0, "new_patch_searches": 0, "hyperparameter_searches": 0,
                "automatic_model_or_batch_retries": 0})
            costs = {"worker_wall_seconds": time.monotonic() - self.started_wall,
                "worker_own_cpu_seconds": time.process_time() - self.started_cpu,
                "worker_maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "stages": self.phase_times, "operations": operations,
                "downloads": None if self.fetcher is None else {"attempts": self.fetcher.attempts,
                    "completed": self.fetcher.completed, "completed_bytes": self.fetcher.bytes},
                "CPU_and_time_scope": ("host CPU excludes GPU; wall includes original checkpoint download/load, "
                    "materialization, inference, true backward/optimizer, evidence writes and identity/rollback checks"),
                "memory_bound_scope": "cooperative observed peak gates; no cgroup/RLIMIT_AS or instantaneous GPU cap",
                "author_search_cost_is_separate_and_not_replayed": True}
            if self.torch is not None and self.torch.cuda.is_initialized():
                costs["gpu_peak_allocated_bytes"] = self.torch.cuda.max_memory_allocated(0)
                costs["gpu_peak_reserved_bytes"] = self.torch.cuda.max_memory_reserved(0)
            self.edit_record["original_indices"] = {n: idx.tolist() for n, idx in self.indices.items()}
            result = {"schema": "same-support-eight-subset-one-fixed-gradient-result-v1",
                "scientific_key": self.config["key"], "overall_passed": success,
                "status": "FIXED_COMPARISON_COMPLETED" if success else "FAILED_PREFIX_RETAINED",
                "scope": ("real pinned Qwen, eight fixed public patch subsets and one fixed same-support training arm; "
                    "already-exposed evaluation, no blind discovery or total-search-cost match"),
                "arms_requested": list(ARMS), "arms_completed": self.arms_completed,
                "metrics": self.metrics, "operations": operations, "restoration": self.restoration,
                "failure": self.failure, "model_parameter_count_or_architecture_changed": False,
                "temporary_training_leaf_coordinates": 2688,
                "quality_improvement_or_author_metric_match_is_not_execution_acceptance": True}
            self.files.append("EDIT.jsonl", {"event": "FINAL_MANIFEST", **self.edit_record})
            self.files.append("WIKITEXT.jsonl", {"event": "FINAL_COUNTS", "returned_windows": len(self.wiki["windows"])})
            self.files.json("RESTORATION.json", self.restoration)
            self.files.json("RUNTIME.json", self.runtime)
            self.files.json("FAILURE.json", self.failure)
            self.files.json("COSTS.json", costs)
            self.files.json("RESULT.json", result)
        return 0 if success else 2


def main():
    require(len(sys.argv) == 4, "worker_argv")
    config_path, output, work = map(Path, sys.argv[1:])
    config = json.loads(config_path.read_bytes())
    require(set(config["worker_sources"]) == {
        "public_support.py", "icl_replay_base.py", "sparse_support.py", "icl_replay_worker.py"},
        "exact_comparison_source_closure")
    for name in config["worker_sources"]:
        require(sha_file(Path(__file__).parent / name) == config["worker_sources"][name], "worker_source_identity")
    return SparseComparison(config, output, work).execute()


if __name__ == "__main__":
    raise SystemExit(main())
