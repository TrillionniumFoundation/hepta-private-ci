"""A constrained offline teaching basis. No inference-side parameters."""

from dataclasses import dataclass

import forward_grid as net
import torch
from torch.nn import functional as F


@dataclass(frozen=True)
class Frame:
    center: torch.Tensor
    read: torch.Tensor
    code: torch.Tensor

    def logits(self, b, q):
        features = (2 * (b - net.LOW) / net.SPAN - 1 - self.center) @ self.read.T
        selected = features.reshape(len(b), 2, 3)[
            torch.arange(len(b), device=q.device), q
        ]
        return 3 * (selected @ self.code.T)


def helmert():
    a = torch.tensor(
        [[1, 1, 1], [-1, 1, 1], [0, -2, 1], [0, 0, -3]], dtype=torch.float64
    )
    return a / torch.linalg.vector_norm(a, dim=0)


def targets(code, label, cue):
    return (F.one_hot(cue, 2)[:, :, None] * code[label][:, None]).flatten(1)


@torch.no_grad()
def estimate(m, d):
    code = helmert()
    values = []
    labels = []
    for start in range(0, len(d["x"]) * 8, 192):
        t = torch.arange(start, min(start + 192, len(d["x"]) * 8))
        i, q, s = t // 8, (t // 4) % 2, t % 4
        b = m.begin(d["x"][i], d["y"][i], q, s)
        values.append(2 * (b - net.LOW) / net.SPAN - 1)
        labels.append(targets(code, d["labels"][i, q], q))
    x = torch.cat(values)
    y = torch.cat(labels)
    center = x.mean(0)
    a = y.T @ (x - center)
    u, s, v = torch.linalg.svd(a, full_matrices=False)
    read = u @ v
    orth = float((read @ read.T - torch.eye(6)).abs().max())
    defect = float(abs((read * a).sum() - s.sum()) / len(x))
    if orth > 1e-12 or defect > 1e-12:
        raise ArithmeticError("basis")
    return Frame(center, read, code), {
        "orthogonality": orth,
        "optimality": defect,
        "singular": s.tolist(),
    }
