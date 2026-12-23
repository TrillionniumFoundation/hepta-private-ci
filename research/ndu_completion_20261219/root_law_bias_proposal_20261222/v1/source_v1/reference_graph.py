"""Actual original tree/actor graph; three floating reverse passes, not an integer-q+ derivative."""
import hashlib
import math
import time
import torch
from forward_ledger import Ledger, LAYERS, finite, need, raw

FORWARD_MACS = 646432
SEQUENCE = (
    ("generator", "encoder.0", 1), ("generator", "encoder.2", 1),
    ("generator", "text_head", 1), ("generator", "image_head", 1),
    ("generator", "text_refiner.0", 10), ("generator", "text_refiner.2", 10),
    ("generator", "image_refiner.0", 10), ("generator", "image_refiner.2", 10),
    ("generator", "text_refiner.0", 10), ("generator", "text_refiner.2", 10),
    ("generator", "image_refiner.0", 100), ("generator", "image_refiner.2", 100),
    ("actor", "x0", 10), ("actor", "xt", 100), ("actor", "xi", 10))
MOMENTS = ("moment", "quality", "pixel_error")


class ReferenceLedger(Ledger):
    def __init__(self, model, checkpoint, tag):
        super().__init__(model, checkpoint, 680992, tag)
        self.limit = FORWARD_MACS

    def call(self, kind, name, value, weight, bias, operation):
        self.checkpoint()
        for label, tensor in (("input", value), ("weight", weight), ("bias", bias)):
            finite(tensor, name + ":" + label)
        rows = math.prod(value.shape[:-1])
        need(len(self.calls) < len(SEQUENCE)
             and (kind, name, rows) == SEQUENCE[len(self.calls)], "fixed_reference_layer_order")
        width, height = (96, 3) if kind == "actor" else LAYERS[name]
        expected = (width, height) if kind == "actor" else (height, width)
        need(tuple(weight.shape) == expected and tuple(bias.shape) == (height,)
             and value.ndim in (2, 3, 4) and value.shape[0] == 1 and value.shape[-1] == width,
             "reference_dense_shape")
        macs = rows * width * height
        need(self.attempted_macs + macs <= self.limit, "reference_forward_cap")
        record = dict(index=len(self.calls), tag=dict(self.tag), kind=kind, name=name,
            input_shape=list(value.shape), weight_shape=list(weight.shape), bias_shape=list(bias.shape),
            input_sha256=hashlib.sha256(raw(value)).hexdigest(), rows=rows, macs=macs,
            operation_returned=False, returned=False, cumulative_before=self.attempted_macs)
        self.calls.append(record)
        self.attempted_macs += macs
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            output = operation()
            record["operation_returned"] = True
            self.returned_macs += macs
            finite(output, name + ":output")
            need(tuple(output.shape) == (*value.shape[:-1], height), "reference_dense_return_shape")
            record.update(output_shape=list(output.shape), output_sha256=hashlib.sha256(raw(output)).hexdigest())
            self.checkpoint()
            record["returned"] = True
            return output
        except BaseException as error:
            record.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            record.update(cumulative_after=self.attempted_macs,
                          wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)


def flat_pixel_errors(tree, target):
    def error(image):
        clean = target.reshape((1,) + (1,) * (image.ndim - 2) + (64,))
        weights = 1.0 + 3.0 * clean
        return ((image - clean).square() * weights).sum(-1) / weights.sum(-1)
    base = error(tree["image0"])
    refined = error(tree["image_i"])
    return torch.cat((base, base[..., None].expand(1, 10, 10).reshape(1, 100),
                      error(tree["image_ti"]).reshape(1, 100), refined,
                      refined[..., None].expand(1, 10, 10).reshape(1, 100)), -1)


