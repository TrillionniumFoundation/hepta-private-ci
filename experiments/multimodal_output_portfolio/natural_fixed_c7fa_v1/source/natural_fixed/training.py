"""Fixed full-batch SGD-ascent; no validation feedback, optimizer search or replay."""
import math

import torch

from .attempt import NaturalAttempt
from .binding import model_binding, tensor_bytes, tensor_pin, parameter_content_digest
from .config import STEPS, MICROBATCHES, LEARNING_RATE, GRADIENT_NORM_CAP


def checkpoint(model, budget, writer, label):
    parts, rows, offset = [], [], 0
    for name, parameter in model.named_parameters():
        raw = tensor_bytes(parameter, budget)
        parts.append(raw)
        rows.append({"name": name, "shape": list(parameter.shape), "dtype": "float64-le-native-on-little-endian",
                     "offset": offset, "bytes": len(raw)})
        offset += len(raw)
    file = writer.write(label + ".f64le", b"".join(parts))
    manifest = {"schema": "ndu.natural-fixed.parameters.v1", "file": file, "parameters": rows}
    writer.json(label + "-manifest.json", manifest, maximum=32768)
    return manifest


def update(model, totals, seen, budget, state):
    budget.add("updates", 1)
    record = {"stage": "PROPOSING", "applied_parameters": [], "complete": False,
              "learning_rate": LEARNING_RATE, "gradient_norm_cap": GRADIENT_NORM_CAP}
    state["update"] = record
    before = model_binding(model, budget)
    record["before_parameter_content"] = parameter_content_digest(before)
    square = math.fsum(float(value.square().sum()) for name, value in totals.items() if name in seen)
    if not math.isfinite(square) or square < 0:
        raise ValueError("gradient_norm_finite")
    norm = math.sqrt(square)
    scale = min(1.0, GRADIENT_NORM_CAP / norm) if norm else 1.0
    record.update(gradient_norm=norm, clip_scale=scale)
    proposals = {}
    state["proposals"] = proposals
    with torch.no_grad():
        for name, parameter in model.named_parameters():
            budget.checkpoint()
            if name in seen:
                proposal = parameter + (LEARNING_RATE * scale) * totals[name]
                proposals[name] = proposal
                if not bool(torch.isfinite(proposal).all()) or bool((proposal.abs() > 8).any()):
                    raise ValueError("candidate_parameter_domain")
        record["stage"] = "APPLYING"
        for name, parameter in model.named_parameters():
            budget.checkpoint()
            if name in proposals:
                parameter.copy_(proposals[name])
                record["applied_parameters"].append(name)
    after = model_binding(model, budget)
    record["after_parameter_content"] = parameter_content_digest(after)
    record["complete"], record["stage"] = True, "COMPLETE"
    state["proposals"] = {}
    return record


def train(model, arm, seed, bank, budget, writer, state):
    records = []
    for step in range(STEPS):
        state["phase"] = f"training:{seed}:{arm}:{step}"
        totals = {name: torch.zeros_like(value) for name, value in model.named_parameters()}
        seen, batch_values = set(), []
        state["aggregate"] = totals
        state["aggregate_completed_microbatches"] = 0
        state["grad_clear_prefix"] = []
        for batch, requests in enumerate(bank.batches("train")):
            name = f"s{seed}-{arm}-step{step:02d}-batch{batch}"
            attempt = NaturalAttempt(model, arm, requests, budget, name)
            state["attempt"] = attempt
            attempt.capture()
            attempt.value()
            attempt.backward()
            gradients = attempt.take_gradients()
            for key, value in gradients.items():
                if not bool(torch.isfinite(value).all()):
                    raise ValueError("aggregate_input_finite")
                totals[key].add_(value, alpha=1.0 / MICROBATCHES)
                seen.add(key)
            state["aggregate_completed_microbatches"] += 1
            report = attempt.report()
            batch_values.append(report["root_value"])
            budget.add("attempt_records", 1)
            writer.json(name + ".json", report, maximum=81920)
            # This clear is an explicit successful microbatch transition, never recovery.
            for key, parameter in model.named_parameters():
                parameter.grad = None
                state["grad_clear_prefix"].append({"batch": batch, "name": key})
            state["attempt"] = None
        expected = {name for name, _ in model.named_parameters()
                    if not (arm == "fixed_mu_supervised" and name.startswith("actor."))}
        if seen != expected or len(batch_values) != MICROBATCHES:
            raise ValueError("full_training_batch_gradient_domain")
        change = update(model, totals, seen, budget, state)
        record = {"step": step, "objective_before_update": math.fsum(batch_values) / MICROBATCHES,
                  "microbatches": MICROBATCHES, "update": change}
        budget.add("step_records", 1)
        writer.json(f"s{seed}-{arm}-step{step:02d}.json", record, maximum=8192)
        records.append(record)
        state["aggregate"], state["update"] = {}, None
    return records
