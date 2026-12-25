"""Observe actual batch-one dense calls; cumulative audit cost is not a path feature."""
import hashlib
import math
import time
import torch

BUDGET = 18000
LAYERS = {"encoder.0": (128, 32), "encoder.2": (32, 16), "text_head": (16, 10),
          "image_head": (16, 64), "text_refiner.0": (90, 32), "text_refiner.2": (32, 10),
          "image_refiner.0": (90, 32), "image_refiner.2": (32, 64)}
ROUTE_MACS = {"STOP": 6080, "T": 9568, "TI": 14496, "I": 11296, "IT": 14496}


def need(condition, code):
    if not bool(condition):
        raise ValueError(code)


def finite(value, name):
    need(isinstance(value, torch.Tensor) and value.device.type == "cpu"
         and value.dtype == torch.float64 and torch.isfinite(value).all(), "finite_cpu_f64:" + name)


def raw(value):
    finite(value, "raw")
    return value.detach().contiguous().numpy().astype("<f8", copy=False).tobytes()


def word_hex(value):
    return raw(value).hex()


class Ledger:
    def __init__(self, model, checkpoint, limit_macs, tag):
        need(limit_macs in (14496, 680992), "fixed_dense_scope")
        self.model, self.checkpoint, self.limit, self.tag = model, checkpoint, limit_macs, dict(tag)
        self.original = model.linear
        self.owned, self.previous = "linear" in vars(model), vars(model).get("linear")
        self.installed, self.install_attempted, self.restore_observed = False, False, None
        self.calls, self.attempted_macs, self.returned_macs = [], 0, 0

    def binding_equal(self):
        return (("linear" in vars(self.model) and vars(self.model)["linear"] is self.previous)
                if self.owned else "linear" not in vars(self.model))

    def install(self):
        need(not self.installed and self.binding_equal(), "observer_install_once")
        self.install_attempted = True
        self.model.linear = self.linear
        self.installed = True

    def restore(self):
        if self.install_attempted:
            if self.owned:
                self.model.linear = self.previous
            elif "linear" in vars(self.model):
                del self.model.linear
        self.restore_observed = self.binding_equal()
        need(self.restore_observed, "observer_restore")
        self.installed = False

    def call(self, kind, name, value, weight, bias, operation):
        self.checkpoint()
        finite(value, name + ":input")
        finite(weight, name + ":weight")
        finite(bias, name + ":bias")
        width, height = (96, 3) if kind == "actor" else LAYERS[name]
        expected = (width, height) if kind == "actor" else (height, width)
        need(tuple(weight.shape) == expected and tuple(bias.shape) == (height,)
             and value.ndim in (2, 3) and math.prod(value.shape[:-1]) == 1
             and value.shape[-1] == width, "batch_one_dense_shape")
        macs = width * height
        need(self.attempted_macs + macs <= self.limit and len(self.calls) < 504, "dense_work_cap")
        row = dict(index=len(self.calls), tag=dict(self.tag), kind=kind, name=name,
                   input_shape=list(value.shape), weight_shape=list(weight.shape), bias_shape=list(bias.shape),
                   input_sha256=hashlib.sha256(raw(value)).hexdigest(), macs=macs,
                   operation_returned=False, returned=False, cumulative_before=self.attempted_macs)
        self.calls.append(row)
        self.attempted_macs += macs
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            output = operation()
            row["operation_returned"] = True
            self.returned_macs += macs
            finite(output, name + ":output")
            need(tuple(output.shape) == (*value.shape[:-1], height), "dense_output_shape")
            row.update(output_shape=list(output.shape), output_sha256=hashlib.sha256(raw(output)).hexdigest())
            self.checkpoint()
            row["returned"] = True
            return output
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            row.update(cumulative_after=self.attempted_macs, wall_ns=time.perf_counter_ns() - wall,
                       cpu_ns=time.process_time_ns() - cpu)

    def linear(self, name, value):
        need(name in LAYERS, "generator_layer")
        key = name.replace(".", "__")
        return self.call("generator", name, value, self.model.theta[key + "__weight"],
                         self.model.theta[key + "__bias"], lambda: self.original(name, value))

    def actor(self, feature, state, legal):
        standardized = (feature - self.model.mean) / self.model.scale
        logits = self.call("actor", state, standardized, self.model.alpha, self.model.beta,
                           lambda: standardized @ self.model.alpha + self.model.beta)
        mask = torch.tensor(legal, dtype=torch.bool, device=logits.device)
        probability = logits.masked_fill(~mask, -torch.inf).softmax(-1)
        finite(probability, "actor_probability")
        need((probability[..., ~mask] == 0).all(), "illegal_actor_slots")
        return logits, probability

    def report(self):
        return dict(calls=self.calls, attempted_macs=self.attempted_macs, returned_macs=self.returned_macs,
                    generator_macs=sum(r["macs"] for r in self.calls if r["operation_returned"] and r["kind"] == "generator"),
                    actor_macs=sum(r["macs"] for r in self.calls if r["operation_returned"] and r["kind"] == "actor"),
                    binding_restore_observed=self.restore_observed)

