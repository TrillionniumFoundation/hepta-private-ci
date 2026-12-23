"""CPU float64 conditional Bernoulli actions with bounded, rejection-free sampling."""
import torch
import torch.nn.functional as F


def require(ok, message):
    if not ok:
        raise ValueError(message)


def remaining_minimum(active, forwards_left):
    require(type(active) is int and type(forwards_left) is int
            and active >= 0 and forwards_left >= 0, "invalid completion state")
    if active == 0:
        return 0
    require(forwards_left > 0, "no affordable forward remains")
    return active if forwards_left == 1 else 1


def prepare(logits, minimum):
    require(isinstance(logits, torch.Tensor) and logits.ndim == 1
            and logits.dtype == torch.float64 and logits.device.type == "cpu"
            and 1 <= len(logits) <= 128 and torch.isfinite(logits).all(),
            "finite CPU float64 logits with 1..128 active positions required")
    n = len(logits)
    require(type(minimum) is int and 1 <= minimum <= n, "invalid minimum cardinality")
    lp, lq = F.logsigmoid(logits), F.logsigmoid(-logits)
    zero, impossible = logits.new_zeros(()), logits.new_full((), -torch.inf)
    rows = [None] * (n + 1)
    rows[n] = torch.stack([zero] + [impossible] * minimum)
    cells = 0
    for i in range(n - 1, -1, -1):
        row = [zero]
        for need in range(1, minimum + 1):
            if need > n - i:
                value = impossible
            elif need == n - i:
                value = lp[i] + rows[i + 1][need - 1]
            else:
                value = torch.logaddexp(lq[i] + rows[i + 1][need],
                                        lp[i] + rows[i + 1][need - 1])
            row.append(value)
            cells += 1
        rows[i] = torch.stack(row)
    require(torch.isfinite(rows[0][minimum]), "nonrepresentable normalizer")
    return {"logits": logits, "log_p": lp, "log_q": lq, "tail": rows,
            "minimum": minimum, "positions": n, "dynamic_program_cells": cells}


def log_probability(contract, mask):
    require(isinstance(mask, torch.Tensor) and mask.dtype == torch.bool
            and mask.device.type == "cpu" and mask.shape == contract["logits"].shape
            and int(mask.sum()) >= contract["minimum"], "inadmissible output action")
    result = torch.where(mask, contract["log_p"], contract["log_q"]).sum()
    result = result - contract["tail"][0][contract["minimum"]]
    require(torch.isfinite(result), "nonfinite conditional likelihood")
    return result


def sample(contract, uniforms):
    n, need = contract["positions"], contract["minimum"]
    require(isinstance(uniforms, torch.Tensor) and uniforms.dtype == torch.float64
            and uniforms.device.type == "cpu" and uniforms.shape == (n,)
            and not uniforms.requires_grad and torch.isfinite(uniforms).all()
            and ((uniforms >= 0) & (uniforms < 1)).all(), "invalid uniform table")
    mask, probabilities = torch.zeros(n, dtype=torch.bool), []
    with torch.no_grad():
        for i in range(n):
            if need == n - i:
                yes = contract["logits"].new_ones(())
            else:
                suffix = contract["tail"][i + 1]
                log_yes = contract["log_p"][i] + suffix[max(need - 1, 0)]
                log_no = contract["log_q"][i] + suffix[need]
                yes = torch.exp(log_yes - torch.logaddexp(log_yes, log_no))
                require(torch.isfinite(yes) and 0 < yes < 1,
                        "conditional probability lost positive floating support")
            selected = bool(uniforms[i] < yes)
            mask[i] = selected
            probabilities.append(float(yes))
            need = max(0, need - int(selected))
    require(need == 0, "completion cardinality violated")
    return {"mask": mask, "log_probability": log_probability(contract, mask),
            "conditional_yes_probabilities": probabilities, "uniform_slots": n,
            "dynamic_program_cells": contract["dynamic_program_cells"]}
