"""Real Torch reverse-mode comparator for the identical uniformized kernel."""
import math
import numpy as np
import torch
import torch.nn.functional as functional


class TorchWrite:
    """CPU FP64; shares fixed plans and observations, not analytic sensitivities."""
    def __init__(self, model):
        self.model = model
        self.features = torch.tensor(model.X.copy(), dtype=torch.float64)
        self.plans = [(chunks, torch.tensor(p.copy(), dtype=torch.float64)) for chunks, p in model.plans]
        self.initial = torch.zeros((model.n, 2, model.grid.cells), dtype=torch.float64)
        self.initial[np.arange(model.n), model.match[:, 0].copy(), model.grid.reset_index] = 1
        self.reset_node = functional.one_hot(torch.tensor(model.grid.reset_index), model.grid.cells).to(torch.float64)
        self.upper_node = functional.one_hot(torch.tensor(model.grid.cells-1), model.grid.cells).to(torch.float64)
        self.destinations = [functional.one_hot(torch.tensor(model.match[:, j+1].copy()), 2).to(torch.float64)[:, :, None]
                             *self.reset_node[None, None, :] for j in range(model.steps)]

    @staticmethod
    def _bernoulli(z):
        small = torch.abs(z) <= .05
        safe = torch.where(small, torch.ones_like(z), z)
        direct = safe/torch.expm1(safe)
        polynomial = 1-z/2+z*z/12-z**4/720+z**6/30240-z**8/1209600
        return torch.where(small, polynomial, direct)

    def _transition(self, value, up, down, destination):
        u, d = up[:, None, None], down[:, None, None]
        stay = value*(1-u-d)
        increasing = functional.pad(value[:, :, :-1]*u, (1, 0))
        decreasing = functional.pad(value[:, :, 1:]*d, (0, 1))
        reflected = (value[:, :, -1]*up[:, None])[:, :, None]*self.upper_node[None, None, :]
        reset = (value[:, :, 0].sum(dim=1)*down)[:, None, None]*destination
        return stay+increasing+decreasing+reflected+reset

    def evidence_tensor(self, weights):
        grid = self.model.grid
        drift = self.features @ weights
        detached = drift.detach().numpy()
        if not np.isfinite(detached).all() or np.any(np.abs(detached) > grid.drift_limit*(1+2e-14)):
            raise ValueError("drift outside fixed grid contract")
        diffusion = .5*grid.sigma*grid.sigma
        z = drift*grid.spacing/diffusion
        scale = diffusion/grid.spacing/grid.spacing/grid.uniform_rate
        up = scale*self._bernoulli(-z)
        down = scale*self._bernoulli(z)
        value = self.initial
        for j, (chunks, poisson) in enumerate(self.plans):
            if self.model.memory == "restart" and j:
                value = value.sum(dim=2, keepdim=True)*self.reset_node[None, None, :]
            for _ in range(chunks):
                power = value
                value = poisson[:, 0, None, None]*power
                for k in range(1, poisson.shape[1]):
                    power = self._transition(power, up[:, j], down[:, j], self.destinations[j])
                    value = value+poisson[:, k, None, None]*power
        raw = value.detach().numpy()
        if (not np.isfinite(raw).all() or np.any(raw < 0)
                or np.any(np.abs(raw.sum(axis=(1, 2))-1) > self.model.tail_bound+2e-11)):
            raise ArithmeticError("transition probability invariant failed")
        evidence = value[:, 1, :].sum(dim=1)
        if torch.any(evidence.detach() < 1e-180):
            raise ArithmeticError("endpoint evidence outside numerical contract")
        return evidence

    def objective_gradient(self, weights):
        raw = np.asarray(weights, dtype=np.float64)
        if raw.shape != (self.model.dim,) or not np.isfinite(raw).all():
            raise ValueError("finite drift weights required")
        w = torch.tensor(raw, dtype=torch.float64, requires_grad=True)
        evidence = self.evidence_tensor(w)
        objective = -torch.log(evidence).sum()+.5*self.model.lam*torch.dot(w, w)
        objective.backward()
        loss, gradient = float(objective.detach()), w.grad.detach().numpy().copy()
        if not math.isfinite(loss) or not np.isfinite(gradient).all():
            raise ArithmeticError("objective or gradient is non-finite")
        return loss, gradient
