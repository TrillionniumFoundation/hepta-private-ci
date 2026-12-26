"""A fixed unit for every centered pre-LayerNorm state whenever the output geometry allows it."""

import math
import numpy as np
import torch
import clarabel
from scipy import sparse

from vocab_math import center, separate
from abandonment import velocity, transmit, quotes_to_coordinates
from quotes import Q0


class OutputGeometry:
    """Frozen all-vocabulary statistics. Coefficients never use an edit example."""

    def __init__(self, model):
        self.weight = model.head.weight.double()
        self.gamma = model.norm.weight.double()
        self.beta = model.norm.bias.double()
        self.width = self.weight.size(1)
        self.eps = model.norm.eps
        self.projected = center(self.weight * self.gamma)
        self.sq = self.projected.square().sum(1)
        self.bias = self.weight @ self.beta

    def problem(self, y, margin):
        e = self.projected[y]
        sq = (self.sq + self.sq[y] - 2 * (self.projected @ e)).clamp_min(0)
        h = (self.bias[y] - self.bias - margin) / math.sqrt(self.width)
        b = h.clamp_max(0.0)
        rhs = sq.sqrt() - b
        rhs[y] = 0.0
        return b, rhs

    def solve(self, y, margin=0.251):
        """Separate all words by a norm-bounded direction using a sparse active set."""
        b, rhs = self.problem(y, margin)
        active = set()
        d = self.width
        v = torch.zeros_like(self.gamma)
        steps = []
        report = dict(vocabulary=len(b), goal=margin, steps=steps, feasible=False)
        for k in range(41):
            raw = self.projected @ v
            cert = raw[y] - raw + b * v.norm() - rhs
            cert[y] = torch.inf
            worst = float(cert.min())
            if worst >= -1e-7:
                v = center(v).float()
                u = v.double()
                vals = self.projected @ u
                verify = vals[y] - vals + b * u.norm() - rhs
                verify[y] = torch.inf
                report.update(
                    conservative=float(verify.min()),
                    norm=float(u.norm()),
                    active=len(active),
                    max_step=k,
                )
                if float(verify.min()) <= 0:
                    report["reason"] = "rounding slack"
                    return None, report
                report["feasible"] = True
                return v, report
            if k == 40:
                break
            before = len(active)
            lower, index = cert.topk(12, largest=False)
            active.update(int(i) for x, i in zip(lower, index, strict=True) if x < 0)
            if len(active) == before:
                break
            ids = sorted(active)
            a = torch.column_stack(
                (self.projected[y] - self.projected[ids], b[ids])
            ).numpy()
            # Enforce positive slack even after the final float32 storage.
            constraints = np.vstack([-a, -np.eye(d + 1)[[d, *range(d)]]])
            right = np.r_[-rhs[ids].numpy() - 0.00005, np.zeros(d + 1)]
            cones = [
                clarabel.NonnegativeConeT(len(ids)),
                clarabel.SecondOrderConeT(d + 1),
            ]
            settings = clarabel.DefaultSettings()
            settings.max_threads = 1
            settings.verbose = False
            settings.tol_feas = settings.tol_gap_abs = settings.tol_gap_rel = 1e-9
            solver = clarabel.DefaultSolver(
                sparse.csc_matrix((d + 1, d + 1)),
                np.r_[np.zeros(d), 1.0],
                sparse.csc_matrix(constraints),
                right,
                cones,
                settings,
            )
            solution = solver.solve()
            steps.append(
                [len(active), worst, str(solution.status), solution.iterations]
            )
            if solution.status not in (
                clarabel.SolverStatus.Solved,
                clarabel.SolverStatus.AlmostSolved,
            ):
                report["reason"] = "solver"
                return None, report
            v = center(torch.tensor(solution.x[:d], dtype=torch.float64))
        report["reason"] = "separation limit"
        return None, report

    def update(self, hidden, v, g):
        z = center(hidden.double())
        amplitude = (z.square().sum(-1) + self.width * self.eps).sqrt()
        return hidden + (amplitude * g.double())[..., None].to(hidden) * v


def smooth_gate(x, physical=False):
    v = x.double()
    raw = velocity(v, torch.full_like(v, Q0))
    if not physical:
        return raw
    z = raw.reshape(-1, 1, 1).expand(-1, 1, 2)
    wire, _ = transmit(z)
    a = (quotes_to_coordinates(wire) + 0.5).mean(-1).reshape_as(v)
    assert float((a - raw).abs().max()) < 1e-10
    return a


def relation(key, train_x, test_x):
    f, report = separate(train_x)
    s = test_x @ f[:-1] + f[-1]
    pos, neg = (smooth_gate(r, True) for r in (s, -s))
    assert bool((pos + neg > 0.49).all())
    return key * pos / (pos + neg), key * (s > 0).double(), report
