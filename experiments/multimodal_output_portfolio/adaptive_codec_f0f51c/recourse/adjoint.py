"""Sum sparse replay gradients without ever retaining a graph for the whole training set."""

import time

import numpy as np
import torch

from generator import ancestors
from losses import continuous
from nine_data import piece
from policy_tree import FROM, MENU, PATHS
from recursive_value import TAU, adjoint, estimate, solve

CHUNK = 256
MODES = {"S": "flex", "H": "flex", "E": "flex", "C": "commit", "L": "flex", "W": "flex"}


@torch.no_grad()
def forward_table(model, batch, chunk=CHUNK):
    n = len(batch["x"])
    result = np.empty((n, len(MENU)))
    sup = 0.0
    for i in range(0, n, chunk):
        part = piece(batch, slice(i, i + chunk))
        u, s = continuous(model, part)
        result[i : i + chunk] = u.cpu().numpy()
        sup += float(torch.dot(s, part["prob"]))
    return result, sup


def fit_rule(model, batch, law, arm, chunk=CHUNK):
    mode = MODES[arm]
    chi = 0.0 if arm == "L" else 1.0
    started = time.perf_counter()
    u, sup = forward_table(model, batch, chunk)
    observed = time.perf_counter()
    table = estimate(law, u, TAU)
    v, plan = solve(table, mode, chi)
    val, w = adjoint(law, table, plan, chi, TAU)
    if abs(v - val) > 1e-14:
        raise ArithmeticError("wrong scalar")
    complete = time.perf_counter()
    return (
        table,
        plan,
        u,
        w,
        {
            "objective": v,
            "supervised": sup,
            "forward_seconds": observed - started,
            "solve_seconds": complete - observed,
            "plan": [t.record() for t in plan],
            "nonzero": int(np.count_nonzero(w)),
        },
    )


def replay(model, batch, arm, w, ref, chunk=CHUNK, dense=False):
    n = len(batch["x"])
    sup = 1.0 if arm == "S" else 0.01 if arm == "H" else 0.0
    if arm not in ("S", "H", "E", "C", "L") or ref.shape != w.shape or len(w) != n:
        raise ValueError("invalid update")
    active = np.ones((n, len(PATHS)), dtype=bool) if sup or dense else ancestors(w)
    row, act = np.nonzero(w)
    if not active[row[:, None], FROM[act]].all():
        raise ArithmeticError("missing candidate")
    start = time.perf_counter()
    worst = 0.0
    for i in range(0, n, chunk):
        rows = slice(i, i + chunk)
        part = piece(batch, rows)
        u, s = continuous(model, part, active[rows])
        use = w[rows] != 0
        err = np.abs(u.detach().cpu().numpy()[use] - ref[rows][use])
        worst = max(worst, float(err.max()))
        if worst > 1e-12:
            raise ArithmeticError("different active forward")
        value = (u * u.new_tensor(w[rows])).sum()
        if arm == "S":
            loss = torch.dot(s, part["prob"])
        elif arm == "H":
            loss = sup * torch.dot(s, part["prob"]) - value
        else:
            loss = -value
        loss.backward()
    # Dense execution materializes exact zero gradients on unused descendants.
    # A missing grad would skip AdamW moment aging and decay for those tensors.
    materialized = 0
    for parameter in model.parameters():
        if parameter.requires_grad and parameter.grad is None:
            parameter.grad = torch.zeros_like(parameter)
            materialized += parameter.numel()
    return {
        "explicit_zero_parameters": materialized,
        "replay_seconds": time.perf_counter() - start,
        "states_by_path": active.sum(0).tolist(),
        "replay_deviation": worst,
    }
