"""Multi-rival separation in the 128 effective output coordinates of one MLP unit."""

from pathlib import Path
import math
import sys
import clarabel
import numpy as np
from scipy import sparse
import torch

from vocab_experiment import run
from vocab_math import POS, center, activate, separate

GOAL = 0.2505
ARMS = ["gelu", "option", "option2", "option3"]


def restricted(v, reg, active, weight, gamma, beta, y, goal):
    """Variables: one output vector and one epigraph radius per sample."""
    n, d = v.shape
    k = d + n
    ix, word = map(np.array, zip(*sorted(active), strict=True))
    difference = weight[y] - weight[word]
    g = center(difference * gamma).numpy()
    b = (difference @ beta - goal).clamp_max(0).numpy()
    a = np.zeros((len(ix), k))
    a[:, :d] = -g
    a[np.arange(len(ix)), d + ix] = -b
    rhs = (g * v[ix]).sum(1)
    blocks = [a]
    offsets = [rhs]
    cones = [clarabel.NonnegativeConeT(len(ix))]
    for i in range(n):
        block = np.zeros((d + 2, k))
        block[0, d + i] = -1.0
        block[1:-1, :d] = -np.eye(d) / math.sqrt(d)
        blocks.append(block)
        offsets.append(np.r_[0.0, v[i] / math.sqrt(d), reg[i]])
        cones.append(clarabel.SecondOrderConeT(d + 2))
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    settings.max_threads = 1
    settings.tol_gap_abs = settings.tol_feas = settings.tol_gap_rel = 1e-9
    problem = clarabel.DefaultSolver(
        sparse.diags(np.r_[np.ones(d), np.zeros(n)], format="csc"),
        np.zeros(k),
        sparse.csc_matrix(np.vstack(blocks)),
        np.concatenate(offsets),
        cones,
        settings,
    )
    result = problem.solve()
    evidence = dict(
        status=str(result.status), iterations=result.iterations, active=len(active)
    )
    if result.status not in (
        clarabel.SolverStatus.Solved,
        clarabel.SolverStatus.AlmostSolved,
    ):
        return None, evidence
    evidence.update(
        primal=result.obj_val,
        dual=result.obj_val_dual,
        primal_residual=result.r_prim,
        dual_residual=result.r_dual,
    )
    return center(torch.tensor(result.x[:d], dtype=torch.float64)), evidence


def conic(weight, gamma, beta, y, z, h, eps, goal=GOAL):
    if not bool((h > 0).all()):
        raise ValueError("positive activations")
    weight, gamma, beta = weight.double(), gamma.double(), beta.double()
    v = center(z.double()) / h.double()[:, None]
    reg = math.sqrt(eps) / h.double()
    bias = weight @ beta
    shift = bias[y] - bias - goal

    def check(u, relax=True):
        q = v + u
        norm = (q.square().mean(-1) + reg.square()).sqrt()
        raw = ((q * gamma) @ weight.T) / norm[:, None]
        s = raw[:, y, None] - raw + (shift.clamp_max(0.0) if relax else shift)
        s[:, y] = torch.inf
        return s

    active = set()
    u = torch.zeros_like(v[0])
    logs = []
    report = dict(
        rounds=logs, goal=goal, competitors=(len(weight) - 1) * len(v), feasible=False
    )
    for iteration in range(21):
        all_words = check(u)
        gap = float(all_words.min())
        if gap >= -1.0e-6:
            rounded = u.float()
            margin = float(check(rounded.double(), False).min()) + goal
            safe = float(check(rounded.double()).min()) + goal
            report.update(
                rounded_margin=margin,
                conservative=safe,
                working=gap + goal,
                feasible=(margin >= 0.25 and safe >= 0.25),
                active=len(active),
            )
            return (rounded if report["feasible"] else None), report
        if iteration == 20:
            break
        before = len(active)
        worst, indices = all_words.topk(min(all_words.shape[1] - 1, 4), largest=False)
        for i in range(len(v)):
            active.update(
                (i, int(j))
                for val, j in zip(worst[i], indices[i], strict=True)
                if val < -1.0e-6
            )
        if before == len(active):
            report.update(reason="uncertified_numerics", gap=gap)
            return None, report
        u, record = restricted(
            v.numpy(), reg.numpy(), active, weight, gamma, beta, y, goal
        )
        logs.append(dict(**record, before=gap))
        if u is None:
            report["reason"] = "solver"
            return None, report
    report["reason"] = "limit"
    return None, report


def write(m, train, y, method):
    x, z, _ = train
    incoming, readin = separate(x)
    h = activate(x[:POS] @ incoming[:-1] + incoming[-1], method)
    output, r = conic(
        m.head.weight, m.norm.weight, m.norm.bias, y, z[:POS], h, m.norm.eps
    )
    meta = dict(separator=readin, cone=r, first_response=h.tolist(), backward=0)
    if output is None:
        return None, meta
    return torch.cat([incoming, output]), meta


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), ARMS, write)
