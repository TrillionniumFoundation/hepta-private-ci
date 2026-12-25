"""Independent automatic-differentiation reference for the same likelihood."""

import json
from pathlib import Path
import numpy as np
import torch
from model import SharedPressure, sample


class AutogradObjective:
    def __init__(self, model, kappa, joint, device="cpu"):
        self.model, self.fixed_kappa, self.joint = model, kappa, joint
        self.device = device
        self.X = torch.as_tensor(model.X, dtype=torch.float64, device=device)
        self.match = torch.as_tensor(model.match, dtype=torch.float64, device=device)
        self.z = torch.as_tensor(model.nodes, dtype=torch.float64, device=device)
        self.weights = torch.as_tensor(model.weights, dtype=torch.float64, device=device)

    def tensor_loss(self, theta):
        w = theta[:-1] if self.joint else theta
        kappa = theta[-1] if self.joint else self.fixed_kappa
        t = (self.X @ w)[:, None, :] + kappa * self.z[None, :, None]
        t = t / self.model.tau
        p, q = 0.5 * torch.erfc(-t / np.sqrt(2)), 0.5 * torch.erfc(t / np.sqrt(2))
        evidence = self.match[:, 0, None].expand(-1, len(self.z))
        for j in range(self.model.steps):
            evidence = q[:, :, j] * evidence + p[:, :, j] * self.match[:, j + 1, None]
        total = -torch.log(evidence @ self.weights).sum()
        total = total + 0.5 * self.model.lam * w.square().sum()
        if self.joint:
            total = total + 0.5 * self.model.pressure_lam * kappa.square()
        return total

    def __call__(self, theta):
        value = torch.tensor(theta, dtype=torch.float64, device=self.device, requires_grad=True)
        loss = self.tensor_loss(value)
        (gradient,) = torch.autograd.grad(loss, value)
        return float(loss.detach().cpu()), gradient.detach().cpu().numpy()


def audit():
    torch.set_num_threads(1)
    rng = np.random.default_rng(249103)
    w = rng.normal(size=7) * 0.1
    data = sample(rng, 17, 5, w, 0.35)
    rows = []
    for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
        for kappa in [0.0, 0.25, 0.4330127018922193]:
            for joint in [False, True]:
                model = SharedPressure(data, nodes=64)
                reference = AutogradObjective(model, kappa, joint, device)
                a, b = model.objective_gradient(w, kappa, joint=joint)
                c, d = reference(np.r_[w, kappa] if joint else w)
                error = max(abs(a - c), float(np.max(abs(b - d))))
                if error > 2e-10:
                    raise AssertionError("automatic derivative disagreement")
                rows.append({
                    "device": device, "kappa": kappa, "joint": joint,
                    "objective_absolute_error": abs(a - c),
                    "gradient_max_absolute_error": float(np.max(abs(b - d))),
                })
    return {"torch_version": torch.__version__, "checks": rows}


if __name__ == "__main__":
    result = audit()
    Path("torch_checks.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
