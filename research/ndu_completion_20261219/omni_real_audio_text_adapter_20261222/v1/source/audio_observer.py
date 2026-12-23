"""SOURCE ONLY: bounded observations of the unchanged audio and Dream calls."""
import math
import time
from audio_input import need

LINEAR_CAP, CONV_CAP, BODY_CAP = 1858, 70, 8


class AudioObserver:
    def __init__(self, model, torch, installer, deadline, report):
        self.model, self.torch, self.installer = model, torch, installer
        self.deadline, self.report = deadline, report
        self.handles, self.pending, self.events = [], {}, []
        self.linear, self.conv, self.body, self.core = [], [], [], []
        self.original = model.forward_dream
        self.had_instance_method = "forward_dream" in vars(model)
        self.prior_instance_method = vars(model).get("forward_dream")
        self.audio_tokens = None
        self.counts = {"frontend": 0, "audio_encoder": 0, "audio_projection": 0, "lm_head": 0}

    def admit(self):
        need(self.installer.ready and time.monotonic() < self.deadline,
             "ready_audio_call_before_deadline")
        need(not self.torch.is_grad_enabled(), "all_audio_calls_without_autograd")

    def enter(self):
        torch = self.torch
        for name, module in self.model.named_modules():
            kind = "linear" if isinstance(module, torch.nn.Linear) else (
                   "conv1d" if isinstance(module, torch.nn.Conv1d) else None)
            if kind is None:
                continue
            def before(layer, args, layer_name=name, layer_kind=kind):
                self.admit()
                rows = self.linear if layer_kind == "linear" else self.conv
                need(len(rows) < (LINEAR_CAP if layer_kind == "linear" else CONV_CAP),
                     "fixed_neural_operator_call_cap")
                shape = list(args[0].shape)
                need(1 <= len(shape) <= 4 and all(type(d) is int and 0 < d <= 176264 for d in shape)
                     and len(layer_name) <= 128, "bounded_operator_shape")
                row = {"name": layer_name, "class": type(layer).__name__, "input_shape": shape,
                       "completed": False, "kind": layer_kind}
                rows.append(row)
                need(id(layer) not in self.pending, "no_recursive_operator_observation")
                self.pending[id(layer)] = row
            def after(layer, args, output):
                row = self.pending.pop(id(layer))
                out = list(output.shape)
                row["output_shape"] = out
                if row["kind"] == "linear":
                    need(row["input_shape"][-1] == layer.in_features and
                         out == row["input_shape"][:-1] + [layer.out_features], "actual_linear_shape")
                    row["macs"] = math.prod(row["input_shape"][:-1]) * layer.in_features * layer.out_features
                else:
                    need(len(out) == 3 and out[1] == layer.out_channels, "actual_conv1d_shape")
                    row["macs"] = math.prod(out) * (layer.in_channels // layer.groups) * layer.kernel_size[0]
                need(0 < row["macs"] < 10**13, "bounded_operator_macs")
                row["completed"] = True
            self.handles.extend((module.register_forward_pre_hook(before), module.register_forward_hook(after)))
        front = self.model.model.audio_model.kwargs["frontend"]
        core = ((front, "frontend", 1), (self.model.model.audio_model, "audio_encoder", 1),
                (self.model.model.audio_projection, "audio_projection", 1), (self.model.lm_head, "lm_head", 8))
        for module, label, cap in core:
            def before(layer, args, key=label, maximum=cap):
                self.admit()
                need(self.counts[key] < maximum, "fixed_" + key + "_call_cap")
                self.counts[key] += 1
                self.core.append({"kind": key, "index": self.counts[key] - 1,
                                  "completed": False, "started_ns": time.monotonic_ns()})
            def after(layer, args, output, key=label):
                row = next(r for r in reversed(self.core) if r["kind"] == key and not r["completed"])
                if key == "audio_encoder":
                    values, lengths = output
                    need(list(values.shape) == [1, self.audio_tokens, 512] and
                         list(lengths.shape) == [1] and int(lengths[0]) == self.audio_tokens and
                         torch.isfinite(values).all().item(), "real_audio_encoder_output")
                    row["output_shape"] = list(values.shape)
                elif key == "audio_projection":
                    need(list(output.shape) == [1, self.audio_tokens, 3584] and
                         torch.isfinite(output).all().item(), "real_audio_projection_output")
                    row["output_shape"] = list(output.shape)
                row.update(completed=True, host_wall_ns=time.monotonic_ns() - row["started_ns"])
            self.handles.extend((module.register_forward_pre_hook(before), module.register_forward_hook(after)))
        self.model.forward_dream = self.call
        return self

    def call(self, *args, **kwargs):
        self.admit()
        value = kwargs.get("inputs_embeds")
        need(value is not None and value.ndim == 3 and value.shape[0] == 1 and
             32 < value.shape[1] <= 160 and value.shape[2] == 3584 and
             len(self.body) < BODY_CAP, "actual_full_audio_conditioned_canvas")
        row = {"index": len(self.body), "shape": list(value.shape),
               "linear_begin": len(self.linear), "completed": False}
        self.body.append(row)
        begin, end = self.torch.cuda.Event(enable_timing=True), self.torch.cuda.Event(enable_timing=True)
        begin.record()
        started = time.monotonic_ns()
        output = self.original(*args, **kwargs)
        row["host_dispatch_ns"] = time.monotonic_ns() - started
        end.record()
        self.events.append((row, begin, end))
        need(list(output.logits.shape) == [1, value.shape[1], 176264] and
             self.torch.isfinite(output.logits).all().item(), "actual_finite_audio_conditioned_logits")
        need(len(self.linear) - row["linear_begin"] == 197, "original_197_decoder_linears")
        row.update(completed=True, linear_end=len(self.linear))
        self.admit()
        return output

    def finish(self):
        self.torch.cuda.synchronize()
        for row, begin, end in self.events:
            row["cuda_forward_ms"] = begin.elapsed_time(end)
        need(self.counts["frontend"] == self.counts["audio_encoder"] ==
             self.counts["audio_projection"] == 1 and
             self.counts["lm_head"] == len(self.body) and 1 <= len(self.body) <= BODY_CAP and
             len(self.linear) == 282 + 197 * len(self.body) and len(self.conv) == 70 and
             not self.pending and all(x["completed"] for x in self.core + self.linear + self.conv + self.body),
             "complete_observed_audio_request")
        self.admit()

    def close(self):
        errors = []
        try:
            if self.had_instance_method:
                self.model.forward_dream = self.prior_instance_method
            elif "forward_dream" in vars(self.model):
                delattr(self.model, "forward_dream")
        except BaseException as error:
            errors.append({"action": "restore_method", "type": type(error).__name__, "message": str(error)})
        for handle in self.handles:
            try:
                handle.remove()
            except BaseException as error:
                errors.append({"action": "remove_hook", "type": type(error).__name__, "message": str(error)})
        self.handles.clear()
        self.report.update(linear_calls=self.linear, conv1d_calls=self.conv, core_calls=self.core,
                           backbone_calls=self.body, call_counts=dict(self.counts),
                           completed_linear_macs=sum(x.get("macs", 0) for x in self.linear if x["completed"]),
                           completed_conv1d_macs=sum(x.get("macs", 0) for x in self.conv if x["completed"]),
                           incomplete_operator_calls=sum(not x["completed"] for x in self.linear + self.conv),
                           cleanup_errors=errors)
        need(not errors, "audio_observer_cleanup")
