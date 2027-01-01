"""Actual pinned HCSN flow; only the five early allocation logits are trained."""
import hashlib
import importlib.util
import math
from pathlib import Path
import sys
import types

import torch
from torch import nn

UPSTREAM_SHA256 = {
    "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
}


def load_hcsn(repo):
    path = Path(repo) / "tools/hcsn/direct_stem_20261227/upstream"
    package_name = "dynamic_portfolio_pinned_hcsn"
    if package_name in sys.modules:
        raise RuntimeError("load the pinned flow once per process")
    package = types.ModuleType(package_name)
    package.__path__ = [str(path)]
    sys.modules[package_name] = package
    for filename, expected in UPSTREAM_SHA256.items():
        source = path / filename
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("pinned source identity mismatch: " + filename)
        name = package_name + "." + source.stem
        spec = importlib.util.spec_from_file_location(name, source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[package_name + ".model"]


def actual_flow(module, boundary, ready, service):
    """Drive, time-preactivation and clock scale are frozen for all processes."""
    q = module.affine_coefficients(torch.full_like(service, .825),
        torch.zeros_like(service), .05 * service, .8 * service)
    b = q["db"] * boundary + q["g"] * ready + q["rb"]
    a = q["da"] * ready + q["ra"]
    return b, a


class DynamicPortfolio(nn.Module):
    def __init__(self, module, profile, initial_logits):
        super().__init__()
        if initial_logits.shape != (5,) or not torch.isfinite(initial_logits).all():
            raise ValueError("five finite initial logits required")
        self.logits = nn.Parameter(initial_logits.detach().clone().to(torch.float64))
        self.module, self.profile = module, profile
        self.register_buffer("initial_boundary", torch.full((4,), .25, dtype=torch.float64))
        self.register_buffer("initial_ready", torch.full((4,), 4/9, dtype=torch.float64))
        self.register_buffer("target", torch.eye(4, dtype=torch.float64))
        self.register_buffer("probabilities", torch.tensor([profile.hazard/4]*4
            + [(1-profile.hazard)/4]*4, dtype=torch.float64))
        self.normalizer = (55/144) * (-math.expm1(-51*profile.budget/160))

    def forward(self):
        return self.rollout(self.logits.softmax(dim=0))

    def rollout(self, shares):
        if (shares.shape != (5,) or not torch.isfinite(shares).all() or (shares < 0).any()
                or abs(float(shares.detach().sum())-1) > 2e-14):
            raise ValueError("four process shares plus carry must form a simplex")
        early_service = self.profile.budget * shares[:4]
        carry = self.profile.budget * shares[4]
        early_b, early_a = actual_flow(self.module, self.initial_boundary,
            self.initial_ready, early_service)
        # Only after the declared reveal does the target select recourse.
        late_service = self.target * carry
        final_b, final_a = actual_flow(self.module, early_b[None, :],
            early_a[None, :], late_service)
        early_prediction = (early_b - .25) / self.normalizer
        final_prediction = (final_b - .25) / self.normalizer
        deadline = ((early_prediction[None, :] - self.target)**2).sum(dim=1)
        continued = ((final_prediction - self.target)**2).sum(dim=1)
        costs = torch.cat((deadline, continued))
        positive = self.probabilities > 0
        if self.profile.eta == 0:
            objective = (costs * self.probabilities).sum()
        else:
            eta = self.profile.eta
            if eta < torch.finfo(torch.float64).tiny:
                raise ArithmeticError("positive subnormal eta is outside the F64 profile")
            scaled = eta * costs[positive]
            if bool(((costs[positive] > 0) & (scaled == 0)).any()):
                raise ArithmeticError("positive risk-scaled cost underflowed")
            if float(scaled.detach().max()) < .5:
                objective = torch.log1p((self.probabilities[positive]
                    * torch.expm1(scaled)).sum()) / eta
            else:
                objective = torch.logsumexp(scaled
                    + self.probabilities[positive].log(), dim=0) / eta
        return dict(objective=objective, event_costs=costs, early_shares=shares,
            early_service=early_service, carry=carry, late_service=late_service,
            early_b=early_b, early_a=early_a, final_b=final_b, final_a=final_a,
            early_prediction=early_prediction, final_prediction=final_prediction,
            spent_deadline=early_service.sum(),
            spent_continued=early_service.sum()+late_service.sum(dim=1))
