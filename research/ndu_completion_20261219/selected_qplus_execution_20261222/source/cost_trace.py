"""Logical dense MACs from the actual fixed-model calls, including actor STOP."""
import math
import time

import torch

BUDGET = 18000
LAYERS = {"encoder.0": (128, 32), "encoder.2": (32, 16), "text_head": (16, 10),
          "image_head": (16, 64), "text_refiner.0": (90, 32), "text_refiner.2": (32, 10),
          "image_refiner.0": (90, 32), "image_refiner.2": (32, 64)}
ROUTE_MACS = {"STOP": 6080, "T": 9568, "TI": 14496, "I": 11296, "IT": 14496}


def need(ok, code):
    if not bool(ok):
        raise ValueError(code)


def finite(value, name):
    need(isinstance(value, torch.Tensor) and value.device.type == "cpu"
         and value.dtype == torch.float64 and torch.isfinite(value).all(), "finite_cpu_f64:" + name)


def hex64(value):
    finite(value, "hex")
    return value.detach().contiguous().numpy().astype("<f8", copy=False).tobytes().hex()


class CostTrace:
    def __init__(self, model, record):
        self.model, self.record, self.spent = model, record, 0
        self.original = model.linear
        self.owned = "linear" in vars(model)
        self.previous = vars(model).get("linear")
        self.calls = record.setdefault("linear_calls", [])

    def call(self, kind, name, value, weight, bias, operation):
        finite(value, name + ":input")
        finite(weight, name + ":weight")
        finite(bias, name + ":bias")
        width, height = (96, 3) if kind == "actor" else LAYERS[name]
        expected = (width, height) if kind == "actor" else (height, width)
        need(tuple(weight.shape) == expected and tuple(bias.shape) == (height,)
             and value.ndim in (2, 3) and value.shape[-1] == width
             and math.prod(value.shape[:-1]) == 1, "batch_one_layer:" + name)
        macs = width * height
        need(self.spent + macs <= BUDGET, "actual_mac_admission")
        row = dict(kind=kind, name=name, input_shape=list(value.shape), weight_shape=list(weight.shape),
                   bias_shape=list(bias.shape), macs=macs, returned=False, spent_before=self.spent)
        self.calls.append(row)
        self.spent += macs
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            output = operation()
            finite(output, name + ":output")
            need(tuple(output.shape) == (*value.shape[:-1], height), "actual_output_shape")
            row.update(returned=True, output_shape=list(output.shape), spent_after=self.spent)
            return output
        except BaseException as error:
            row["error_type"] = type(error).__name__
            raise
        finally:
            row.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)

    def linear(self, name, value):
        need(name in LAYERS, "unexpected_generator_layer")
        key = name.replace(".", "__")
        return self.call("generator", name, value, self.model.theta[key + "__weight"],
                         self.model.theta[key + "__bias"], lambda: self.original(name, value))

    def actor(self, feature, state, legal):
        standardized = (feature - self.model.mean) / self.model.scale
        logits = self.call("actor", state, standardized, self.model.alpha, self.model.beta,
                           lambda: standardized @ self.model.alpha + self.model.beta)
        mask = torch.tensor(legal, dtype=torch.bool, device=logits.device)
        probabilities = logits.masked_fill(~mask, -torch.inf).softmax(-1)
        finite(probabilities, "actor_probability")
        need((probabilities[..., ~mask] == 0).all(), "illegal_actor_probability")
        return logits, probabilities

    def install(self):
        self.model.linear = self.linear

    def restore(self):
        if self.owned:
            self.model.linear = self.previous
        else:
            del self.model.linear

    def close_path(self, route):
        expected = ["encoder.0", "encoder.2", "text_head", "image_head", "actor0"]
        if route != "STOP":
            first = "text_refiner" if route[0] == "T" else "image_refiner"
            expected += [first + ".0", first + ".2", "actor" + route[0]]
            if len(route) == 2:
                last = "text_refiner" if route[1] == "T" else "image_refiner"
                expected += [last + ".0", last + ".2"]
        need([row["name"] for row in self.calls] == expected and all(row["returned"] for row in self.calls),
             "selected_layer_order")
        need(self.spent == sum(row["macs"] for row in self.calls) == ROUTE_MACS[route], "route_mac_identity")
        self.record.update(macs=self.spent, generator_macs=sum(r["macs"] for r in self.calls if r["kind"] == "generator"),
                           actor_macs=sum(r["macs"] for r in self.calls if r["kind"] == "actor"))
