"""Unmodified Torch autodiff comparator on the frozen fitting box."""
import math
import numpy as np
import torch


class TorchLikelihood:
    def __init__(self, model):
        self.model = model
        self.x, self.a, self.sigma, self.window, self.match = [
            torch.tensor(v, dtype=torch.float64)
            for v in (model.X, model.A, model.sigma, model.window, model.match)]

    def evaluate(self, theta, gradient=True, moments=False):
        if moments:
            raise ValueError("Torch comparator exposes observed likelihood only")
        theta = np.asarray(theta, dtype=np.float64)
        if theta.shape != (self.model.dim+self.model.boundary_dim,) or not np.isfinite(theta).all():
            raise ValueError("finite matching parameter vector required")
        par = torch.tensor(theta, dtype=torch.float64, requires_grad=gradient)
        w, eta = par[:self.model.dim], par[self.model.dim:]
        distance = self.model.distance_floor + torch.nn.functional.softplus(self.a@eta)
        drift = self.x@w
        z, u = distance/self.sigma/torch.sqrt(self.window), drift/self.sigma*torch.sqrt(self.window)
        if not bool(torch.all((z > .09) & (z < 7.4) & (torch.abs(u) < 3.72))):
            raise ValueError("Torch comparator outside frozen fit box")
        mills = lambda t: math.sqrt(math.pi/2)*torch.special.erfcx(t/math.sqrt(2))
        logphi = -.5*(z+u)**2 - .5*math.log(2*math.pi)
        rawp = logphi + torch.log(mills(z-u)+mills(z+u))
        diff = (mills(-u-z)-mills(-u+z))/(2*z)
        rawq = logphi + torch.log(2*z) + torch.log(diff)
        small = rawp <= -math.log(2)
        # Mask unused complement arguments before log1p so no dead-branch NaN
        # can enter autodiff. The selected likelihood has no custom backward.
        safe_p = torch.where(small, rawp, torch.full_like(rawp, -1.))
        safe_q = torch.where(small, torch.full_like(rawq, -1.), rawq)
        logp = torch.where(small, rawp, torch.log1p(-torch.exp(safe_q)))
        logq = torch.where(small, torch.log1p(-torch.exp(safe_p)), rawq)
        p, q = torch.exp(logp), torch.exp(logq)
        evidence = self.match[:, 0]
        for j in range(self.model.steps):
            evidence = q[:, j]*evidence + p[:, j]*self.match[:, j+1]
        if not bool(torch.all(torch.isfinite(evidence) & (evidence >= 1e-200) & (evidence <= 1+2e-12))):
            raise ArithmeticError("Torch endpoint evidence outside qualified range")
        loss = -torch.log(evidence).mean() + .5*self.model.lam_w*(w@w) + .5*self.model.lam_eta*(eta@eta)
        if not bool(torch.isfinite(loss)):
            raise ArithmeticError("Torch non-finite objective")
        result = {"objective": float(loss.detach())}
        if gradient:
            loss.backward()
            grad = par.grad.detach().numpy().copy()
            if not np.isfinite(grad).all():
                raise ArithmeticError("Torch non-finite gradient")
            result["gradient"] = grad
        return result


def parity(model):
    backend = TorchLikelihood(model)
    rng = np.random.default_rng(2026122550)
    lower, upper = np.array([-1.5]*4+[-2.]*3), np.array([1.5]*4+[2.]*3)
    points = [np.zeros(7), lower, upper] + [rng.uniform(lower, upper) for _ in range(5)]
    records = []
    for theta in points:
        a, b = model.evaluate(theta), backend.evaluate(theta)
        value_error = abs(a["objective"]-b["objective"])
        grad_error = float(np.max(abs(a["gradient"]-b["gradient"])/(1+abs(a["gradient"]))))
        if value_error > 2e-12 or grad_error > 2e-10:
            raise ArithmeticError(("Torch/analytic parity failed", value_error, grad_error))
        records.append(dict(theta=theta.tolist(), value_error=value_error, gradient_scaled_error=grad_error))
    return records
