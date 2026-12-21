"""Actual full-vocabulary observations, explicit field routing and free rollout."""
import time
import numpy as np
from evidence import array_record, exact_words, panel_metrics, path_metrics, parent_statistics, compact_actual, save_npz


class FieldTiming:
    def __init__(self):
        self.wall_seconds = self.cpu_seconds = 0.0
        self.calls_started = self.calls_completed = self.failed_calls = 0
        self.rows_started = self.rows_completed = 0
        self.failure_arrays = {}

    def apply(self, field, hidden, old):
        wall, cpu = time.monotonic(), time.process_time()
        self.calls_started += 1
        self.rows_started += len(hidden)
        new = None
        try:
            new, info = field.apply(hidden, old)
            if new.dtype != np.float32 or not np.isfinite(new).all():
                raise FloatingPointError("field produced a nonfinite F32 logit")
            self.calls_completed += 1
            self.rows_completed += len(hidden)
            return new, info
        except Exception:
            self.failed_calls += 1
            self.failure_arrays = {"hidden": hidden.copy(), "parent_logits": old.copy()}
            if new is not None:
                self.failure_arrays["candidate_logits"] = new.copy()
            raise
        finally:
            self.wall_seconds += time.monotonic()-wall
            self.cpu_seconds += time.process_time()-cpu

    def record(self):
        return dict({k: v for k, v in vars(self).items() if k != "failure_arrays"},
            scope="Includes all gate distances, dot products, correction and writes, including failed calls; zero activation is not zero computation")


def save_observation(out, name, hidden, old, new, labels, writable, field, info, extra=None):
    arrays, parent = parent_statistics(hidden, old, labels, writable)
    compact, reconstruction = compact_actual(old, new, writable)
    if not reconstruction["exact_reconstruction"] or "writable_logits" not in compact:
        failure = {"hidden": hidden, "parent_logits": old, "candidate_logits": new,
                   "labels": labels, "writable": writable}
        if extra:
            failure.update(extra)
        save_npz(out, name+"_FAILURE_FULL.npz", failure, 128*1024**2)
        raise ValueError("unselected full-vocabulary output changed; full failure arrays retained")
    arrays["candidate_selected_logits"] = compact["writable_logits"]
    arrays["active"] = info["active"].astype(np.uint8)
    arrays["gates"] = info["gates"]
    arrays["corrections"] = info["correction"]
    arrays["distance2"] = info["distances2"]
    if extra:
        arrays.update(extra)
    zero = ~info["active"].any(axis=1)
    metrics = panel_metrics(old, new, labels)
    change = new[:, writable].astype(np.float64)-old[:, writable].astype(np.float64)
    metrics.update({"parent": parent, "reconstruction": reconstruction,
        "active_rows": int(np.count_nonzero(~zero)),
        "active_cells": int(np.count_nonzero(info["active"])),
        "zero_gate_rows": int(np.count_nonzero(zero)),
        "zero_gate_bitwise_equal": exact_words(old[zero], new[zero]),
        "risk_half_mean_squared_logit_change": float(np.sum(change*change)/(2*len(old))),
        "minimum_distance2_over_radius2": float(np.min(info["distances2"]/field.radii2[None, :])),
        "arrays": save_npz(out, name+".npz", arrays, 128*1024**2)})
    return metrics


def field_panel(runtime, field, timer, contexts):
    hidden, old = runtime.panel(contexts)
    # Head evaluation was one complete forward per original batch. No subgroup re-evaluation.
    new, info = timer.apply(field, hidden, old)
    return hidden, old, new, info


