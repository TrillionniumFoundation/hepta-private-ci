"""One exact full-cohort gradient per update; fixed SGD ascent."""
import math
import torch

from .attempt import CohortAttempt
from .binding import tensor_bytes, model_binding, parameter_content_digest
from .config import STEPS, LEARNING_RATE, GRADIENT_NORM_CAP


def checkpoint(model, budget, writer, label):
    parts, rows, offset = [], [], 0
    for name, parameter in model.named_parameters():
        raw = tensor_bytes(parameter, budget)
        parts.append(raw)
        rows.append({"name": name, "shape": list(parameter.shape),
            "dtype": "float64-le-native-on-little-endian", "offset": offset, "bytes": len(raw)})
        offset += len(raw)
    file = writer.write(label + ".f64le", b"".join(parts))
    manifest = {"schema": "ndu.public-cohort.parameters.v1", "file": file, "parameters": rows}
    writer.json(label + "-manifest.json", manifest, maximum=32768)
    return manifest


def update(model, gradients, budget, state):
    budget.add("updates", 1)
    record = {"stage": "PROPOSING", "applied_parameters": [], "complete": False,
        "learning_rate": LEARNING_RATE, "gradient_norm_cap": GRADIENT_NORM_CAP}
    state["update"] = record
    before = model_binding(model, budget)
    record["before_parameter_content"] = parameter_content_digest(before)
    budget.add("gradient_norm_square_words", sum(value.numel() for value in gradients.values()))
    square = math.fsum(float(value.square().sum()) for value in gradients.values())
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
            budget.add("proposal_words", parameter.numel())
            proposal = parameter + (LEARNING_RATE * scale) * gradients[name]
            proposals[name] = proposal
            if not bool(torch.isfinite(proposal).all()) or bool((proposal.abs() > 8).any()):
                raise ValueError("candidate_parameter_domain")
        record["stage"] = "APPLYING"
        for name, parameter in model.named_parameters():
            budget.checkpoint()
            budget.add("parameter_commit_words", parameter.numel())
            parameter.copy_(proposals[name])
            record["applied_parameters"].append(name)
    after = model_binding(model, budget)
    record["after_parameter_content"] = parameter_content_digest(after)
    record["stage"], record["complete"] = "COMPLETE", True
    state["proposals"] = {}
    return record


def train(model, arm, seed, bank, budget, writer, state):
    records = []
    expected = {name for name, _ in model.named_parameters()}
    for step in range(STEPS):
        state["phase"] = f"training:{seed}:{arm}:{step}"
        state["gradients"], state["proposals"], state["grad_clear_prefix"] = {}, {}, []
        label = f"s{seed}-{arm}-step{step:02d}"
        attempt = CohortAttempt(model, arm, budget, label)
        state["attempt"] = attempt
        attempt.capture()
        attempt.value(bank, ("train",))
        attempt.backward()
        gradients = attempt.take_gradients()
        state["gradients"] = gradients
        if set(gradients) != expected or not all(bool(torch.isfinite(x).all()) for x in gradients.values()):
            raise ValueError("full_public_gradient_domain")
        report = attempt.report()
        budget.add("attempt_records", 1)
        writer.json(label + "-attempt.json", report, maximum=262144)
        for name, parameter in model.named_parameters():
            parameter.grad = None
            state["grad_clear_prefix"].append(name)
        state["attempt"] = None
        change = update(model, gradients, budget, state)
        record = {"step": step, "objective_before_update": report["training_objective"],
                  "public_cohorts": 4, "worlds_per_cohort": 8, "update": change}
        budget.add("step_records", 1)
        writer.json(label + ".json", record, maximum=8192)
        records.append(record)
        state["gradients"], state["update"] = {}, None
    return records
