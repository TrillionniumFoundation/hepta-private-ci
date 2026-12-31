"""Fixed ascent direction and task-owned checkpoint helpers."""
import math
import torch
from training_models import group, parameters

ARMS = {
    "original_mean": ("original", 0.),
    "original_ndu": ("original", .1),
    "context_mean": ("context", 0.),
    "context_ndu": ("context", .1),
}


def checkpoint(predictors):
    return {kind: predictor.checkpoint() for kind, predictor in predictors.items()}


def retain_current(evidence, arm, predictors, accepted_steps, generation):
    name = "CURRENT." + arm + ".pt"
    return evidence.tensors(name, dict(models=checkpoint(predictors),
        accepted_steps=accepted_steps, generation=generation),
        replace=name in evidence.private_files)


def direction(active, gradient_u, denominator):
    grouped = {}
    for name in active:
        grouped.setdefault(group(name), []).append(name)
    gradient_f = {name: gradient_u[name] * denominator for name in active}
    result, records = {}, {}
    for label, names in grouped.items():
        norm2 = sum(float(gradient_f[name].square().sum()) for name in names)
        parameter_norm2 = sum(float(active[name].detach().square().sum()) for name in names)
        if not math.isfinite(norm2) or not math.isfinite(parameter_norm2):
            raise ArithmeticError("finite grouped gradient and parameter norms")
        norm, scale = math.sqrt(norm2), max(1., math.sqrt(parameter_norm2))
        multiplier = scale / max(norm, 1e-8)
        for name in names:
            result[name] = gradient_f[name] * multiplier
        records[label] = dict(gradient_f_l2=norm, parameter_l2=math.sqrt(parameter_norm2),
                              scale=scale, direction_l2=norm * multiplier)
    slope = sum(float((gradient_f[name] * result[name]).sum()) for name in active)
    if not math.isfinite(slope) or any(not bool(torch.isfinite(d).all()) for d in result.values()):
        raise ArithmeticError("finite predeclared ascent direction")
    return result, slope, records


def restore(active, original):
    with torch.no_grad():
        for name, parameter in active.items():
            parameter.copy_(original[name])
    if any(not torch.equal(p.detach(), original[name]) for name, p in active.items()):
        raise RuntimeError("exact rejected-step parameter restoration")