def free_greedy(runtime, prompt, field, timer, max_steps=33, eos=0):
    # This function receives no target sequence and cannot stop on target mismatch.
    generated, prefixes, hidden_rows, old_rows, new_rows, infos = [], [], [], [], [], []
    try:
        for _ in range(max_steps):
            prefix = np.r_[prompt, np.asarray(generated, dtype=np.int64)]
            hidden, old = runtime.observation(prefix)
            if field is None:
                new = old
            else:
                new, info = timer.apply(field, hidden, old)
                infos.append(info)
            token = int(np.argmax(new[0]))
            prefixes.append(prefix.copy())
            hidden_rows.append(hidden)
            old_rows.append(old)
            new_rows.append(new)
            generated.append(token)
            if token == eos:
                break
    except Exception:
        partial = {"rollout_generated": np.asarray(generated, dtype=np.int64),
                   "rollout_attempted_prefix": prefix.copy()}
        if prefixes:
            partial.update({
                "rollout_prefix_flat": np.concatenate(prefixes),
                "rollout_prefix_offsets": np.r_[0, np.cumsum([len(v) for v in prefixes])].astype(np.int64),
                "rollout_hidden": np.concatenate(hidden_rows),
                "rollout_parent_logits": np.concatenate(old_rows),
                "rollout_candidate_logits": np.concatenate(new_rows)})
        runtime.rollout_partial_arrays = partial
        runtime.rollout_failure_trace = {
            "field_enabled": field is not None, "completed_steps": len(generated),
            "maximum_steps": max_steps, "stopped_on": "exception",
            "target_read_during_generation": False}
        raise
    offsets = np.r_[0, np.cumsum([len(v) for v in prefixes])].astype(np.int64)
    return (np.concatenate(hidden_rows), np.concatenate(old_rows), np.concatenate(new_rows),
        np.asarray(generated, dtype=np.int64),
        {"prefix_flat": np.concatenate(prefixes), "prefix_offsets": offsets},
        {"stopped_on": "eos" if generated[-1] == eos else "maximum_steps",
         "maximum_steps": max_steps, "steps": len(generated),
         "used_edited_argmax_as_next_input": field is not None,
         "target_read_during_generation": False},
        None if field is None else {k: np.concatenate([i[k] for i in infos]) for k in infos[0]})


def routing_snapshot(runtime):
    model, torch = runtime.model, runtime.torch
    hook_names = ("_forward_hooks", "_forward_pre_hooks", "_backward_hooks",
        "_backward_pre_hooks", "_forward_hooks_with_kwargs", "_forward_hooks_always_called",
        "_forward_pre_hooks_with_kwargs")
    result = {"modules": {}, "tensors": {}, "global_hooks": {}}
    for name, module in model.named_modules():
        fn = getattr(module.forward, "__func__", module.forward)
        result["modules"][name] = (id(module), id(fn), type(module).__module__,
            type(module).__qualname__, module.training,
            tuple((k, tuple((key, id(v)) for key, v in getattr(module, k, {}).items()))
                  for k in hook_names))
    for kind, values in (("parameter", model.named_parameters()), ("buffer", model.named_buffers())):
        for name, value in values:
            result["tensors"][kind+"/"+name] = (id(value), value.data_ptr(),
                str(value.dtype), tuple(value.shape), value.requires_grad, value.grad is None)
    for name in ("_global_forward_hooks", "_global_forward_pre_hooks", "_global_backward_hooks",
                 "_global_backward_pre_hooks", "_global_forward_hooks_always_called"):
        mapping = getattr(torch.nn.modules.module, name, {})
        result["global_hooks"][name] = tuple((k, id(v)) for k, v in mapping.items())
    return result


def routing_summary(before, after):
    return {"module_count": len(before["modules"]), "tensor_count": len(before["tensors"]),
        "module_identity_forward_function_hooks_and_training_unchanged": before["modules"] == after["modules"],
        "tensor_identity_pointer_gradient_metadata_unchanged": before["tensors"] == after["tensors"],
        "global_hooks_unchanged": before["global_hooks"] == after["global_hooks"],
        "all_equal": before == after, "hooks_installed_by_this_runner": 0,
        "routing": "Explicit frozen backbone and original whole-batch head -> local field -> actual next-token prefix"}
