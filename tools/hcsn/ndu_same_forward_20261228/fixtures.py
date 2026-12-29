"""Frozen synthetic validation fixtures; no model is built at import."""
from dataclasses import replace
import math

import torch

from tools.hcsn.event_encoder_task_20261228.models import Classifier

from .tape import ForwardNduAttempt
from .evidence import parameter_binding, rng_state, tensor_pin
from .tree import FrozenTraceContract, PublicEvent, Sample

EXPECTED = {"model_initializations": 9, "model_initializations_completed": 9,
            "attempt_forward": 6, "attempt_forward_completed": 6,
            "attempt_backward": 3, "attempt_backward_completed": 2,
            "oracle_forward": 1, "oracle_forward_completed": 1,
            "oracle_backward": 1, "oracle_backward_completed": 1,
            "external_rng_draws": 1}


class Ledger:
    def __init__(self):
        self.counts = {key: 0 for key in EXPECTED if not key.startswith("attempt_")}
        self.attempts = []
        self.oracle_records = []
        self.oracle_live = []  # Preserve live oracle prefix on an unexpected failure.

    def increment(self, key):
        if self.counts[key] >= EXPECTED[key]:
            raise RuntimeError("validation_call_cap:" + key)
        self.counts[key] += 1

    def model(self):
        self.increment("model_initializations")
        # Original Classifier initializes seed=0; this is a new named fixture,
        # not an automatic retry or RNG reset inside a failed attempt.
        model = Classifier("hcsn_full", 0).to(dtype=torch.float64).eval()
        self.increment("model_initializations_completed")
        return model

    def attempt(self, model, contract):
        if len(self.attempts) >= 8:
            raise RuntimeError("validation_attempt_cap")
        attempt = ForwardNduAttempt(model, contract)
        self.attempts.append(attempt)
        return attempt

    def summary(self):
        values = dict(self.counts)
        reports = [a.report() for a in self.attempts]
        for short, key in (("forward", "forward_attempts"),
                           ("forward_completed", "forward_completed"),
                           ("backward", "backward_attempts"),
                           ("backward_completed", "backward_completed")):
            values["attempt_" + short] = sum(
                r["progress"][key] for r in reports)
        return {"counts": values, "expected_success_counts": EXPECTED,
                "attempts": reports, "oracle": self.oracle_records}


def contract(early=True, rows=4, rate=1 / 16, fee=1 / 8):
    samples = []
    targets = (0, 2, 1, 5)
    for index in range(rows):
        if early:
            events = (PublicEvent(1, "public_signal",
                                  "left" if index < rows // 2 else "right", 0),
                      PublicEvent(2, "done", "end", 1))
        else:
            events = (PublicEvent(1, "done", "end", 0),)
        samples.append(Sample("r" + str(index), "g" + str(index // 2),
                              targets[index], events))
    return FrozenTraceContract(tuple(samples), log_growth_rate=rate,
                               terminal_total_fee=fee)


def inputs(rows=4):
    words = torch.arange(rows * 4 * 9, dtype=torch.float64)
    return ((words.remainder(23) - 11) / 16).reshape(rows, 4, 9)


def ids(spec):
    return tuple(s.sample_id for s in spec.samples)


def negative_brier_logit_derivative(logits, targets):
    with torch.no_grad():
        probabilities = logits.softmax(-1)
        y = torch.nn.functional.one_hot(targets, 6).to(logits.dtype)
        residual = probabilities - y
        return -probabilities * (
            residual - (probabilities * residual).sum(-1, keepdim=True)) / 2


def independent_two_group_oracle(model, x, spec, ledger):
    """Fresh model, explicit two-group formula, analytic seed, one backward."""
    record = {"kind": "independent_fresh_clone_two_group_analytic_seed",
              "stage": "STARTED", "first_error": None, "gradient_prefix": [],
              "not_used_to_repair_original_tape": True}
    live = {"model": model, "logits": None, "objective": None, "seed": None}
    ledger.oracle_records.append(record)
    ledger.oracle_live.append(live)
    try:
        record["binding_before"] = parameter_binding(model, require_empty_grad=True)
        record["rng_before"] = rng_state()
        ledger.increment("oracle_forward")
        logits = model(x)
        live["logits"] = logits
        ledger.increment("oracle_forward_completed")
        record["logits"] = tensor_pin(logits)
        targets = torch.tensor([s.target for s in spec.samples], dtype=torch.long)
        with torch.no_grad():
            p = logits.softmax(-1)
            y = torch.nn.functional.one_hot(targets, 6).to(logits.dtype)
            terminal = -(p - y).square().sum(-1) / 4 - spec.terminal_total_fee
            left, right = terminal[:2].mean(), terminal[2:].mean()
            e = math.exp(spec.log_growth_rate)
            left_flow = 4 * e * left / (4 - (e - 1) * left)
            right_flow = 4 * e * right / (4 - (e - 1) * right)
            mean = (left_flow + right_flow) / 2
            objective = 4 * e * mean / (4 - (e - 1) * mean)
            root_d = 16 * e / (4 - (e - 1) * mean).square()
            d_left = 16 * e / (4 - (e - 1) * left).square()
            d_right = 16 * e / (4 - (e - 1) * right).square()
            weights = torch.stack((root_d * d_left / 4,) * 2
                                  + (root_d * d_right / 4,) * 2)
            seed = weights[:, None] * negative_brier_logit_derivative(logits, targets)
        live.update(objective=objective, seed=seed)
        record["objective_hex"] = float(objective).hex()
        record["seed"] = tensor_pin(seed)
        ledger.increment("oracle_backward")
        logits.backward(seed)
        ledger.increment("oracle_backward_completed")
        gradients = {name: p.grad.detach().clone()
                     for name, p in model.named_parameters()}
        record["binding_after"] = parameter_binding(model)
        if record["binding_after"] != record["binding_before"]:
            raise RuntimeError("oracle_parameter_changed")
        record["stage"] = "COMPLETED"
        return float(objective), weights, seed, gradients
    except BaseException as error:
        record["stage"] = "FAILED"
        record["first_error"] = {"type": type(error).__name__, "message": str(error)[:1024]}
        raise
    finally:
        try:
            record["rng_after"] = rng_state()
            for name, parameter in model.named_parameters():
                gradient = parameter.grad
                record["gradient_prefix"].append(
                    {"name": name, "present": gradient is not None,
                     "pin": None if gradient is None else tensor_pin(gradient)})
            if ("rng_before" in record
                    and record["rng_before"]["sha256"] != record["rng_after"]["sha256"]):
                raise RuntimeError("oracle_rng_changed")
        except BaseException as cleanup:
            record["cleanup_error"] = {"type": type(cleanup).__name__,
                                       "message": str(cleanup)[:1024]}
            if record["first_error"] is None:
                record["stage"] = "FAILED"
                record["first_error"] = record["cleanup_error"]
                raise


def changed_sample(spec, index, **changes):
    rows = list(spec.samples)
    rows[index] = replace(rows[index], **changes)
    return replace(spec, samples=tuple(rows))
