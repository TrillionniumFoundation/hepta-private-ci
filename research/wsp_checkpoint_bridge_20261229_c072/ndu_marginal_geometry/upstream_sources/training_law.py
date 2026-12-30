"""One full task-mixture utility and bounded scalar calls; no minibatch roots."""
import math
import torch
from training_implicit_ndu import Profile, ndu_backup
from training_cotangents import build_cotangents

MAX_ROOTS, MAX_SCALAR_BACKWARDS = 207, 28


def profile(beta):
    if beta not in (0., .1):
        raise ValueError("fixed mean or NDU objective")
    return Profile(1., .02, .005, float(beta), 4., .02)


def capacity(trace, forwards=1, backwards=0):
    if (sum(r["phase"] == "forward" for r in trace.records) + forwards > MAX_ROOTS
            or sum(r["phase"] == "backward" for r in trace.records) + backwards > MAX_SCALAR_BACKWARDS):
        raise RuntimeError("fixed scalar-call budget exhausted")


def moments(y, beta):
    if (y.dtype != torch.float64 or y.device.type != "cpu" or y.shape != (128,)
            or not bool(torch.isfinite(y).all()) or not bool(((y >= -4) & (y <= 0)).all())):
        raise ValueError("fixed 128-atom task-mixture support")
    p = torch.full_like(y, 1. / 128)
    mean = torch.sum(p * y)
    variance = torch.sum(p * (y - mean).square())
    scale = torch.sqrt(1. + variance)
    rhs = mean - float(beta) * (scale - 1.)
    return dict(mean=mean, variance=variance, scale=scale, rhs=rhs)


def value(y, beta, trace, evidence, label):
    evidence.guard()
    capacity(trace)
    with torch.no_grad():
        u = ndu_backup(y.detach(), torch.zeros_like(y), y.new_tensor(0.), profile(beta), trace)
    row = summary(y.detach(), u, beta)
    evidence.emit("scalar.value", dict(label=label, **row))
    return u.detach(), row


def law(y, beta, keys, generation, trace, evidence, label):
    evidence.guard()
    capacity(trace, backwards=1)
    result = build_cotangents(y.detach(), torch.zeros_like(y), y.new_tensor(0.),
        profile(beta), keys=keys, generation=generation, trace=trace)
    row = summary(result.continuation, result.value, beta)
    row.update(cotangent_sum=float(result.weights.sum()),
               cotangent_min=float(result.weights.min()),
               law_digest=result.content_digest)
    evidence.emit("scalar.global_cotangents", dict(label=label, **row))
    return result, row


def summary(y, u, beta):
    stats = moments(y, beta)
    denominator = 1.02 + .005 * torch.tanh(u)
    fields = {key: float(val) for key, val in stats.items()}
    fields.update(value=float(u), denominator=float(denominator), beta=float(beta),
                  atoms=128, fixed_task_probability_image=.5,
                  fixed_task_probability_speech=.5)
    if any(not math.isfinite(fields[key]) for key in ("value", "denominator", "rhs", "mean", "variance")):
        raise ArithmeticError("finite scalar summary")
    return fields


def content_summary(y, losses):
    result = dict(continuation=[float(v) for v in y.detach()])
    for kind, values in losses.items():
        values = values.detach()
        if values.shape != (64,) or not bool(torch.isfinite(values).all()):
            raise ValueError("fixed per-modality content summary")
        quantiles = torch.quantile(values, values.new_tensor([.5, .9, .95, 1.]))
        result[kind] = dict(mean_mse=float(values.mean()), p50_mse=float(quantiles[0]),
            p90_mse=float(quantiles[1]), p95_mse=float(quantiles[2]),
            maximum_mse=float(quantiles[3]), per_example_mse=[float(v) for v in values])
    return result


def repeated_atom_preflight(trace, evidence):
    records = []
    for beta in (0., .1):
        base = -.25 - torch.arange(16, dtype=torch.float64) / 32.
        values, gradients = [], []
        for y in (base, base.repeat_interleave(8)):
            evidence.guard()
            capacity(trace, backwards=1)
            x = y.clone().requires_grad_(True)
            u = ndu_backup(x, torch.zeros_like(x), x.new_tensor(0.), profile(beta), trace)
            alpha, = torch.autograd.grad(u, x)
            values.append(u.detach())
            gradients.append(alpha.detach())
        aggregated = gradients[1].reshape(16, 8).sum(1)
        mass_errors = [float((alpha.sum() - 1. / (1.02 + .005 * torch.tanh(u))).abs())
                       for alpha, u in zip(gradients, values)]
        passed = (torch.allclose(values[0], values[1], atol=2e-12, rtol=2e-10)
            and torch.allclose(gradients[0], aggregated, atol=2e-12, rtol=2e-10)
            and bool((gradients[0] >= 0).all()) and bool((gradients[1] >= 0).all())
            and all(math.isfinite(error) and error <= 2e-12 for error in mass_errors))
        record = dict(beta=beta, passed=bool(passed), value16=float(values[0]),
            value128=float(values[1]), max_aggregated_weight_difference=float(
                (gradients[0] - aggregated).abs().max()),
            alpha16=[float(v) for v in gradients[0]],
            aggregated_alpha128=[float(v) for v in aggregated],
            mass_normalization_absolute_errors=mass_errors,
            atom_replication=8, new_model_calls=0)
        records.append(record)
        evidence.emit("scalar.replication_preflight", record)
        if not passed:
            raise ArithmeticError("128-atom capacity preflight failed")
    return records


def common_value(y, beta, own_value, own_summary, trace, evidence, label):
    if beta == .1:
        return own_value, dict(own_summary)
    return value(y, .1, trace, evidence, label + ".common_ndu")
