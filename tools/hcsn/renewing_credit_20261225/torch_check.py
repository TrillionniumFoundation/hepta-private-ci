"""Independent eager Torch likelihood and same-optimizer derivative check."""

import hashlib
import json
from pathlib import Path
import numpy as np
import torch
from renewal import RenewingPressure, sample


class AutogradObjective:
    def __init__(self, model, kappa, alpha, joint_kappa=True, joint_alpha=True):
        self.x = torch.tensor(model.X, dtype=torch.float64)
        self.match = torch.tensor(model.match, dtype=torch.float64)
        self.z = torch.tensor(model.nodes, dtype=torch.float64)
        self.weights = torch.tensor(model.weights, dtype=torch.float64)
        self.dim, self.steps, self.tau = model.dim, model.steps, model.tau
        self.lam, self.pressure_lam = model.lam, model.pressure_lam
        self.kappa, self.alpha = kappa, alpha
        self.joint_kappa, self.joint_alpha = joint_kappa, joint_alpha

    def __call__(self, theta):
        theta = torch.tensor(theta, dtype=torch.float64, requires_grad=True)
        w = theta[:self.dim]
        kappa = theta[self.dim] if self.joint_kappa else self.kappa
        alpha = theta[-1] if self.joint_alpha else self.alpha
        t = (self.x@w)[:, None, :]+kappa*self.z[None, :, None]
        t = t/self.tau
        p, q = .5*torch.erfc(-t/2**.5), .5*torch.erfc(t/2**.5)
        weights = self.weights[None, :, None]
        initial = self.match[:, 0, None]*self.weights[None, :]
        f = torch.stack((self.weights[None, :]-initial, initial), -1)
        for j in range(self.steps):
            if j:
                f = alpha*f+(1-alpha)*weights*f.sum(1, keepdim=True)
            written = p[:, :, j]*f.sum(2)
            kept = q[:, :, j, None]*f
            matches = self.match[:, j+1, None]
            f = torch.stack((kept[:, :, 0]+written*(1-matches),
                             kept[:, :, 1]+written*matches), -1)
        objective = -torch.log(f[:, :, 1].sum(1)).sum()+.5*self.lam*w.square().sum()
        if self.joint_kappa:
            objective = objective+.5*self.pressure_lam*kappa.square()
        gradient, = torch.autograd.grad(objective, theta)
        return float(objective.detach()), gradient.detach().numpy()


def audit():
    torch.set_num_threads(1)
    rng = np.random.default_rng(2026122512)
    w = rng.normal(size=5)*.12
    data = sample(rng, 11, 4, w, .3, .7)
    model = RenewingPressure(data, nodes=16)
    records = []
    for kappa in [0., .3]:
        for alpha in [0., .35, 1.]:
            exact, gradient = model.objective_gradient(w, kappa, alpha, True, True)
            forward, reverse = AutogradObjective(model, kappa, alpha)(np.r_[w, kappa, alpha])
            record = dict(kappa=kappa, alpha=alpha,
                          objective_error=abs(exact-forward),
                          gradient_max_error=float(np.max(abs(gradient-reverse))))
            assert max(record["objective_error"], record["gradient_max_error"]) < 2e-10
            records.append(record)
    return dict(cpu_fp64=True, torch=torch.__version__, checks=records,
                source_sha256={name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                               for name in ["renewal.py", "torch_check.py"]})


if __name__ == "__main__":
    result = audit()
    Path("TORCH_CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2, allow_nan=False))
