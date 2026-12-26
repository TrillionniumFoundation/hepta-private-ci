"""Keep a predicted ancestral graph; replay only the missing terminal actions."""

import numpy as np
import torch
from generator import GRANTS, MASK, PREV, ancestors, branches
from losses import actions, continuous, qualities
from policy_tree import FROM, MENU, PATHS


def mask_check(active):
    if (
        active.ndim != 2
        or active.dtype != np.bool_
        or active.shape[1] != len(PATHS)
        or not active[:, 0].all()
    ):
        raise ValueError("invalid forecast")
    if (active & ~active[:, PREV]).any():
        raise ValueError("missing forecast ancestor")


def select(array, which):
    return torch.as_tensor(array, device=which.device, dtype=torch.long)


def retained(model, batch, keep):
    mask_check(keep)
    x = batch["x"]
    if len(keep) != len(x) or not torch.is_grad_enabled():
        raise ValueError("unusable graph")
    active = np.ones_like(keep)
    carry = None
    output = []
    for rows, nodes, parents in branches(active):
        predicted = keep[rows, nodes]
        blocks = []
        origins = []
        for record in (True, False):
            index = np.flatnonzero(predicted == record)
            if not len(index):
                continue
            r = rows[index]
            c = nodes[index]
            origins.append(index)
            with torch.set_grad_enabled(record):
                mask = select(np.asarray(MASK)[c], x)
                grant = select(np.asarray(GRANTS)[c], x)
                prior = (
                    None
                    if carry is None
                    else tuple(v[select(parents[index], v)] for v in carry)
                )
                state, heads = model.step(x[select(r, x), mask], grant, mask, prior)
            blocks.append(state)
            output.append((r, c, *heads))
        if len(blocks) == 1:
            carry = blocks[0]
        elif nodes[0] < 3:
            # Re-establish the row-major layout expected by the next step.
            back = select(np.argsort(np.concatenate(origins)), x)
            carry = tuple(torch.cat(parts)[back] for parts in zip(*blocks, strict=True))
    q, _ = qualities(tuple(output), batch)
    return actions(q)


def support(w, keep):
    mask_check(keep)
    if w.shape != (len(keep), len(MENU)) or not np.isfinite(w).all():
        raise ValueError("invalid terminal weights")
    rows, acts = np.nonzero(w)
    keep_it = keep[rows[:, None], FROM[acts]].all(1)
    covered = w.copy()
    covered[rows[~keep_it], acts[~keep_it]] = 0
    missing = w - covered
    return covered, missing


def explicit_zeros(model):
    for p in model.parameters():
        if p.requires_grad and p.grad is None:
            p.grad = torch.zeros_like(p)


def backward(model, batch, keep, u, w):
    covered, missing = support(w, keep)
    if tuple(u.shape) != w.shape or not u.requires_grad:
        raise ValueError("wrong forward")
    rows = np.flatnonzero(np.any(missing != 0, axis=1))
    calls = np.zeros(len(PATHS), dtype=np.int64)
    dev = 0.0
    if covered.any():
        u.backward(-u.new_tensor(covered))
    if len(rows):
        patch = missing[rows]
        active = ancestors(patch)
        calls = active.sum(axis=0)
        part = {k: v[select(rows, v)] for k, v in batch.items()}
        out, _ = continuous(model, part, active)
        r, j = np.nonzero(patch)
        error = (out.detach()[r, j] - u.detach()[rows[r], j]).abs()
        dev = error.max().item()
        if not dev <= 1e-12:
            raise ArithmeticError("replay changed")
        out.backward(-out.new_tensor(patch))
    explicit_zeros(model)
    return {
        "extra_states": calls.tolist(),
        "missed_rows": len(rows),
        "missed_actions": int(np.count_nonzero(missing)),
        "deviation": dev,
    }
