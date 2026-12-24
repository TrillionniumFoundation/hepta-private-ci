"""Same finite reference graph; two returned parameter blocks, no parameter update."""
import hashlib
import time
import torch
from e96_arithmetic import need
from forward_ledger import finite, raw
from reference_graph import ReferenceLedger, flat_pixel_errors, MOMENTS, FORWARD_MACS

PARAMETERS = ("theta.image_refiner__2__bias", "theta.image_refiner__0__bias")


class HiddenLedger(ReferenceLedger):
    def __init__(self, model, checkpoint, tag):
        super().__init__(model, checkpoint, tag)
        self.hidden = None
        self.hidden_source = None

    def call(self, kind, name, value, weight, bias, operation):
        output = super().call(kind, name, value, weight, bias, operation)
        if kind == "generator" and name == "image_refiner.2" and tuple(value.shape) == (1, 10, 32):
            need(self.hidden is None and len(self.calls) == 8, "unique_I_hidden_reference_call")
            observed = value.detach().contiguous().clone()
            finite(observed, "I_hidden_tanh")
            need(((observed >= -1) & (observed <= 1)).all(), "I_hidden_tanh_range")
            digest = hashlib.sha256(raw(observed)).hexdigest()
            need(digest == self.calls[-1]["input_sha256"], "same_actual_I_hidden_input")
            self.hidden = observed
            self.hidden_source = dict(call_index=7, shape=[1, 10, 32], sha256=digest,
                bytes=2560, scope="Original-model reference batch; not claimed old row-wise hidden.")
            self.checkpoint()
        return output


def reference_row(model, inputs, target, label, parameters, checkpoint, tag, record):
    record.update(schema="hepta.e96.reference-row.v1", tag=dict(tag), completed=False,
                  reverse_calls=[], observer_created=False, observer_restored=None)
    wall, cpu, ledger = time.perf_counter_ns(), time.process_time_ns(), None
    try:
        checkpoint()
        finite(inputs, "reference_input")
        finite(target, "reference_target")
        need(tuple(inputs.shape) == (1, 128) and tuple(target.shape) == (1, 64)
             and ((target >= 0) & (target <= 1)).all(), "reference_input_target")
        need(isinstance(label, torch.Tensor) and label.device.type == "cpu"
             and label.dtype == torch.int64 and tuple(label.shape) == (1,)
             and ((label >= 0) & (label < 10)).all(), "reference_label")
        need(type(parameters) is tuple and len(parameters) == 2
             and parameters[0] is model.theta["image_refiner__2__bias"]
             and parameters[1] is model.theta["image_refiner__0__bias"]
             and tuple(parameters[0].shape) == (64,) and tuple(parameters[1].shape) == (32,)
             and torch.is_grad_enabled() and not torch.is_inference_mode_enabled()
             and not model.training and all(p.requires_grad and p.grad is None for p in parameters)
             and all(p.requires_grad == (name in PARAMETERS) and p.grad is None
                     for name, p in model.named_parameters()), "two_exact_reverse_parameters")
        record["input_sha256"] = hashlib.sha256(raw(inputs)).hexdigest()
        ledger = HiddenLedger(model, checkpoint, tag)
        record["observer_created"] = True
        ledger.install()
        tree = model.tree(inputs)
        actions = [ledger.actor(tree[name], name, legal)[1]
                   for name, legal in (("x0", [1, 1, 1]), ("xt", [1, 0, 1]), ("xi", [1, 1, 0]))]
        mass = model.terminal_mass(tree, actions)
        finite(mass, "full_reference_mass")
        need(tuple(mass.shape) == (1, 320) and (mass >= 0).all() and mass.sum() > 0,
             "full_reference_mass_domain")
        probability = mass / mass.sum(-1, keepdim=True)
        quality, pixel = model.flat_rewards(tree, target, label), flat_pixel_errors(tree, target)
        for name, value in (("quality", quality), ("pixel", pixel)):
            finite(value, "full_reference_" + name)
            need(tuple(value.shape) == (1, 320) and ((value >= 0) & (value <= 1)).all(),
                 "full_reference_leaf_range")
        need(tuple(model.costs.shape) == (320,), "fixed_full_leaf_costs")
        reward = quality - 5e-6 * model.costs
        moments = ((probability * torch.exp(-5 * reward)).sum(),
                   (probability * quality).sum(), (probability * pixel).sum())
        values, gradients = {}, {}
        for index, (name, value) in enumerate(zip(MOMENTS, moments)):
            checkpoint()
            finite(value, "reference_scalar:" + name)
            need(value.ndim == 0 and value.requires_grad, "live_reference_scalar")
            call = dict(name=name, operation_returned=False, validated=False,
                        retain_graph=index < 2, create_graph=False, allow_unused=False)
            record["reverse_calls"].append(call)
            call_wall, call_cpu = time.perf_counter_ns(), time.process_time_ns()
            try:
                old, new = torch.autograd.grad(value, parameters, retain_graph=index < 2,
                                               create_graph=False, allow_unused=False)
                call["operation_returned"] = True
                finite(old, "old_64_gradient")
                finite(new, "new_32_gradient")
                need(tuple(old.shape) == (64,) and tuple(new.shape) == (32,), "two_returned_blocks")
                values[name] = float(value.detach())
                gradients[name] = old.detach().tolist() + new.detach().tolist()
                call.update(value_hex=values[name].hex(),
                    old_gradient_sha256=hashlib.sha256(raw(old)).hexdigest(),
                    new_gradient_sha256=hashlib.sha256(raw(new)).hexdigest())
                checkpoint()
                call["validated"] = True
            except BaseException as error:
                call.update(error_type=type(error).__name__, error=str(error))
                raise
            finally:
                call.update(wall_ns=time.perf_counter_ns()-call_wall, cpu_ns=time.process_time_ns()-call_cpu)

        need(len(ledger.calls) == 15 and ledger.attempted_macs == ledger.returned_macs == FORWARD_MACS
             and all(row["returned"] for row in ledger.calls) and ledger.hidden is not None,
             "complete_reference_forward_and_hidden")
        hidden = ledger.hidden.detach().numpy().reshape(10, 32).copy()
        record.update(raw_mass_sum_hex=float(mass.detach().sum()).hex(), floating_normalization=True,
            moment_values_hex={k:v.hex() for k,v in values.items()},
            gradient_values_hex={k:[v.hex() for v in g] for k,g in gradients.items()},
            hidden_source=ledger.hidden_source, hidden_hex=[[float(v).hex() for v in row] for row in hidden],
            completed=True, backward_macs=None,
            backward_cost_scope="Three new actual reverse API calls over 96 coordinates; measured time, no MAC estimate.")
        arrays = {name:value.detach().contiguous().numpy().copy() for name,value in
                  (("probability",probability),("quality",quality),("pixel",pixel),("reward",reward))}
        return values, gradients, arrays, hidden
    except BaseException as error:
        record.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        try:
            if ledger is not None:
                ledger.restore()
        finally:
            if ledger is not None:
                record["forward"] = ledger.report()
                record["observer_restored"] = ledger.restore_observed
                record["hidden_source"] = ledger.hidden_source
            record.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
