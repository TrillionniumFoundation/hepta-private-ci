"""Fixed semantic-coordinate midpoint tables; no iid assumption between LHS lanes."""
import torch
from path_math import finite, require

GRID_BITS = 52
GRID_SIZE = 1 << GRID_BITS
COORDINATES = ("initial_token", "actor_step0", "text_refinement", "actor_step1")
DRAW_COUNTS = (1, 2, 4, 8, 16, 32, 64)


def uniform_table(rows, draws, generator, scheme):
    require(type(rows) is int and rows > 0 and type(draws) is int
            and draws in DRAW_COUNTS, "Invalid uniform table dimensions")
    require(isinstance(generator, torch.Generator) and generator.device.type == "cpu",
            "CPU random stream required")
    require(scheme in ("iid_grid", "lhs_grid"), "Unknown midpoint scheme")
    shape = (rows, draws, len(COORDINATES))
    if scheme == "iid_grid":
        cells = torch.randint(GRID_SIZE, shape, dtype=torch.int64, generator=generator)
    else:
        width = GRID_SIZE // draws
        jitter = torch.randint(width, shape, dtype=torch.int64, generator=generator)
        permutations = torch.stack([torch.randperm(draws, generator=generator)
                                    for _ in range(rows * len(COORDINATES))])
        strata = permutations.reshape(rows, len(COORDINATES), draws).permute(0, 2, 1)
        cells = strata * width + jitter
    uniforms = (cells.to(torch.float64) + 0.5) / GRID_SIZE
    require(((cells >= 0) & (cells < GRID_SIZE)).all()
            and ((uniforms > 0) & (uniforms < 1)).all()
            and torch.equal((uniforms * GRID_SIZE - 0.5).to(torch.int64), cells),
            "Midpoint conversion failed", cells=cells, uniforms=uniforms)
    return {"uniforms": uniforms, "cells": cells, "scheme": scheme}


def quantile_choose(logp, p, uniform):
    """Right-continuous CDF choice; return the unchanged canonical log-softmax."""
    finite(p, "quantile probabilities")
    finite(uniform, "quantile uniform")
    require(p.ndim == 2 and len(p) > 0 and p.shape[1] > 0
            and logp.shape == p.shape and logp.dtype == p.dtype and logp.device == p.device
            and uniform.shape == (len(p),) and not uniform.requires_grad,
            "Quantile layout mismatch")
    positive = p > 0
    require(((p >= 0) & (p <= 1)).all() and positive.any(-1).all()
            and torch.isfinite(logp[positive]).all() and torch.isneginf(logp[~positive]).all()
            and ((p.sum(-1) - 1).abs() <= 2e-13).all()
            and ((uniform >= 0) & (uniform < 1)).all(),
            "Invalid quantile probability/logp/uniform", p=p, logp=logp, uniform=uniform)
    cumulative = p.detach().cumsum(-1)
    cumulative = cumulative / cumulative[:, -1:]
    lower = torch.cat((torch.zeros_like(cumulative[:, :1]), cumulative[:, :-1]), -1)
    width = cumulative - lower
    require(torch.isfinite(cumulative).all() and (cumulative[:, -1] == 1).all()
            and (width[positive] > 0).all() and (width[~positive] == 0).all(),
            "Positive CDF interval disappeared", p=p, cdf=cumulative, width=width)
    index = (uniform[:, None] >= cumulative).sum(-1).to(torch.int64)
    chosen = p.gather(-1, index[:, None]).squeeze(-1)
    selected_logp = logp.gather(-1, index[:, None]).squeeze(-1)
    require((chosen > 0).all() and torch.isfinite(selected_logp).all(),
            "Quantile selected impossible action", index=index, p=p)
    return index, selected_logp