def reference_row(model, inputs, target, label, bias, checkpoint, tag, record):
    record.update(schema="hepta.root-law-bias.reference-row.v1", tag=dict(tag), completed=False,
                  reverse_calls=[], observer_created=False, observer_restored=None)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    ledger = None
    try:
        checkpoint()
        finite(inputs, "reference_input")
        finite(target, "reference_target")
        need(tuple(inputs.shape) == (1, 128) and tuple(target.shape) == (1, 64)
             and (target >= 0).all() and (target <= 1).all(), "reference_input_target_shape")
        need(isinstance(label, torch.Tensor) and label.device.type == "cpu"
             and label.dtype == torch.int64 and tuple(label.shape) == (1,)
             and (label >= 0).all() and (label < 10).all(), "reference_label")
        need(torch.is_grad_enabled() and not torch.is_inference_mode_enabled()
             and bias is model.theta["image_refiner__2__bias"] and bias.requires_grad
             and tuple(bias.shape) == (64,), "one_real_reverse_parameter")
        record["input_sha256"] = hashlib.sha256(raw(inputs)).hexdigest()
        ledger = ReferenceLedger(model, checkpoint, tag)
        record["observer_created"] = True
        ledger.install()
        tree = model.tree(inputs)
        actions = [ledger.actor(tree[name], name, legal)[1]
                   for name, legal in (("x0", [1, 1, 1]), ("xt", [1, 0, 1]), ("xi", [1, 1, 0]))]
        mass = model.terminal_mass(tree, actions)
        finite(mass, "full_reference_mass")
        need(tuple(mass.shape) == (1, 320) and (mass >= 0).all() and mass.sum() > 0,
             "reference_mass_domain")
        probability = mass / mass.sum(-1, keepdim=True)
        quality, pixel = model.flat_rewards(tree, target, label), flat_pixel_errors(tree, target)
        for name, value in (("quality", quality), ("pixel", pixel)):
            finite(value, "full_reference_" + name)
            need(tuple(value.shape) == (1, 320) and (value >= 0).all() and (value <= 1).all(),
                 "reference_leaf_range:" + name)
        need(tuple(model.costs.shape) == (320,), "full_reference_registered_costs")
        reward = quality - 5e-6 * model.costs
        moments = ((probability * torch.exp(-5 * reward)).sum(),
                   (probability * quality).sum(), (probability * pixel).sum())
        values, gradients = {}, {}
        for index, (name, value) in enumerate(zip(MOMENTS, moments)):
            checkpoint()
            finite(value, "reference_scalar:" + name)
            need(value.ndim == 0 and value.requires_grad, "live_reference_scalar:" + name)
            call = dict(name=name, operation_returned=False, validated=False,
                        retain_graph=index < 2, create_graph=False, allow_unused=False)
            record["reverse_calls"].append(call)
            reverse_wall, reverse_cpu = time.perf_counter_ns(), time.process_time_ns()
            try:
                gradient, = torch.autograd.grad(value, bias, retain_graph=index < 2,
                                                create_graph=False, allow_unused=False)
                call["operation_returned"] = True
                finite(gradient, "reference_gradient:" + name)
                need(tuple(gradient.shape) == (64,), "full_shared_gradient")
                values[name], gradients[name] = float(value.detach()), gradient.detach().tolist()
                call.update(value_hex=values[name].hex(), gradient_sha256=hashlib.sha256(raw(gradient)).hexdigest())
                checkpoint()
                call["validated"] = True
            except BaseException as error:
                call.update(error_type=type(error).__name__, error=str(error))
                raise
            finally:
                call.update(wall_ns=time.perf_counter_ns() - reverse_wall,
                            cpu_ns=time.process_time_ns() - reverse_cpu)
        need(len(ledger.calls) == 15 and ledger.attempted_macs == ledger.returned_macs == FORWARD_MACS
             and all(row["returned"] for row in ledger.calls), "complete_reference_forward_work")
        record.update(raw_mass_sum_hex=float(mass.detach().sum()).hex(), floating_normalization=True,
                      moment_values_hex={k: v.hex() for k, v in values.items()},
                      gradient_values_hex={k: [v.hex() for v in g] for k, g in gradients.items()},
                      completed=True, backward_macs=None,
                      backward_cost_scope="Three actual reverse API calls and measured times; no backward MAC estimate.")
        arrays = {name: value.detach().contiguous().numpy().copy() for name, value in
                  (("probability", probability), ("quality", quality), ("pixel", pixel), ("reward", reward))}
        return values, gradients, arrays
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
            record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)
